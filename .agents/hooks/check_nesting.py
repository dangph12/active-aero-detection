"""Antigravity lifecycle hook: enforce max 3 control-flow levels and max 2 nested multiline calls in Python files."""
import ast
import json
from pathlib import Path
import sys

MAX_NESTING = 3
MAX_CALL_NESTING = 2
CONTROL_NODES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith, ast.Match)
IGNORED_DIRS = {".venv", "venv", "site-packages", "__pycache__", "node_modules", ".git", ".agents", "tests"}


def _node_depth(node, depth=0):
    best = depth
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        next_depth = depth + 1 if isinstance(child, CONTROL_NODES) else depth
        best = max(best, _node_depth(child, next_depth))
    return best


def _multiline_call_depth(node, depth=0):
    best = depth
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        is_multiline_call = isinstance(child, ast.Call) and getattr(child, "end_lineno", child.lineno) > child.lineno
        next_depth = depth + 1 if is_multiline_call else depth
        best = max(best, _multiline_call_depth(child, next_depth))
    return best


def check_file(path):
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return []
    violations = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        depth = _node_depth(node)
        if depth > MAX_NESTING:
            violations.append(f"{path.name}:{node.lineno} {node.name}() nesting={depth} (max {MAX_NESTING})")
        call_depth = _multiline_call_depth(node)
        if call_depth > MAX_CALL_NESTING:
            violations.append(
                f"{path.name}:{node.lineno} {node.name}() multiline_call_nesting={call_depth} (max {MAX_CALL_NESTING})"
            )
    return violations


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
            f"File updated, but nesting-depth hook found violations (max {MAX_NESTING} levels):\n"
            f"{details}\n"
            "Extract helper functions or use guard clauses to flatten control flow."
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
        "reason": f"Nesting depth exceeds {MAX_NESTING} levels: {details}. Refactor with helpers or guard clauses.",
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
