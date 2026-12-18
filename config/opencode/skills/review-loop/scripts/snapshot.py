#!/usr/bin/env python3
"""Fingerprint Git review inputs without staging files or writing Git objects."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from typing import Optional


def git(repo: Path, *args: str) -> bytes:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ).stdout


def review_inputs(root: Path, manifest: Optional[Path], git_dirs: list[Path]) -> set[bytes]:
    if manifest is None:
        return set()
    try:
        entries = json.loads(manifest.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid review-input manifest JSON: {error}") from error
    if not isinstance(entries, list):
        raise ValueError("Review-input manifest must be a JSON array of repository-relative file paths.")
    names = set()
    for entry in entries:
        if (
            not isinstance(entry, str)
            or not entry
            or "\0" in entry
            or Path(entry).is_absolute()
            or any(part in ("", ".", "..") for part in entry.split("/"))
        ):
            raise ValueError(f"Invalid review-input path: {entry!r}; use a repository-relative file path.")
        path = root / entry
        try:
            resolved = path.resolve()
        except RuntimeError as error:
            raise ValueError(f"Cannot resolve review-input path: {entry!r}") from error
        if (
            any(part.casefold() == ".git" for part in path.parts + resolved.parts)
            or any(resolved == directory or directory in resolved.parents for directory in git_dirs)
        ):
            raise ValueError(f"Git administrative files cannot be review inputs: {entry!r}")
        if root not in resolved.parents:
            raise ValueError(f"Review-input path escapes the repository: {entry!r}")
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            pass
        else:
            if not (stat.S_ISREG(mode) or stat.S_ISLNK(mode)):
                raise ValueError(f"Review input must be a file or symlink, not a directory or special file: {entry!r}")
        name = os.fsencode(entry)
        if name in names:
            raise ValueError(f"Duplicate review-input path: {entry!r}")
        names.add(name)
    return names


def snapshot(repo: Path, manifest: Optional[Path] = None) -> dict[str, str]:
    root = Path(os.fsdecode(git(repo, "rev-parse", "--show-toplevel").removesuffix(b"\n")))
    git_dir = os.fsdecode(git(root, "rev-parse", "--absolute-git-dir").removesuffix(b"\n"))
    common_dir = os.fsdecode(git(root, "rev-parse", "--git-common-dir").removesuffix(b"\n"))
    git_dirs = [Path(git_dir).resolve(), (root / common_dir).resolve()]
    explicit = review_inputs(root, manifest, git_dirs)
    head = git(root, "rev-parse", "--verify", "HEAD").strip().decode("ascii")
    index = git(root, "ls-files", "--stage", "-z")
    for entry in index.split(b"\0"):
        if not entry:
            continue
        mode, _, stage = entry.split(b"\t", 1)[0].split()
        if stage != b"0":
            raise ValueError("Resolve index conflicts before starting a review loop.")
        if mode == b"160000":
            raise ValueError("Submodules require a separate review; this helper does not fingerprint them.")

    digest = hashlib.sha256()

    def add(value: bytes) -> None:
        digest.update(len(value).to_bytes(8, "big"))
        digest.update(value)

    add(b"review-loop-snapshot-v2")
    add(os.fsencode(root))
    add(head.encode("ascii"))
    add(index)
    add(str(len(explicit)).encode("ascii"))
    for name in sorted(explicit):
        add(name)
    paths = git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
    for name in sorted((set(paths.split(b"\0")) - {b""}) | explicit):
        path = root / os.fsdecode(name)
        add(name)
        try:
            info = path.lstat()
        except FileNotFoundError:
            add(b"missing")
            continue
        add(str(info.st_mode).encode("ascii"))
        if stat.S_ISLNK(info.st_mode):
            add(os.fsencode(os.readlink(path)))
        elif stat.S_ISREG(info.st_mode):
            content = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    content.update(chunk)
            add(content.digest())
            after = path.lstat()
            if any(
                getattr(after, field) != getattr(info, field)
                for field in ("st_dev", "st_ino", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns")
            ):
                raise ValueError("A file changed during fingerprinting; retry with writers stopped.")
        else:
            raise ValueError("Unsupported file type in review inputs.")

    if git(root, "ls-files", "--stage", "-z") != index:
        raise ValueError("The index changed during fingerprinting.")
    if git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z") != paths:
        raise ValueError("The file list changed during fingerprinting.")
    if git(root, "rev-parse", "--verify", "HEAD").strip().decode("ascii") != head:
        raise ValueError("HEAD changed during fingerprinting.")
    if review_inputs(root, manifest, git_dirs) != explicit:
        raise ValueError("The review-input manifest changed during fingerprinting.")
    return {"root": str(root), "git_dir": git_dir, "head": head, "fingerprint": digest.hexdigest()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--manifest", type=Path, help="JSON array of additional repository-relative review input paths")
    args = parser.parse_args()
    try:
        print(json.dumps(snapshot(args.repo, args.manifest), sort_keys=True))
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"snapshot failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
