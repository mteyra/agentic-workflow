#!/usr/bin/env python3
"""Unit tests for the project's Antigravity PreToolUse guard, hooks.json, and skills."""
import json
import os
import re
import subprocess
import sys
import unittest

HOOKS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HOOKS_DIR, "..", "..", ".."))
sys.path.insert(0, HOOKS_DIR)

import guard  # noqa: E402


class TestGuardSecrets(unittest.TestCase):
    def test_denies_reading_home_secrets(self):
        res = guard.evaluate({
            "toolCall": {"name": "read_file", "args": {"Path": "~/.secrets/example-service.token"}},
            "workspacePaths": [REPO_ROOT],
        })
        self.assertEqual(res["decision"], "deny")

    def test_denies_reading_dotenv_and_dev_vars(self):
        for name in (".env", ".env.local", ".dev.vars", ".dev.vars.production"):
            res = guard.evaluate({
                "toolCall": {"name": "read_file", "args": {"Path": os.path.join(REPO_ROOT, name)}},
                "workspacePaths": [REPO_ROOT],
            })
            self.assertEqual(res["decision"], "deny", f"Should deny {name}")

    def test_allows_secret_templates(self):
        for name in (".env.example", ".env.sample", ".env.template", ".dev.vars.example", ".dev.vars.template"):
            res = guard.evaluate({
                "toolCall": {"name": "read_file", "args": {"Path": os.path.join(REPO_ROOT, name)}},
                "workspacePaths": [REPO_ROOT],
            })
            self.assertEqual(res["decision"], "allow", f"Should allow {name}")

    def test_denies_cat_secrets_and_dev_vars_commands(self):
        for cmd in ("cat ~/.secrets/example-events.token", "cat .env", "head -n 5 .dev.vars", "grep x < .env"):
            res = guard.evaluate({
                "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}},
                "workspacePaths": [REPO_ROOT],
            })
            self.assertEqual(res["decision"], "deny", f"Should deny: {cmd}")

    def test_allows_ls_secrets_for_filename_audit(self):
        res = guard.evaluate({
            "toolCall": {"name": "run_command", "args": {"CommandLine": "ls -1 ~/.secrets"}},
            "workspacePaths": [REPO_ROOT],
        })
        self.assertEqual(res["decision"], "allow")

    def test_denies_inline_interpreter_secret_access(self):
        cmds = (
            'python3 -c \'open(".env").read()\'',
            'python3 -c \'open(".dev.vars").read()\'',
            'python3 -c \'open("/home/example/.secrets/foo").read()\'',
            'node -e \'require("fs").readFileSync(".env.local", "utf8")\'',
            'bash -c "cat .env"',
            'bash -c "cat .dev.vars"',
            'sh -c "head -n 1 ~/.secrets/example-events.token"',
        )
        for cmd in cmds:
            res = guard.evaluate({
                "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}},
                "workspacePaths": [REPO_ROOT],
            })
            self.assertEqual(res["decision"], "deny", f"Should deny inline secret access: {cmd}")

    def test_allows_safe_inline_interpreter_and_templates(self):
        cmds = (
            'python3 -c \'open(".env.example").read()\'',
            'python3 -c \'open(".dev.vars.template").read()\'',
            'python3 -c \'import os; print(os.environ.get("PATH"))\'',
            'node -e \'console.log(process.env.NODE_ENV)\'',
            'bash -c "cat .env.example"',
            'bash -c "ls -1 ~/.secrets"',
        )
        for cmd in cmds:
            res = guard.evaluate({
                "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}},
                "workspacePaths": [REPO_ROOT],
            })
            self.assertEqual(res["decision"], "allow", f"Should allow safe inline command: {cmd}")

    def test_allows_normal_commands_and_unit_tests(self):
        for cmd in (
            "cat .env.example",
            "env NODE_ENV=test npm test",
            "python3 -m unittest discover -s workflow/shell/hooks -v",
        ):
            res = guard.evaluate({
                "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}},
                "workspacePaths": [REPO_ROOT],
            })
            self.assertEqual(res["decision"], "allow", f"Should allow: {cmd}")


class TestGuardMainBranch(unittest.TestCase):
    def test_denies_push_to_main_variants(self):
        cases = [
            ("git push origin main", "feature/check"),
            ("git push origin HEAD:main", "feature/check"),
            ("git push --all origin", "feature/check"),
            ("git push --mirror origin", "feature/check"),
            ("git push", "main"),
            ("git push origin HEAD", "main"),
        ]
        for cmd, br in cases:
            res = guard.evaluate(
                {"toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}},
                branch_lookup=lambda _, b=br: b,
            )
            self.assertEqual(res["decision"], "deny", f"Should deny {cmd} on {br}")

    def test_allows_push_feature_branch(self):
        for cmd in ("git push", "git push origin HEAD", "git push -u origin feature/check"):
            res = guard.evaluate(
                {"toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}},
                branch_lookup=lambda _: "feature/check",
            )
            self.assertEqual(res["decision"], "allow", f"Should allow {cmd}")

    def test_denies_merge_on_main_and_allows_merge_main_into_feature(self):
        res_deny = guard.evaluate(
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "git merge feature/check"}}},
            branch_lookup=lambda _: "main",
        )
        self.assertEqual(res_deny["decision"], "deny")

        res_allow = guard.evaluate(
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "git merge main"}}},
            branch_lookup=lambda _: "feature/check",
        )
        self.assertEqual(res_allow["decision"], "allow")


class TestGuardWrangler(unittest.TestCase):
    def test_always_denies_wrangler_delete(self):
        cmds = (
            "wrangler delete",
            "wrangler delete --name example",
            "wrangler --config wrangler.toml delete",
            "wrangler -c wrangler.toml -e prod delete",
            "npx wrangler delete",
            "nix develop -c wrangler delete",
            "npm exec -- wrangler delete",
            "pnpm dlx wrangler delete",
            "bunx wrangler delete",
        )
        for br in ("main", "wo-002-vault"):
            for cmd in cmds:
                res = guard.evaluate(
                    {"toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}},
                    branch_lookup=lambda _, b=br: b,
                )
                self.assertEqual(res["decision"], "deny", f"Should deny `{cmd}` on {br}")

    def test_denies_unmerged_wrangler_deploy_and_publish(self):
        cmds = (
            "wrangler deploy",
            "wrangler publish",
            "wrangler --env prod deploy",
            "wrangler -c custom.toml deploy",
            "wrangler --env-file .dev.vars.example deploy",
            "npx -y wrangler deploy",
            "nix develop -c wrangler deploy",
            "wrangler deploy --dry-run=false",
            "env CLOUDFLARE_ACCOUNT_ID=abc wrangler deploy",
        )
        for cmd in cmds:
            res = guard.evaluate(
                {"toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}},
                branch_lookup=lambda _: "wo-002-vault",
            )
            self.assertEqual(res["decision"], "deny", f"Should deny `{cmd}` on feature branch")

    def test_allows_wrangler_dry_run_and_dev_on_feature_branch(self):
        cmds = (
            "wrangler deploy --dry-run",
            "nix develop -c wrangler deploy --dry-run --outdir dist",
            "npx wrangler dev",
            "wrangler types",
            "wrangler whoami",
        )
        for cmd in cmds:
            res = guard.evaluate(
                {"toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}},
                branch_lookup=lambda _: "wo-002-vault",
            )
            self.assertEqual(res["decision"], "allow", f"Should allow `{cmd}` on feature branch")

    def test_allows_wrangler_deploy_on_main_and_mentions_in_other_commands(self):
        res_main = guard.evaluate(
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "nix develop -c wrangler deploy"}}},
            branch_lookup=lambda _: "main",
        )
        self.assertEqual(res_main["decision"], "allow")

        for cmd in (
            'git commit -m "block wrangler delete and wrangler deploy"',
            'rg "wrangler delete" workflow/',
            'echo "wrangler deploy"',
        ):
            res = guard.evaluate(
                {"toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}},
                branch_lookup=lambda _: "wo-002-vault",
            )
            self.assertEqual(res["decision"], "allow", f"Should not false-positive on `{cmd}`")


class TestHookSubprocessAndGeneratedFiles(unittest.TestCase):
    def test_subprocess_returns_valid_json_and_zero_exit(self):
        agents_dir = os.path.join(REPO_ROOT, ".agents")
        with open(os.path.join(agents_dir, "hooks.json"), encoding="utf-8") as f:
            hooks_cfg = json.load(f)
        cmd = hooks_cfg["taskforce-guard"]["PreToolUse"][0]["hooks"][0]["command"]

        ok_payload = json.dumps({
            "toolCall": {"name": "read_file", "args": {"Path": os.path.join(REPO_ROOT, "workflow/STATE.md")}},
            "workspacePaths": [REPO_ROOT],
        })
        proc = subprocess.run(
            cmd, shell=True, cwd=agents_dir, input=ok_payload, text=True, capture_output=True, check=False
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["decision"], "allow")

        deny_payload = json.dumps({
            "toolCall": {"name": "run_command", "args": {"CommandLine": "wrangler delete"}},
            "workspacePaths": [REPO_ROOT],
        })
        proc2 = subprocess.run(
            cmd, shell=True, cwd=agents_dir, input=deny_payload, text=True, capture_output=True, check=False
        )
        self.assertEqual(proc2.returncode, 0, proc2.stderr)
        out2 = json.loads(proc2.stdout)
        self.assertEqual(out2["decision"], "deny")
        self.assertTrue(out2.get("reason"))

        for bad_input in ("{not-json", json.dumps({"toolCall": "bad"})):
            proc3 = subprocess.run(
                cmd, shell=True, cwd=agents_dir, input=bad_input, text=True, capture_output=True, check=False
            )
            self.assertEqual(proc3.returncode, 0, proc3.stderr)
            self.assertEqual(json.loads(proc3.stdout)["decision"], "deny")

    def test_roles(self):
        for role in ("builder","verifier","reviewer"):
            self.assertTrue(os.path.isfile(os.path.join(REPO_ROOT,"workflow/agents",role+".md")))

if __name__=="__main__":
    unittest.main()
