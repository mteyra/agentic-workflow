# Customizing Agentic Workflow

Every layer above Git is replaceable. Keep the same project history and role files while swapping tools, subscriptions, machines or hosts.

## Change subscriptions

If you drop a provider or switch to a new model, [approve a new role mapping](../OPERATING.md#models-permissions-and-context) in `profiles.json` before the next order. The [role instructions](../template/workflow/agents/) stay the same.

## Change machines

The repository travels across operating systems and clouds (`macOS`, `Linux`, `Windows`, local workstations, or remote Linux VMs). Set up compatible tools, accounts and permissions on the new machine. Live jobs and approvals stay on the original host.

## Change coding apps

You can point any coding agent at the same project files starting from `AGENTS.md`. To automate the full build-and-verify loop in another app, provide an [adapter](../native/) for approvals, isolated work and verification.

## Change Git hosts

Moving off GitHub to GitLab, a self-hosted remote, or local-only Git keeps every commit ID intact. Replacing Git itself would require equivalents for worktrees and the checks that tie each verdict to an exact commit.
