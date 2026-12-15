<h1 align="center">Agentic Workflow</h1>

<p align="center">
  <strong>A portable workflow for AI coding agents.</strong><br>
  Change models, apps or machines without losing the decisions behind your code.
</p>

<p align="center">
  <a href="#try-the-starter-locally">Quick start</a> &nbsp;·&nbsp;
  <a href="OPERATING.md">Operating guide</a> &nbsp;·&nbsp;
  <a href="CATALOG.md">Catalog</a>
</p>

---

<div align="justify">

It feels like a new frontier model comes out every week. I like trying them. I got tired of spending my first conversation with a new agent reconstructing my last conversation with the old one.

Moving the code took one command. The rest was buried in old chats.

*Why did we rule that out? Which version passed the tests? Where did we leave off?*

</div>

> **I wanted `git clone` to bring my workflow with it.**

---

## How I made everything replaceable

<div align="justify">

I wanted to change which model builds the next feature without changing how I know it works. So I split the workflow into three parts. **Models** fill roles, **T3 Code** coordinates them, and **Git** keeps the project’s memory.

</div>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/architecture-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/architecture-light.svg">
    <img alt="Agentic Workflow architecture: swappable machines, coding app, and model subscriptions above a durable Git repository" src="docs/architecture-light.svg" width="100%">
  </picture>
</p>

<div align="justify">

**Change subscriptions.** If I drop Gemini or switch to Claude, I just [approve a new role mapping](OPERATING.md#models-permissions-and-context) before the next order. The [role instructions](template/workflow/agents/) stay the same.

**Change machines.** The repository travels across operating systems and clouds. I set up compatible tools, accounts and permissions on the new machine. Live jobs and approvals stay on the original host.

**Change coding apps.** I can point a new agent at the same project files. To automate the workflow in another app, I’d need an [adapter](native/) for approvals, isolated work and verification.

**Change Git hosts.** Moving off GitHub keeps every commit ID intact. Replacing Git itself would require equivalents for worktrees and the checks that tie each verdict to an exact commit.

</div>

---

## Working with Taskforce

<div align="justify">

**Taskforce** is the development workflow I use with this setup. You talk through a feature with the Architect, agree on what counts as done and approve one work order. For an eligible STANDARD change, T3 handles the handoffs from there.

</div>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/workflow-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/workflow-light.svg">
    <img alt="Working with Taskforce: recursive alignment between you and the Architect, Work Order approval, automated Builder, Tests, and Verifier loop in T3, returning a verified review branch" src="docs/workflow-light.svg" width="100%">
  </picture>
</p>

<div align="justify">

Taskforce allows [three attempts in total](native/bridge.py), including the first build. It stops if the evidence is unclear or the last attempt fails.

You don’t have to pick a mode. The Architect [chooses the lightest eligible tier](OPERATING.md#pick-a-tier). A typo in docs stays in one session with **QUICK**, features default to **STANDARD**, and sensitive work gets specialist review and tested rollback under **CRITICAL**.

</div>

---

## Try the starter locally

<div align="justify">

You need Python 3.12 and Git with your author identity configured. Review the [starter script](factory.py), then run these commands where both directory names are free.

</div>

```sh
git clone https://github.com/mteyra/agentic-workflow.git &&
cd agentic-workflow &&
python3 -B factory.py ../my-project
```

<div align="justify">

The starter runs **18 checks** and creates a separate Git repository. Open `my-project`, fill in `PROJECT.md` and point your coding agent at `AGENTS.md`. You can start without T3.

</div>

### Make it part of your project

<div align="justify">

Try the handoff yourself. Record a decision and the alternative you ruled out in `workflow/decisions.md`. Update `workflow/STATE.md` with the next step. On a working branch, commit both and ask a fresh agent to start at `AGENTS.md`. Can the new agent explain where you left off and why?

For an existing repository, [compare the starter on a branch](OPERATING.md#upgrade-or-adopt) and keep your project’s own rules. For [native T3 automation](OPERATING.md#prepare-a-native-order), register the project and get its acceptance tests and provider profiles approved on `main` before the first order.

</div>

---

## What has been exercised

<div align="justify">

**Three builds passed all 16 tests. Independent review caught defects in each.**

The first pilot was a read-only Git tool. On the third attempt, the Verifier spotted a case where reading a Git split index changed a file's timestamp. Taskforce enforced its [three-attempt limit](native/bridge.py) and stopped.

A separately approved fix made the tool skip that layout and explain why. It passed independent verification and **all 21 tests**, including five new regression checks.

Taskforce 2.0.0 supports [automatic execution](OPERATING.md#automatic-execution-boundary) for small, local Python changes with existing tests and no Git remote. Other stacks use [supervised delivery](OPERATING.md#supervised-delivery) with their own tools.

</div>

<details>
<summary>Tested environment and offline checks</summary>

Linux, T3 Code 0.1.16, Python 3.12.3, Git 2.43.0, Node 24.24.0 and bubblewrap 0.9.0.

Run the distribution checks from the repository root.

```sh
python3 -B test_factory.py &&
python3 -B test_lanes.py
```

For generated projects, rerun checks on a [review branch](OPERATING.md#offline-distribution-checks). In 2.0.0 one adapter test incorrectly expects a denial on committed `main`.

</details>

---

<p align="center">
  <a href="CHANGELOG.md">Release notes</a> &nbsp;·&nbsp;
  <a href="LICENSE">MIT license</a> &nbsp;·&nbsp;
  <a href="NOTICE.md">Provenance</a>
</p>
