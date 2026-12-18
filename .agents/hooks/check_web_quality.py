"""Antigravity lifecycle hook: run oxlint, oxfmt, and server tsc on web/ files."""
import json
from pathlib import Path
import subprocess
import sys

IGNORED_DIRS = {"node_modules", ".nuxt", ".output", "migrations", ".git"}
WEB_EXTENSIONS = {".ts", ".tsx", ".js", ".mjs", ".vue"}


def _web_bin(web_dir, name):
    candidates = (
        web_dir / "node_modules" / ".bin" / f"{name}.cmd",
        web_dir / "node_modules" / ".bin" / name,
    )
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate.relative_to(web_dir))
    return name


def _run_tool(cmd, cwd):
    full_cmd = ["cmd", "/c", *cmd] if cmd[0].endswith(".cmd") else cmd
    try:
        res = subprocess.run(full_cmd, cwd=cwd, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    if res.returncode == 0:
        return ""
    return (res.stdout + "\n" + res.stderr).strip()


def _should_check(path, web_dir):
    if path.suffix not in WEB_EXTENSIONS:
        return False
    if any(part in IGNORED_DIRS for part in path.parts):
        return False
    try:
        return web_dir in path.resolve().parents
    except OSError:
        return False


def _check_server_types(web_dir):
    tsconfig = web_dir / ".nuxt" / "tsconfig.server.json"
    if not tsconfig.is_file():
        return ""
    return _run_tool([_web_bin(web_dir, "tsc"), "--noEmit", "-p", ".nuxt/tsconfig.server.json"], web_dir)


def _collect_issues(web_dir, targets, *, check_server_tsc):
    issues = []
    lint_out = _run_tool([_web_bin(web_dir, "oxlint"), *targets], web_dir)
    if lint_out:
        issues.append(f"[oxlint]\n{lint_out}")
    fmt_out = _run_tool([_web_bin(web_dir, "oxfmt"), "--check", *targets], web_dir)
    if fmt_out:
        issues.append(f"[oxfmt]\n{fmt_out}")
    if check_server_tsc:
        tsc_out = _check_server_types(web_dir)
        if tsc_out:
            issues.append(f"[tsc server]\n{tsc_out}")
    return "\n\n".join(issues)


def _handle_post_tool_use(payload, web_dir):
    args = payload.get("toolCall", {}).get("args", {})
    raw_path = args.get("Path") or args.get("path")
    if not raw_path:
        return {}
    path = Path(raw_path).resolve()
    if not path.is_file() or not _should_check(path, web_dir):
        return {}
    rel = str(path.relative_to(web_dir))
    is_server = (web_dir / "server") in path.parents
    issues = _collect_issues(web_dir, [rel], check_server_tsc=is_server)
    if not issues:
        return {}
    return {"overwriteResult": f"File updated, but web quality hook found issues:\n{issues}"}


def _handle_stop(payload, web_dir):
    if payload.get("terminationReason") != "NO_TOOL_CALL" or payload.get("continuationActive"):
        return {}
    if not web_dir.is_dir():
        return {}
    issues = _collect_issues(web_dir, ["."], check_server_tsc=True)
    if not issues:
        return {}
    return {
        "decision": "continue",
        "reason": f"Web quality checks failed (oxlint/oxfmt/tsc):\n{issues}",
    }


def main():
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        print("{}")
        return
    root = Path(payload.get("cwd") or Path(__file__).resolve().parents[2]).resolve()
    web_dir = root / "web"
    event = payload.get("hookEventName", "")
    if event == "PostToolUse":
        result = _handle_post_tool_use(payload, web_dir)
    elif event == "Stop":
        result = _handle_stop(payload, web_dir)
    else:
        result = {}
    print(json.dumps(result))


if __name__ == "__main__":
    main()
