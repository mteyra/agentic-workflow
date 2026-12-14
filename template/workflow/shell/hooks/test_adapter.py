import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class Adapters(unittest.TestCase):
    def test_registered_commands(self):
        for provider in ("codex", "claude"):
            cfg = ROOT / (".codex/hooks.json" if provider == "codex" else ".claude/settings.json")
            command = json.loads(cfg.read_text())["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
            cases = [("Bash", {"command": c}, True) for c in (
                "cat .env", "git push origin HEAD:main", "wrangler delete", "wrangler deploy")]
            cases += [("Bash", {"command": "cat .env.example"}, False)]
            cases += ([("apply_patch", {"command": "*** Add File: a/.dev.vars"}, True)]
                      if provider == "codex" else [("Read", {"file_path": "~/.secrets/synthetic"}, True)])
            for name, args, deny in cases:
                event = dict(tool_name=name, tool_input=args, cwd=str(ROOT))
                out = subprocess.check_output(command, input=json.dumps(event), cwd=ROOT, shell=True,
                    env={"CLAUDE_PROJECT_DIR": str(ROOT), "PATH": "/usr/bin:/bin"}, text=True)
                payload = json.loads(out)
                if deny:
                    self.assertEqual(payload["hookSpecificOutput"]["permissionDecision"], "deny")
                else:
                    self.assertEqual(payload, {})
