<h1 align="center">Agentic Workflow</h1>

<p align="center">
  <strong>A portable workflow for AI coding agents.</strong><br>
  Change models, apps or machines without losing the decisions behind your code.
</p>

<p align="center">
  <a href="#how-to-set-it-up">Quick start</a> &nbsp;·&nbsp;
  <a href="OPERATING.md">Operating guide</a> &nbsp;·&nbsp;
  <a href="CATALOG.md">Catalog</a>
</p>

---

<div align="justify">

It feels like a new frontier model comes out every week. I like trying them, but I got tired of spending my first conversation with a new agent reconstructing my last conversation with the old one.

</div>

---

### So I made everything replaceable

All my subscriptions in one location.&emsp;&nbsp;All my projects reachable from anywhere.&emsp;&nbsp;And all my reasoning saved persistently on Git.

<br>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/architecture-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/architecture-light.svg">
    <img alt="Agentic Workflow architecture: swappable machines, coding app, and model subscriptions above a durable Git repository" src="docs/architecture-light.svg" width="100%">
  </picture>
</p>

<p align="center">
  Swap any part of the stack:
  <a href="docs/CUSTOMIZING.md#change-subscriptions">subscriptions</a> &nbsp;·&nbsp;
  <a href="docs/CUSTOMIZING.md#change-machines">machines</a> &nbsp;·&nbsp;
  <a href="docs/CUSTOMIZING.md#change-coding-apps">coding apps</a> &nbsp;·&nbsp;
  <a href="docs/CUSTOMIZING.md#change-git-hosts">Git hosts</a>
</p>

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

## How to set it up

<div align="justify">

**New project** (requires Python 3.12 and Git — works with any coding agent, with or without T3 Code):

</div>

```sh
git clone https://github.com/mteyra/agentic-workflow.git &&
cd agentic-workflow &&
python3 -B factory.py ../my-project
```

<div align="justify">

Open `my-project`, describe your project in `PROJECT.md`, and start your agent from `AGENTS.md`. Decisions go in `workflow/decisions.md` and current progress lives in `workflow/STATE.md`, so any new agent picks up where the last one left off.

**Existing repository:** generate a clean sibling or compare the starter on a branch using the [adoption and upgrade guide](OPERATING.md#upgrade-or-adopt) so your project keeps its own rules.

**Automated T3 loop:** register the repository in T3 Code, add your approved provider/model pairs to `profiles.json`, and follow [native T3 setup](OPERATING.md#prepare-a-native-order) to run the automated Builder, sandboxed tests and fresh Verifier loop.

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
