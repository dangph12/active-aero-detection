"""Antigravity lifecycle hook: run Ruff and basedpyright on server/ Python files."""
import json
from pathlib import Path
import subprocess
import sys

IGNORED_DIRS = {".venv", "venv", "site-packages", "__pycache__", "node_modules", ".git", ".agents"}


def _venv_bin(root, name):
    candidates = (
        root / "server" / ".venv" / "Scripts" / f"{name}.exe",
        root / "server" / ".venv" / "bin" / name,
    )
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return name


def _run_tool(cmd, cwd):
    try:
        res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    if res.returncode == 0:
        return ""
    return (res.stdout + "\n" + res.stderr).strip()


def _should_check(path, root):
    if path.suffix != ".py":
        return False
    if any(part in IGNORED_DIRS for part in path.parts):
        return False
    try:
        return (root / "server") in path.resolve().parents
    except OSError:
        return False


def _collect_issues(root, targets):
    issues = []
    ruff_out = _run_tool([_venv_bin(root, "ruff"), "check", *targets], root)
    if ruff_out:
        issues.append(f"[ruff]\n{ruff_out}")
    pyright_out = _run_tool([_venv_bin(root, "basedpyright"), *targets], root)
    if pyright_out:
        issues.append(f"[basedpyright]\n{pyright_out}")
    return "\n\n".join(issues)


def _handle_post_tool_use(payload, root):
    args = payload.get("toolCall", {}).get("args", {})
    raw_path = args.get("Path") or args.get("path")
    if not raw_path:
        return {}
    path = Path(raw_path)
    if not path.is_file() or not _should_check(path, root):
        return {}
    issues = _collect_issues(root, [str(path)])
    if not issues:
        return {}
    return {"overwriteResult": f"File updated, but Python quality hook found issues:\n{issues}"}


def _handle_stop(payload, root):
    if payload.get("terminationReason") != "NO_TOOL_CALL" or payload.get("continuationActive"):
        return {}
    issues = _collect_issues(root, ["server"])
    if not issues:
        return {}
    return {
        "decision": "continue",
        "reason": f"Python quality checks failed (ruff/basedpyright):\n{issues}",
    }


def main():
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        print("{}")
        return
    root = Path(payload.get("cwd") or Path(__file__).resolve().parents[2]).resolve()
    event = payload.get("hookEventName", "")
    if event == "PostToolUse":
        result = _handle_post_tool_use(payload, root)
    elif event == "Stop":
        result = _handle_stop(payload, root)
    else:
        result = {}
    print(json.dumps(result))


if __name__ == "__main__":
    main()
