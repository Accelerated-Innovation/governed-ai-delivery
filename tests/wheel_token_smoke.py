"""The Development Token schema and doctor's check from a clean wheel.

Run with the wheel's Python and -I; never import this checkout's CLI. The
records are the bundled examples and a broken copy. A passing run shows that
the schema ships and that doctor reports a record that does not match. It does
not show that any token was issued or reviewed.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from cli import development_token, paths
from cli.schema_validation import validate_document

assert Path(development_token.__file__).is_relative_to(sys.prefix)

COMMAND = [sys.executable, "-I", "-m", "cli.govkit"]
AGENTS = ("codex", "claude-code", "copilot")
EXAMPLES = paths.GOVERNANCE_DIR / "examples" / "development-token"


def govkit(*args, expected=0):
    environment = dict(os.environ)
    environment.pop("CI", None)
    result = subprocess.run(
        COMMAND + [str(a) for a in args],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        env=environment,
    )
    if expected is not None:
        assert result.returncode == expected, (args, result.stdout, result.stderr)
    return result.stdout + result.stderr


def doctor(target):
    # A fresh install has findings of its own (rules that match no folder yet),
    # so the exit status says nothing about this check. The output is read.
    out = govkit("doctor", "--target", target, expected=None)
    assert "doctor:" in out, out
    return out


def main():
    examples = sorted(EXAMPLES.glob("*.json"))
    assert [path.name for path in examples] == ["approved.json", "blocked.json"]
    for path in examples:
        validate_document(json.loads(path.read_text(encoding="utf-8")), development_token.SCHEMA)
    with tempfile.TemporaryDirectory() as folder:
        for agent in AGENTS:
            target = Path(folder) / agent
            target.mkdir()
            govkit(
                "apply", "--agent", agent, "--target", target,
                "--level", "4", "--type", "api", "--ci", "github",
            )  # fmt: skip
            assert development_token.CHECK not in doctor(target)
            tokens = target / ".govkit" / "tokens"
            tokens.mkdir()
            for path in examples:
                (tokens / path.name).write_bytes(path.read_bytes())
            assert development_token.CHECK not in doctor(target)
            broken = json.loads(examples[0].read_text(encoding="utf-8"))
            broken["decision"] = "granted by someone"
            del broken["kind"]
            (tokens / "broken.json").write_text(json.dumps(broken), encoding="utf-8")
            before = sorted(p.as_posix() for p in target.rglob("*"))
            out = doctor(target)
            assert f"{development_token.CHECK}  .govkit/tokens/broken.json" in out, out
            assert "/decision" in out and "/kind (missing)" in out, out
            assert "granted by someone" not in out, out
            assert sorted(p.as_posix() for p in target.rglob("*")) == before
            print(f"  {agent}: doctor reported the record that does not match [synthetic-fixture]")
    print("wheel token smoke: OK")


if __name__ == "__main__":
    main()
