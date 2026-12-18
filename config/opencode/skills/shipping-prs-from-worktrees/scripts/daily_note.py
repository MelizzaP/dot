import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

READ_NOTE = """async ({path}) => {
    const file = app.vault.getFileByPath(path);
    if (!file) return JSON.stringify({status: "missing"});
    return JSON.stringify({status: "read", text: await app.vault.read(file)});
}"""

APPLY_NOTE = """async ({path, before, after}) => {
    const file = app.vault.getFileByPath(path);
    if (!file) return JSON.stringify({status: "missing"});

    const unchanged = new Error("unchanged");
    const stale = new Error("stale");
    let status = "updated";
    try {
        await app.vault.process(file, current => {
            if (current === after) throw unchanged;
            if (current !== before) throw stale;
            return after;
        });
    } catch (error) {
        if (error === unchanged) status = "unchanged";
        else if (error === stale) return JSON.stringify({status: "stale"});
        else throw error;
    }
    if (await app.vault.read(file) !== after) status = "changed after write";
    return JSON.stringify({status});
}"""

MARKDOWN_MARKERS = re.compile(
    r"^ {0,3}(?:(?P<fence>`{3,}|~{3,})[^\r\n]*|(?P<heading>#{1,2}[ \t]+[^\r\n]*))\r?(?:\n|$)",
    re.MULTILINE,
)


def protected_parts(text):
    headings = []
    fence = None
    for marker in MARKDOWN_MARKERS.finditer(text):
        token = marker["fence"]
        if token:
            if fence is None:
                fence = token
            elif token.startswith(fence) and marker[0].strip() == token:
                fence = None
        elif fence is None:
            headings.append(marker)

    parts = []
    start = 0
    for index, heading in enumerate(headings):
        if heading["heading"].rstrip() == "## Top of Mind":
            parts.append(text[start : heading.end()])
            start = (
                headings[index + 1].start() if index + 1 < len(headings) else len(text)
            )
    if not parts:
        raise ValueError("Daily note has no ## Top of Mind section.")
    return parts + [text[start:]]


def obsidian(*arguments):
    result = subprocess.run(
        ["obsidian", "vault=melissanotes", *arguments],
        capture_output=True,
        check=False,
        encoding="utf-8",
        timeout=20,
    )
    if result.returncode:
        command = arguments[0]
        raise RuntimeError(f"Obsidian {command} failed (exit {result.returncode}).")
    return result.stdout.strip()


def evaluate(function, **payload):
    expression = f"({function})({json.dumps(payload)})"
    output = obsidian("eval", "code=" + expression)
    if not output.startswith("=> "):
        raise RuntimeError(
            "No verified Obsidian result. Read the note before retrying."
        )
    return json.loads(output[3:])


def main():
    parser = argparse.ArgumentParser(
        description="Read or update today's shipping checklist."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("read").add_argument("note")
    apply = commands.add_parser("apply")
    apply.add_argument("note")
    apply.add_argument("before", type=Path)
    apply.add_argument("after", type=Path)
    args = parser.parse_args()

    try:
        if args.note != obsidian("daily:path"):
            raise ValueError("Resolve today's daily note path again before editing.")

        if args.command == "read":
            result = evaluate(READ_NOTE, path=args.note)
            if result["status"] != "read":
                raise RuntimeError("Could not read today's daily note.")
            sys.stdout.write(result["text"])
            return 0

        before = args.before.read_bytes().decode("utf-8")
        after = args.after.read_bytes().decode("utf-8")
        if protected_parts(before) != protected_parts(after):
            raise ValueError("The draft changes text outside ## Top of Mind.")

        result = evaluate(APPLY_NOTE, path=args.note, before=before, after=after)
        status = result["status"]
        if status in ("updated", "unchanged"):
            print(f"{status}: {args.note}")
            return 0
        raise RuntimeError(f"Note update is {status}. Read the note before retrying.")
    except subprocess.TimeoutExpired:
        print("Obsidian timed out. Read the note before retrying.", file=sys.stderr)
    except (OSError, RuntimeError, ValueError) as error:
        print(error, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
