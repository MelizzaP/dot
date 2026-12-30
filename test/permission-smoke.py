"""Drive OpenCode's real shell permission flow without a provider account."""

import json
import os
import shutil
import subprocess
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir
from threading import Thread
from uuid import uuid4


ROOT = Path(__file__).resolve().parent.parent
PLUGIN = Path("config/opencode/plugins/tmux-attention")
PROMPT = "Use the shell tool to run pwd and show me the output."
SWITCH_DELAY = 10


class PermissionModel(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return

        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        offers_shell = any(tool["function"]["name"] == "shell" for tool in request.get("tools", []))
        user_message = request["messages"][-1]["role"] == "user"
        response_id = uuid4().hex
        if offers_shell and user_message:
            time.sleep(SWITCH_DELAY)
            args = {"command": "pwd", "description": "Print the working directory"}
            tool_call = {"index": 0, "id": f"call_{response_id}", "type": "function",
                         "function": {"name": "shell", "arguments": json.dumps(args)}}
            delta, finish = {"tool_calls": [tool_call]}, "tool_calls"
        else:
            delta, finish = {"content": "Permission test."}, "stop"

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for change, reason in [({"role": "assistant", **delta}, None), ({}, finish)]:
            chunk = {"id": response_id, "object": "chat.completion.chunk", "model": "permission",
                     "choices": [{"index": 0, "delta": change, "finish_reason": reason}]}
            self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")

    def log_message(self, *_args):
        pass


def stage_config(scratch, model_port):
    config = scratch / "config" / "opencode"
    plugin = config / "plugins" / "tmux-attention"
    plugin.mkdir(parents=True)
    shutil.copy2(ROOT / PLUGIN / "tui.ts", plugin)
    helper_bin = scratch / "home" / ".dot" / "bin"
    helper_bin.mkdir(parents=True)
    shutil.copy2(ROOT / "bin" / "tmux-attention-alert", helper_bin)
    (config / "opencode.json").write_text(json.dumps({
        "$schema": "https://opencode.ai/config.json",
        "update": False,
        "model": "smoke/permission",
        "permissions": [{"action": "shell", "resource": "pwd", "effect": "ask"}],
        "providers": {
            "smoke": {
                "package": "@opencode/ai/providers/openai-compatible",
                "settings": {"baseURL": f"http://127.0.0.1:{model_port}/v1", "apiKey": "local-test"},
                "models": {"permission": {"name": "Permission test"}},
            }
        },
    }))
    (config / "cli.json").write_text(json.dumps({
        "$schema": "https://opencode.ai/v2/cli.json",
        "tabs": {"mode": "off"},
        "session": {"permissions": "prompt"},
        "attention": {"notifications": False, "sound": False},
        "highlights": False,
    }))


def run(scratch, model):
    stage_config(scratch, model.server_port)
    project = scratch / "project"
    project.mkdir()
    home = scratch / "home"
    env = {
        "HOME": str(home),
        "PATH": os.environ["PATH"],
        "TMPDIR": str(scratch),
        "SHELL": "/bin/bash",
        "LANG": "en_US.UTF-8",
        "TERM": os.environ["TERM"],
        "XDG_CONFIG_HOME": str(scratch / "config"),
        "XDG_DATA_HOME": str(scratch / "data"),
        "XDG_CACHE_HOME": str(scratch / "cache"),
        "XDG_STATE_HOME": str(scratch / "state"),
    }
    conf = scratch / "tmux.conf"
    conf.write_text(
        (ROOT / "tmux.conf").read_text().replace("~/.dot/bin/", f"{ROOT}/bin/")
        + "\nunbind r\nset -g default-shell /bin/bash\n"
    )
    tmux = ["tmux", "-S", str(scratch / "t"), "-f", str(conf)]
    thread = Thread(target=model.serve_forever, daemon=True)
    thread.start()
    try:
        subprocess.run(
            [*tmux, "new-session", "-ds", "attention", "-n", "Permission test", "-c", str(project),
             "opencode --standalone"],
            env=env, check=True,
        )
        subprocess.run([*tmux, "split-window", "-dh", "-c", str(project)], env=env, check=True)
        print(f"In OpenCode, submit: {PROMPT}", flush=True)
        print(f"Then bring the browser forward within {SWITCH_DELAY} seconds.", flush=True)
        subprocess.run([*tmux, "attach-session", "-t", "attention"], env=env, check=True)
    finally:
        subprocess.run([*tmux, "kill-server"], env=env, stderr=subprocess.DEVNULL)
        model.shutdown()
        thread.join()


if __name__ == "__main__":
    if not os.isatty(0) or not os.environ.get("TERM"):
        raise SystemExit("Run this permission case from an Alacritty shell.")
    base = Path(gettempdir()).resolve() / "opencode"
    base.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="att.", dir=base) as scratch:
        with ThreadingHTTPServer(("127.0.0.1", 0), PermissionModel) as model:
            run(Path(scratch), model)
