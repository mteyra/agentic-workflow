#!/usr/bin/env python3
"""Project PreToolUse guard. Derived from an existing private project guard.

Best-effort checks for explicit secret paths, Git operations on main and
Wrangler deployment or deletion. See workflow/LOOP.md. This parser is a
warning layer. It cannot cover arbitrary shell or program behavior.

Contract (Antigravity hooks.md, read 11 Dec 2026):
  - Reads camelCase JSON payload from stdin.
  - Always writes valid JSON with a "decision" field ("allow" or "deny") to
    stdout and exits 0 (empty stdout or {} causes a protojson error).
  - Reject malformed events.
"""
import json
import os
import re
import shlex
import subprocess
import sys

WRITE_TOOLS = frozenset({
    "write_file",
    "write_to_file",
    "edit_file",
    "replace_file_content",
    "multi_replace_file_content",
    "delete_file",
})

FILE_TOOLS = WRITE_TOOLS | frozenset({
    "read_file",
    "view_file",
})

SAFE_SECRET_TEMPLATES = frozenset({
    ".env.example",
    ".env.sample",
    ".env.template",
    ".env.dist",
    ".env.defaults",
    ".dev.vars.example",
    ".dev.vars.sample",
    ".dev.vars.template",
})

SECRET_READ_VERBS = frozenset({
    "cat", "head", "tail", "less", "more", "bat", "nl",
    "od", "xxd", "hexdump", "strings", "sed", "awk",
    "cp", "mv", "rm", "tee", "source", ".",
})

PATH_ARG_KEYS = (
    "Path", "path",
    "TargetFile", "targetFile",
    "AbsolutePath", "absolutePath",
    "FilePath", "filePath",
)

CMD_ARG_KEYS = (
    "CommandLine", "commandLine",
    "Command", "command",
)


def repo_root_from_script():
    """Fallback Project repo root inferred from this script's location."""
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))


def is_secret_path(raw_path):
    """True if raw_path points to ~/.secrets, a real .env file, or a real .dev.vars file."""
    if not raw_path or not isinstance(raw_path, str):
        return False
    norm = raw_path.strip().strip("\"'")
    if not norm:
        return False

    expanded = norm.replace("$HOME", os.path.expanduser("~")).replace("${HOME}", os.path.expanduser("~"))
    if expanded.startswith("~"):
        expanded = os.path.expanduser(expanded)

    parts = [p for p in re.split(r"[\\/]+", expanded) if p]
    if ".secrets" in parts:
        return True

    base = os.path.basename(expanded)
    if base in (".env", ".dev.vars"):
        return True
    if (base.startswith(".env.") or base.startswith(".dev.vars.")) and base not in SAFE_SECRET_TEMPLATES:
        return True
    return False


def current_branch(cwd):
    """Return the current git branch name for cwd, or None if unavailable."""
    try:
        res = subprocess.run(
            ["git", "-C", cwd, "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if res.returncode == 0:
            return res.stdout.strip()
    except OSError:
        return None
    except subprocess.TimeoutExpired:
        return None
    return None


def split_shell_segments(cmd):
    """Split a shell command line into segments on &&, ||, ;, |, or newlines."""
    segments = []
    cur = []
    in_single = False
    in_double = False
    escape = False
    i = 0
    n = len(cmd)
    while i < n:
        ch = cmd[i]
        if escape:
            cur.append(ch)
            escape = False
            i += 1
            continue
        if ch == "\\" and not in_single:
            cur.append(ch)
            escape = True
            i += 1
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            cur.append(ch)
            i += 1
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            cur.append(ch)
            i += 1
            continue
        if not in_single and not in_double:
            if cmd[i:i + 2] in ("&&", "||"):
                segments.append("".join(cur).strip())
                cur = []
                i += 2
                continue
            if ch in (";", "|", "\n"):
                segments.append("".join(cur).strip())
                cur = []
                i += 1
                continue
        cur.append(ch)
        i += 1
    tail = "".join(cur).strip()
    if tail:
        segments.append(tail)
    return segments


def tokenize(segment):
    """Best-effort shell tokenization that never raises on unbalanced quotes."""
    try:
        return shlex.split(segment)
    except ValueError:
        return segment.split()


def strip_env_prefix(tokens):
    """Return index of the first token after leading `env` / `VAR=val` wrappers."""
    idx = 0
    while idx < len(tokens):
        t = tokens[idx]
        if t == "env":
            idx += 1
            continue
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", t):
            idx += 1
            continue
        break
    return idx


def check_git_segment(tokens, default_cwd, branch_lookup=current_branch):
    """Block pushing to main or merging into main (Rule 1)."""
    idx = strip_env_prefix(tokens)
    if idx >= len(tokens) or os.path.basename(tokens[idx]) != "git":
        return None
    idx += 1

    git_cwd = default_cwd
    while idx < len(tokens) and tokens[idx].startswith("-"):
        flag = tokens[idx]
        if flag == "-C" and idx + 1 < len(tokens):
            git_cwd = os.path.expanduser(tokens[idx + 1])
            idx += 2
            continue
        if flag.startswith("-C") and len(flag) > 2:
            git_cwd = os.path.expanduser(flag[2:])
            idx += 1
            continue
        if flag in ("-c", "--git-dir", "--work-tree", "--namespace") and idx + 1 < len(tokens):
            idx += 2
            continue
        idx += 1

    if idx >= len(tokens):
        return None

    subcmd = tokens[idx]
    args = tokens[idx + 1:]

    if subcmd == "push":
        positional = []
        skip_next = False
        for a in args:
            if skip_next:
                skip_next = False
                continue
            if a in ("--all", "--mirror"):
                return "Project Rule 1: `git push --all/--mirror` can push to `main`. Push your feature branch explicitly instead."
            if a in ("--repo", "-o", "--push-option", "--receive-pack", "--exec"):
                skip_next = True
                continue
            if a.startswith("-"):
                continue
            positional.append(a)

        refspecs = positional[1:] if len(positional) >= 2 else []
        for ref in refspecs:
            dst = ref.split(":", 1)[1] if ":" in ref else ref
            dst = dst.lstrip("+")
            if dst in ("main", "refs/heads/main"):
                return "Project Rule 1: pushing directly to `main` is blocked. Push a feature branch and open a PR for the owner to merge."
            if dst == "HEAD" and branch_lookup(git_cwd) == "main":
                return "Project Rule 1: current branch is `main`; pushing `HEAD` directly to `main` is blocked. Push a feature branch and open a PR for the owner to merge."

        if not refspecs:
            br = branch_lookup(git_cwd)
            if br == "main":
                return "Project Rule 1: current branch is `main`; pushing directly to `main` is blocked. Push a feature branch and open a PR for the owner to merge."

    if subcmd == "merge":
        if "--abort" in args or "--continue" in args:
            return None
        br = branch_lookup(git_cwd)
        if br == "main":
            return "Project Rule 1: merging into `main` is blocked. Only the owner merges PRs into `main`."

    return None


def unwrap_wrangler_args(tokens):
    """If tokens invoke wrangler (directly or via npx/nix/npm/pnpm/yarn/bunx), return args after wrangler; else None."""
    idx = strip_env_prefix(tokens)
    if idx >= len(tokens):
        return None

    cmd = os.path.basename(tokens[idx])

    # Unwrap `nix develop [flake] -c <inner...>` or `nix shell ... -c <inner...>`
    if cmd == "nix" and idx + 1 < len(tokens) and tokens[idx + 1] in ("develop", "shell"):
        for j in range(idx + 2, len(tokens) - 1):
            if tokens[j] in ("-c", "--command"):
                return unwrap_wrangler_args(tokens[j + 1:])
        return None

    # Direct `wrangler` (or `./node_modules/.bin/wrangler`)
    if cmd == "wrangler":
        return tokens[idx + 1:]

    # Runners: `npx [flags] wrangler ...`, `bunx [flags] wrangler ...`
    if cmd in ("npx", "bunx"):
        j = idx + 1
        while j < len(tokens):
            tok = tokens[j]
            if tok == "--":
                j += 1
                break
            if tok in ("-p", "--package", "-c", "--call"):
                j += 2
                continue
            if tok.startswith("-"):
                j += 1
                continue
            break
        if j < len(tokens) and os.path.basename(tokens[j]) == "wrangler":
            return tokens[j + 1:]
        return None

    # `npm exec ... wrangler ...` / `pnpm exec|dlx ... wrangler ...` / `yarn [dlx|exec] wrangler ...`
    if cmd in ("npm", "pnpm", "yarn") and idx + 1 < len(tokens):
        sub = tokens[idx + 1]
        if sub in ("exec", "dlx"):
            j = idx + 2
            while j < len(tokens):
                tok = tokens[j]
                if tok == "--":
                    j += 1
                    continue
                if tok.startswith("-"):
                    j += 1
                    continue
                break
            if j < len(tokens) and os.path.basename(tokens[j]) == "wrangler":
                return tokens[j + 1:]
        elif cmd == "yarn" and os.path.basename(sub) == "wrangler":
            return tokens[idx + 2:]

    return None


WRANGLER_VALUE_FLAGS = frozenset({
    "-c", "--config",
    "-e", "--env",
    "--cwd",
    "--env-file",
})

SECRET_LITERAL_RE = re.compile(
    r"""(?:^|[\s"'`(/\\=<>])(\.(?:env|dev\.vars)(?:\.[A-Za-z0-9_.-]+)?)"""
)


def contains_secret_literal(text):
    """True if inline code/script text references ~/.secrets, .env, or .dev.vars (ignoring safe templates)."""
    if not text or not isinstance(text, str):
        return False
    if "~/.secrets" in text or "$HOME/.secrets" in text or "${HOME}/.secrets" in text or "/.secrets" in text:
        return True
    for m in SECRET_LITERAL_RE.finditer(text):
        cand = m.group(1).rstrip(".,;:")
        if is_secret_path(cand):
            return True
    return False


def check_wrangler_segment(tokens, active_cwd, branch_lookup=current_branch):
    """Block `wrangler delete` everywhere, and unmerged `wrangler deploy`/`publish` without `--dry-run`."""
    wargs = unwrap_wrangler_args(tokens)
    if wargs is None:
        return None

    # Find the first positional wrangler subcommand, skipping flags and their values
    subcmd = None
    sub_idx = 0
    branch_cwd = active_cwd
    i = 0
    while i < len(wargs):
        a = wargs[i]
        if a == "--":
            i += 1
            continue
        if a in WRANGLER_VALUE_FLAGS:
            if a == "--cwd" and i + 1 < len(wargs):
                target = os.path.expanduser(wargs[i + 1])
                branch_cwd = target if os.path.isabs(target) else os.path.normpath(os.path.join(active_cwd, target))
            i += 2
            continue
        if a.startswith("--cwd="):
            target = os.path.expanduser(a.split("=", 1)[1])
            branch_cwd = target if os.path.isabs(target) else os.path.normpath(os.path.join(active_cwd, target))
            i += 1
            continue
        if a.startswith("-"):
            i += 1
            continue
        subcmd = a
        sub_idx = i
        break

    if not subcmd:
        return None

    rest = wargs[sub_idx + 1:]

    if subcmd == "delete":
        return (
            "Deployment policy: `wrangler delete` is blocked. Deleting a Cloudflare Worker "
            "is always a manual step for the owner."
        )

    if subcmd in ("deploy", "publish"):
        has_dry_run = False
        for a in rest:
            if a == "--dry-run" or a.lower() == "--dry-run=true":
                has_dry_run = True
            elif a.lower() == "--dry-run=false":
                has_dry_run = False
        if has_dry_run:
            return None
        br = branch_lookup(branch_cwd)
        if br != "main":
            return (
                f"Project Rule 1: live `wrangler {subcmd}` is blocked on branch `{br or 'unknown'}`. "
                "Nothing unmerged deploys; use `--dry-run` or `wrangler dev` locally, and deploy only after the owner merges into `main`."
            )

    return None


def check_secret_segment(segment, tokens):
    """Block commands that directly read, copy, or redirect ~/.secrets, .env, or .dev.vars."""
    for m in re.finditer(r"(?:^|\s)[<>]{1,2}\s*([^\s;&|]+)", segment):
        if is_secret_path(m.group(1)):
            return "Project Rule 8: secrets (~/.secrets, .env, or .dev.vars) must never pass through an AI."

    if not tokens:
        return None

    idx = strip_env_prefix(tokens)
    if idx >= len(tokens):
        return None

    verb = os.path.basename(tokens[idx])
    rest = tokens[idx + 1:]

    if verb in SECRET_READ_VERBS:
        for tok in rest:
            if tok.startswith("-"):
                continue
            if is_secret_path(tok):
                return "Project Rule 8: secrets (~/.secrets, .env, or .dev.vars) must never pass through an AI."

    if verb in ("bash", "sh", "fish"):
        i = 0
        while i < len(rest):
            tok = rest[i]
            if tok in ("-c", "-lc") and i + 1 < len(rest):
                inner = rest[i + 1]
                for inner_seg in split_shell_segments(inner):
                    inner_tokens = tokenize(inner_seg)
                    reason = check_secret_segment(inner_seg, inner_tokens)
                    if reason:
                        return reason
                i += 2
                continue
            if is_secret_path(tok) or "~/.secrets" in tok or "$HOME/.secrets" in tok:
                return "Project Rule 8: secrets (~/.secrets, .env, or .dev.vars) must never pass through an AI."
            i += 1

    if verb in ("python", "python3", "node"):
        i = 0
        while i < len(rest):
            tok = rest[i]
            if "test_guard" in tok:
                i += 1
                continue
            if tok in ("-c", "-e", "--eval") and i + 1 < len(rest):
                if contains_secret_literal(rest[i + 1]):
                    return "Project Rule 8: secrets (~/.secrets, .env, or .dev.vars) must never pass through an AI."
                i += 2
                continue
            if is_secret_path(tok) or "~/.secrets" in tok or "$HOME/.secrets" in tok:
                return "Project Rule 8: secrets (~/.secrets, .env, or .dev.vars) must never pass through an AI."
            i += 1

    return None


def evaluate(payload, branch_lookup=current_branch):
    """Return a PreToolUse decision dict for the given hook payload."""
    if not isinstance(payload, dict):
        return {"decision": "deny", "reason": "Malformed event"}

    tool_call = payload.get("toolCall")
    if not isinstance(tool_call, dict) or not tool_call.get("name"):
        return {"decision": "deny", "reason": "Malformed event"}
    tool_name = str(tool_call.get("name") or "").lower()
    args = tool_call.get("args")
    if not isinstance(args, dict):
        return {"decision":"deny","reason":"Missing arguments"}
    workspace_paths = payload.get("workspacePaths")
    if not isinstance(workspace_paths, list):
        workspace_paths = []

    # 1. File tools: block secrets (read + write)
    if tool_name in FILE_TOOLS or any(k in args for k in PATH_ARG_KEYS):
        for key in PATH_ARG_KEYS:
            val = args.get(key)
            if not val:
                continue
            if is_secret_path(val):
                return {
                    "decision": "deny",
                    "reason": "Project Rule 8: secrets (~/.secrets, .env, or .dev.vars) must never pass through an AI.",
                }

    # 2. Shell command tool: block secrets, main-branch push/merge, and destructive/unmerged wrangler commands
    if tool_name == "run_command":
        cmd = ""
        for key in CMD_ARG_KEYS:
            if args.get(key):
                cmd = str(args[key])
                break
        if cmd:
            default_cwd = workspace_paths[0] if workspace_paths else repo_root_from_script()
            active_cwd = default_cwd
            for seg in split_shell_segments(cmd):
                tokens = tokenize(seg)
                if not tokens:
                    continue
                if tokens[0] == "cd" and len(tokens) >= 2:
                    target = os.path.expanduser(tokens[1])
                    active_cwd = target if os.path.isabs(target) else os.path.normpath(os.path.join(active_cwd, target))
                    continue

                secret_reason = check_secret_segment(seg, tokens)
                if secret_reason:
                    return {"decision": "deny", "reason": secret_reason}

                git_reason = check_git_segment(tokens, active_cwd, branch_lookup=branch_lookup)
                if git_reason:
                    return {"decision": "deny", "reason": git_reason}

                wrangler_reason = check_wrangler_segment(tokens, active_cwd, branch_lookup=branch_lookup)
                if wrangler_reason:
                    return {"decision": "deny", "reason": wrangler_reason}

    return {"decision": "allow"}


def main():
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
        result = evaluate(payload)
    except Exception:
        result = {"decision": "deny", "reason": "Invalid hook input"}
    sys.stdout.write(json.dumps(result) + "\n")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
