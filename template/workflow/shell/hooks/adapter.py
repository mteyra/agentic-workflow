"""Translate Claude Code and Codex PreToolUse. Never auto-approve a call."""
import json
import re
import sys
import guard


def check(event):
    tool, args = event["tool_name"], event["tool_input"]
    if tool == "apply_patch":
        paths = re.findall(r"^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+)$",
                           args["command"], re.M)
        return bool(paths) and not any(guard.is_secret_path(p) for p in paths)
    if tool == "Bash":
        call = {"name": "run_command", "args": {"CommandLine": args["command"]}}
    else:
        call = {"name": "read_file", "args": {"Path": args["file_path"]}}
    decision = guard.evaluate({"toolCall": call, "workspacePaths": [event["cwd"]]})
    return decision["decision"] == "allow"


if __name__ == "__main__":
    try:
        ok = check(json.load(sys.stdin))
    except Exception:
        ok = False
    print(json.dumps({} if ok else {"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": "Project safety guard denied operation or invalid input."}}))
