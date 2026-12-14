#!/usr/bin/env python3
"""Exercise the optional receipt command through a real disposable OMP RPC session."""
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import time

EXTENSION = Path(__file__).resolve().parents[1] / "extensions/omp/dotline-receipts.ts"
NOTICE = "0123456789abcdef0123456789abcdef"
OTHER = "fedcba9876543210fedcba9876543210"


def check(omp, root):
    for sub in ("agent", "config", "daemon", "work"):
        (root / sub).mkdir(mode=0o700)
    helper = root / "helper.py"
    helper.write_text(
        "from pathlib import Path\nimport sys\n"
        "assert sys.argv[1] == 'status' and len(sys.argv) == 3\n"
        f"print(Path(__file__).with_name('state').read_text() if sys.argv[2] == {NOTICE!r} else 'not queued')\n"
    )
    helper.chmod(0o600)
    state = root / "state"
    state.write_text("queued")
    (root / "settings.yml").write_text(
        "task:\n  crossInstance: false\nplan:\n  defaultOnStartup: false\n"
    )
    (root / "agent/models.yml").write_text(
        "providers:\n  dotline-test:\n    baseUrl: http://127.0.0.1:1/v1\n"
        "    api: openai-completions\n    apiKey: RECEIPT_TEST_KEY\n"
        "    models:\n      - id: never-called\n        name: Never called\n"
        "        contextWindow: 16384\n        maxTokens: 1024\n"
    )
    env = {
        "HOME": str(root), "PATH": "/usr/bin", "LANG": "C.UTF-8", "TERM": "dumb",
        "PI_CONFIG_DIR": str(root / "config"), "PI_CODING_AGENT_DIR": str(root / "agent"),
        "OMP_DAEMON_DIR": str(root / "daemon"), "RECEIPT_TEST_KEY": "offline-fixture",
        "DOTLINE_RECEIPT_HELPER": str(helper), "DO_NOT_TRACK": "1",
    }
    args = [
        str(omp), "--mode", "rpc", "--no-session", "--offline", "--no-lsp",
        "--no-extensions", "--no-judge", "--no-spotlight", "--tools", "dotline_status",
        "--provider", "dotline-test", "--model", "never-called", "--config",
        str(root / "settings.yml"), "-e", str(EXTENSION),
    ]
    with (root / "stderr").open("w") as stderr:
        p = subprocess.Popen(args, env=env, cwd=root / "work", stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=stderr, text=True)
        events = queue.Queue()

        def read():
            for line in p.stdout:
                try:
                    events.put(json.loads(line))
                except ValueError:
                    continue

        threading.Thread(target=read, daemon=True).start()
        counter = 0

        def ask(kind, **kwargs):
            nonlocal counter
            counter += 1
            ident = str(counter)
            p.stdin.write(json.dumps({"id": ident, "type": kind, **kwargs}) + "\n")
            p.stdin.flush()
            reply, notice = None, None
            until = time.monotonic() + 10
            while time.monotonic() < until:
                try:
                    event = events.get(timeout=0.25)
                except queue.Empty:
                    if p.poll() is not None:
                        break
                    continue
                if event.get("type") == "agent_start":
                    raise AssertionError("Receipt lookup unexpectedly started model inference")
                if event.get("type") == "response" and event.get("id") == ident:
                    assert event.get("success") is True, event
                    reply = event
                if event.get("type") == "extension_ui_request" and event.get("method") == "notify":
                    notice = event["message"]
                if reply and (kind != "prompt" or notice is not None):
                    return reply, notice
            raise RuntimeError(f"No complete response to {kind}; OMP exit={p.poll()}")

        def receipt(identifier, expected):
            _, notice = ask("prompt", message="/dotline-status " + identifier)
            assert expected in notice, notice

        try:
            assert "dotline-status" in json.dumps(ask("get_available_commands")[0])
            receipt(NOTICE, "Queued;")
            receipt(OTHER, "No receipt found;")
            receipt("bad; not a command", "Give the 32-character")
            state.write_text("delivered")
            receipt(NOTICE, "Confirmed by your Dot;")
            state.write_text("unrecognized reply")
            receipt(NOTICE, "Receipt lookup unavailable;")
            state.write_text("delivered")
            helper.chmod(0o622)
            receipt(NOTICE, "Receipt lookup unavailable;")
        finally:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(4)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 tests/omp-receipts.py /path/to/omp")
    with tempfile.TemporaryDirectory(prefix="dotline-receipt-test-") as tmp:
        check(Path(sys.argv[1]).resolve(strict=True), Path(tmp))
    print("PASS: real OMP loading, same-ID transition, unknown, invalid, and unsafe helper.")
