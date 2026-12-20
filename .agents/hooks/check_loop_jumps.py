"""Antigravity lifecycle hook: forbid loop-jumping keywords (break, continue, loop-else) in Python files."""
import ast
import json
from pathlib import Path
import sys

IGNORED_DIRS = {".venv", "venv", "site-packages", "__pycache__", "node_modules", ".git", ".agents", "tests"}
LOOP_NODES = (ast.For, ast.AsyncFor, ast.While)


def check_file(path):
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return []
    violations = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Break):
            violations.append(f"{path.name}:{node.lineno} uses 'break'")
        elif isinstance(node, ast.Continue):
            violations.append(f"{path.name}:{node.lineno} uses 'continue'")
        elif isinstance(node, LOOP_NODES) and node.orelse:
            violations.append(f"{path.name}:{node.lineno} uses loop 'else'")
    return sorted(violations)


def _should_check(path):
    return path.suffix == ".py" and not any(part in IGNORED_DIRS for part in path.parts)


def _handle_post_tool_use(payload):
    args = payload.get("toolCall", {}).get("args", {})
    raw_path = args.get("Path") or args.get("path")
    if not raw_path:
        return {}
    path = Path(raw_path)
    if not path.is_file() or not _should_check(path):
        return {}
    violations = check_file(path)
    if not violations:
        return {}
    details = "\n".join(f"- {v}" for v in violations)
    return {
        "overwriteResult": (
            "File updated, but loop-jump hook found disallowed keywords (break/continue/loop-else):\n"
            f"{details}\n"
            "Rewrite loop conditions or extract helper functions with early return instead."
        )
    }


def _handle_stop(payload):
    if payload.get("terminationReason") != "NO_TOOL_CALL" or payload.get("continuationActive"):
        return {}
    root = Path(payload.get("cwd") or Path(__file__).resolve().parents[2])
    server_dir = root / "server"
    if not server_dir.is_dir():
        return {}
    violations = []
    for path in sorted(server_dir.rglob("*.py")):
        if _should_check(path):
            violations.extend(check_file(path))
    if not violations:
        return {}
    details = "; ".join(violations)
    return {
        "decision": "continue",
        "reason": f"Disallowed loop-jump keywords found: {details}. Rewrite loop conditions or extract helpers.",
    }


def main():
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        print("{}")
        return
    event = payload.get("hookEventName", "")
    if event == "PostToolUse":
        result = _handle_post_tool_use(payload)
    elif event == "Stop":
        result = _handle_stop(payload)
    else:
        result = {}
    print(json.dumps(result))


if __name__ == "__main__":
    main()
