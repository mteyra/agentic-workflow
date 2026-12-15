# Operating Agentic Workflow

This guide covers Taskforce 2.0.0 and the T3 Code 0.1.16 interface. Start with [installation](README.md#make-it-part-of-your-project). Use one authoritative environment per active order.

[Conversation](#start-a-conversation) · [Tiers](#pick-a-tier) · [Models and context](#models-permissions-and-context) · [Instructions](#what-a-new-agent-reads) · [Launch](#prepare-a-native-order) · [Recovery and evidence](#follow-recover-and-identify-the-result) · [Try](#try-the-integrated-feature) · [Upgrade](#upgrade-or-adopt)

| What kind of rule is this? | How to tell |
| --- | --- |
| Enforced | A check in the factory, native adapter or project gate can actually reject an input. It applies only when that check runs. |
| Instruction | A project file directs an agent to follow a process. Confirm it was loaded. |
| Owner convention | A request for how conversations, decisions and Try should feel. Adopt it explicitly in existing projects. |
| Future work | No current automation is promised. See [deferred work](#deferred-work). |

## Start a conversation

1. In T3 select the correct environment. Use **Add project** for an authorized, trusted folder that is not registered yet. Use **New thread** and select the project. On web or desktop, Shift-click **New thread** to use the current project.
2. Check the path and branch. **Local** uses the project checkout. **Worktree** prepares another checkout. For discussion against existing files choose the intended existing checkout and ask for read-only work. Inspect project actions first. A worktree may have setup actions.
3. In the composer click the current model name or **Choose model**. Select one authorized provider instance and model. Check its effort control if present. Inspect the model picker’s **Permissions** menu. **Supervised** is the cautious choice for a new project. Use **Default** for ordinary interaction or **Plan** for a planning conversation where supported.
4. Type a request. Roles and tiers below are words in a message. T3 has no Taskforce role picker or tier switch. Sending a message invokes the selected model and may use quota. It does not by itself install or start a Taskforce definition.

**Question**

> Explain how this project stores preferences. Answer only. No edits, delegation or workflow launch.

**Project Architect**

> Act as Architect. Read the project agreement, state, decisions and open work. Confirm the checkout, base, constraints and any prior attempts. Help me design one outcome and a way to try it. State the lightest eligible tier, execution path and effective team. Prepare a precise order when needed. Wait for my decision. Follow the same run and return exceptions or the exact verified result. I decide acceptance and merge. My goal is …

**Workflow maintainer** — start in the Agentic Workflow checkout.

> Act as workflow maintainer. Read the root AGENTS.md, catalog and operating guide. Compare this recurring need with what exists. Propose the smallest reusable change, with source, rights, checks and limits. No downstream edits or publication.

A descriptive thread title helps a person find the conversation. It confers no permissions. The owner convention is to answer questions directly, treat discussion as design only and announce the tier and effective team before substantial work. A useful announcement is “STANDARD, local native path. Architect here, one Builder and a separate Verifier on the approved model. No Reviewer required. Waiting for your order decision.”

## Pick a tier

| Request to type | What follows |
| --- | --- |
| “QUICK if eligible. Correct the spelling in docs/usage.md and show the diff.” | One inconsequential prose change, one session, local diff and human review. Keep required evidence and CI. |
| “STANDARD. Design an archive filter, agree on fixtures and prepare an order for my approval.” | One immutable order, one owner decision, isolated implementation, deterministic tests and fresh independent verification. Use supervision unless the automatic boundary fits. |
| “CRITICAL. Review this permissions change. Establish rollback and identify the specialist reviews before edits.” | Supervised. Record risks, prove rollback, obtain owner authorization, use fresh reviewers for each risk and verify the full candidate. |

**Actual default.** The [order example](template/workflow/work-orders/TEMPLATE.json) starts at `STANDARD`. The [gate](template/workflow/gate.py) requires a tier. It never fills one in. The [native binder's policy](native/bridge.py) accepts only STANDARD with an empty risk list. No classifier converts chat to a tier. The [loop](template/workflow/LOOP.md) describes how to choose. Advice needs no order. Choose the lightest eligible path for work and follow stricter project rules.

**QUICK in the evidence gate.** Exactly one existing ordinary mode `100644` file matching `docs/[A-Za-z0-9_-]+\.md`, directly under `docs/`. For a typo, replace one line. The code counts exactly two changed diff lines in total without checking their direction. Each line after its diff marker must contain 1–120 characters from ASCII letters, spaces, period, comma, exclamation mark, question mark, apostrophe and hyphen. The one-edit prose rule still applies. Only one attempt. A new file, nested path, heading markup in the changed line, digit, code, test, root README or instruction change fails this shortcut. Check the meaning too. A policy change can look like prose. If using the bundled PR check even QUICK needs the compact order, candidate, approval evidence and report chain. It does not need an independent model. A failed eligibility check requires reclassification.

**Protected changes.** [taskforce.json](template/taskforce.json) defines case-insensitive sensitive path substrings, including tests, instructions, workflow files and profiles. A match, a declared risk or an explicit CRITICAL order requires CRITICAL, a risk list and rollback. The gate checks rollback evidence and matching reviews. People still have to establish that rollback works and review the risk. An owner asking for QUICK cannot waive these requirements.

## Models, permissions and context

Taskforce tiers govern the work. T3 permission modes govern individual agent actions. **Supervised** requests approval for commands and changes. **Auto-accept edits** accepts edits while asking about other actions. **Auto** lets supported providers review routine actions. **Full access** allows commands and edits without routine prompts. The 0.1.16 [built-in permission default](https://github.com/pingdotgg/t3code/blob/v0.1.16/packages/contracts/src/providerPolicy.ts) is Full access. Check the actual environment and project overrides. Provider and administrator restrictions still apply. None grants work-order approval. Native agent steps request `approval-required` (Supervised) and instruct agents to submit structured answers only. Trusted code performs Git and test operations.

| Role | Model selection in this version |
| --- | --- |
| Architect or maintainer | The T3 conversation's chosen instance, model and available options. |
| Native Builder | The reviewed baseline's `profiles.json` → `profiles.Builder`. |
| Native Independent verifier | A separate `profiles["Independent verifier"]` selection from the same file. It may use the same pair in a fresh context or a different authorized pair. |
| Specialist Reviewer or other supervised agent | Explicit selection for a separately authorized supervised context. The native lane never dispatches the Reviewer entry. |

This describes the shipped adapter. Older installed definitions keep their own bindings. Inspect the active definition and its approved baseline before drawing conclusions about a particular run.

The two native pairs must each exactly match an entry in `authorized`. Each has **only** `instanceId` and `model`. No reasoning field, inherited Architect effort, role-specific quota policy or automatic alternate is configured by Taskforce. An example mapping with placeholders follows. The shipped starter authorizes nobody.

```json
{
  "authorized": [
    {"instanceId": "approved-instance", "model": "approved-model"}
  ],
  "profiles": {
    "Builder": {"instanceId": "approved-instance", "model": "approved-model"},
    "Independent verifier": {"instanceId": "approved-instance", "model": "approved-model"},
    "Reviewer": null
  }
}
```

Check access and data eligibility on this environment before using real values. Keep credentials and billing details outside Git. If local identifiers themselves are sensitive, keep the mapping in an appropriate private project or use supervision. An available model is not permission to use it.

**Ordinary threads.** Open **Settings → Threads → New threads**. Inspect **Model**, **Workspace**, **Permissions** and the environment's **Fallback model**. Check **Project settings** for overrides. Defaults, retained draft choices and provider availability can differ. The composer shows the selection to check before sending. When options are available, use the effort indicator beside the model, for example **Reasoning effort** on Codex. The display may use bars. An environment fallback can affect new threads when the default is out of usage. The 0.1.16 [workflow agent implementation](https://github.com/pingdotgg/t3code/blob/v0.1.16/apps/server/src/workflows/WorkflowAgentThreads.ts) takes the explicit model path for Taskforce's supplied pairs.

Use the thread's **Copy → Thread ID** for CLI commands. Set `THREAD_ID` to that value. The first command below reads settings. The second changes an idle ordinary thread and requires explicit authorization. Use actual shell variables and supported options. Do not reassign an active order.

```sh
t3 thread configure "$THREAD_ID" --json
```

```sh
t3 thread configure "$THREAD_ID" --provider "$INSTANCE_ID" --model "$MODEL" --option reasoningEffort=high
```

**Multiple models.** On web or desktop, Shift-click several models in a new Git thread's picker and choose a base branch. Sending fans the same prompt out to separate threads and worktrees. Every recipient can receive data and consume quota. This does not assign roles, sequence corrections or attest a candidate. Use one model for normal conversation. See [T3 thread controls](https://t3.codes/docs/thread-sidebar).

**Switching.** A supported provider switch within a thread uses a [bounded portable handoff](https://t3.codes/docs/portable-handoffs). Short histories can fit. Long ones favor the original request, recent exchanges and selected outcomes. Attachments, private reasoning and raw tool state do not transfer. Some threads require a new chat. A new unrelated thread has no guaranteed prior conversation. Explicitly authorize the new recipient before exposing context. Re-read Git and live evidence, restate critical constraints and identify outstanding work. Do not start a second run. On quota loss or model mismatch, stop and preserve the claim. A changed binding needs reviewed configuration and a fresh decision where approval inputs change. Never silently change account.

## What a new agent reads

The distribution's root [AGENTS.md](AGENTS.md) governs maintenance here. The factory checks its manifest, copies the contents of `template/` into the project and records upstream hashes, layout and version in `.taskforce-lock.json`. Check the project's `taskforce.json` and lock against the trusted release. There is no live update subscription. From the project root, inspect both versions with

```sh
python3 -B -c 'import json, pathlib; print([(p, json.loads(pathlib.Path(p).read_text())["version"]) for p in ("taskforce.json", ".taskforce-lock.json")])'
```

- **Project thread.** Start at the generated project's own `AGENTS.md`. It directs the agent to `PROJECT.md`, `workflow/STATE.md`, `workflow/decisions.md`, the relevant `workflow/agents/*.md` role and, for substantial work, `workflow/LOOP.md`. Follow links to the order, reports and current project rules. Ask the agent to name what it read. Provider support for automatic instruction discovery varies.
- **Client integration.** `t3.json` suggests Worktree and offers the Test action, `python3 -B workflow/check.py`, with automatic execution on checkout creation off. [T3 settings can override it](https://t3.codes/docs/t3-json). The Codex `.codex/hooks.json` and Claude `.claude/settings.json` hook configurations call `workflow/shell/hooks/adapter.py`. The `.agents/hooks.json` entry uses `guard.py`. These are best-effort checks for supported events in clients that load and trust them. They do not load the role library or enforce all commands.
- **Native agents.** The trusted bridge explicitly supplies the pinned order, project overlay, state, decisions and Builder and Verifier instructions. The Builder receives parent files including tests and prior rejection evidence. The Verifier gets the exact files, full order-to-candidate diff and test receipt with Git proof. Neither should rely on the Architect's private conversation.

**Read one referenced thread.** Use **Copy → Thread link** (mobile **Copy thread**) and paste it into the authorized maintainer conversation. A generic copy-reference action can return a PR instead. Try “Read only this linked thread for the upgrade decision and unresolved objections. Cite the decision and compare it with the Git record. No edits.” With access, the maintainer uses `t3_thread_read` for the supplied thread and environment, starts with messages, pages back with `beforePosition`, and checks activity only as needed. For a local CLI inspection use `t3 thread show "$THREAD_ID" --messages 10 --json`. Keep output private. If access or context is missing, request a permitted excerpt. There is no background scanning of conversations by Taskforce.

## Prepare a native order

### Automatic execution boundary

Use a registered, trusted local Git project with **no remote**, an authoritative T3 Code 0.1.16 server, Workflows already enabled, the reviewed 2.0.0 files, Linux user namespaces, bubblewrap, Node, Git, `/usr/bin/python3` and `/usr/bin/prlimit`. See [the exercised versions](README.md#what-has-been-exercised). Check **Settings → Labs → Workflows** and the watched directory on the intended server. Installation is a separate authorized operation. No T3 upgrade is needed for this guide.

- Use a unique directory slug matching `[a-z0-9][a-z0-9-]{0,40}`, reviewed `main`, baseline acceptance tests under `tests/test_*.py`, protected role mapping and a risk-free STANDARD order. Only ordinary mode `100644` Python files under `src/` and `tests/` enter the runner. Path components use letters, digits and underscore. Total input limit is 48,000 bytes. Scope is one to four named source files, up to 24,000 bytes per submitted file. No deletions.
- Use standard-library tests and fixtures that fit the isolated read-only mount. No network services, external packages, privileged code or hidden data. Test command is `python3 -B -m unittest discover -s tests -v` with a 30-second process timeout, resource limits and a 12,000-byte output ceiling. Missing, skipped or ambiguous results block progress. This is a trusted-project boundary. Do not use it to process hostile code.
- Review all inputs and outputs for disclosure before sending them to any model. The adapter checks some sensitive patterns. It cannot certify data safety. Use [supervised delivery](#supervised-delivery) outside this boundary.

### Baseline and launch

1. The starter commit alone cannot run a feature. On a separate branch prepare the project overlay, state, decisions, an existing acceptance suite and approved profiles. Use the project's protected baseline process, including critical review for sensitive paths and proof of rollback. Run `python3 -B workflow/check.py` from the project. The owner must bring the reviewed baseline to `main` through that process. No blanket direct write to main is granted.
2. Check existing work and capacity. From the current reviewed main, create a dedicated branch and commit **only** a new `workflow/work-orders/WO-001.json` based on the template. Use a unique ID like `WO-001`, a short title like “Filter archived items”, exact paths, observable criteria, rationale, risks, rollback and any human steps. Verify the parent and full SHA. Keep it immutable. The following example assumes that order at the sibling project's HEAD. Replace the ID and project name consistently for later work.
3. In the trusted distribution directory set `ARCHITECT_THREAD` to the actual thread ID from the same environment. Inspect the existing journal first, then inspect the proposed binding. Confirm the base, order, model pairs, available capacity and project. A prior claim, pending decision or conflicting definition calls for reconciliation.

```sh
t3 workflow list --subject "${ARCHITECT_THREAD:?Set the Architect thread ID}" --json
ORDER_SHA=$(git -C ../example rev-parse HEAD)
python3 -B prepare.py ../example WO-001 "$ORDER_SHA" "$ARCHITECT_THREAD"
```

4. Only with installation authority, install the reviewed definition once. The binder writes under `$T3CODE_HOME/workflows` or `~/.t3/workflows`. If T3 watches a custom directory, confirm it matches first. It refuses to overwrite an existing binding. It checks managed baseline files against the trusted starter except the four project-owned files. Installation launches no agent.

```sh
python3 -B prepare.py ../example WO-001 "$ORDER_SHA" "$ARCHITECT_THREAD" --install
```

5. For this new definition, start once with the printed name and a stable key. A repeat with the same key refers to the same run. Never choose another key to recover a failure.

```sh
t3 workflow start tf-example-wo-001 --key WO-001 --json
```

6. The Architect sends a descriptive link, using the actual environment ID and returned run ID in `[Review the archive filter](/workflows?env=ENVIRONMENT_ID&run=RUN_ID)`. The owner opens it, reads the pinned order, location, models and effect of approval, then chooses **go** or **hold**. On web or desktop the command palette's **Open workflows → Needs you** is the fallback. See [T3 Workflows](https://t3.codes/docs/workflows).

**What a completed decision means.** Inspect the answer. Only an explicit go with an app session and time passes this check. Hold stops the run. A decision-only workflow can end there. In this implementation workflow, go allows the run to wait for capacity, claim work and execute. A completed approval step is no evidence that those later steps passed. A session stamp does not authenticate the person holding a shared device. Never signal, click or answer for the owner. A command review, launch, handoff, chat assent or saved JSON cannot substitute.

## Follow, recover and identify the result

The active Architect follows the same journal, checks linked agent activity and reports the verified outcome or the specific exception. Set `RUN_ID` from the existing record. Keep journal output private.

```sh
t3 workflow list --subject "$ARCHITECT_THREAD" --json
t3 workflow show "$RUN_ID" --json
git -C ../example status --short --branch
git -C ../example worktree list --porcelain
git -C ../example for-each-ref --format='%(refname) %(objectname)' refs/taskforce refs/heads/review
```

Match the order SHA, digest, base, live owner answer, actor IDs and latest completed step. Under `refs/taskforce/attempt/<order-sha>/<n>` the value is the **parent reserved**. Under `refs/taskforce/candidate/<order-sha>/<n>` it is the **implementation produced**. A claim can exist with no candidate. Inspect the linked agent activity for incomplete work. Failed runs can lack a final report. Report the known failures, current SHA, consumed claims, remaining allowance and next authorized action. Never treat missing evidence as permission to start over.

A consistent FAIL supplies the next Builder with the prior rejection and earlier failed findings. Verification is fresh for each exact candidate. Three claims maximum, including across interruptions. A turn retry inside a claim is different from a fresh claim. A missing provider, unknown finding, conflicting receipt, stale checkout or exhausted budget stops for reconciliation. Never clear a lease, move a claim or edit the approved order. The [historical importer](native/recover.py) handles a specific stopped v1 mixed FAIL/UNKNOWN case with separate authorization and re-verification of the existing candidate. Use it only for that documented exception. Inspect the original app answer, terminal journal, clean checkouts, store owner and matching claim and candidate refs first. Only the same project, order SHA and Architect ID are eligible. With separate authority add `--recover "$STOPPED_RUN"` to the inspection and installation commands. Use the printed recovery definition, a stable recovery key and a new app decision. The independent recheck consumes no new claim. Earlier claims remain spent. Stop on any conflict.

**Capacity.** The T3 pool serializes approved automated orders per project slug. The bridge checks occupied linked checkouts and unresolved claims against a ceiling of three. Bind subsequent work after earlier work finishes. Only matching clean, pinned historical checkouts with terminal T3 evidence can cease counting. Unknown, changed or unreadable inventory occupies capacity or stops inspection. Preserve all refs, journals and worktrees. If physical retirement is needed, verify completion, inactivity, unique data and durable backups first, then use supported lifecycle operations. Do not force removal.

**A successful result has two SHAs.** The workflow returns `candidate` and `head`. The latter is the report-only tip of `review/WO-001`. Its parent is the code the Verifier saw. These read-only commands show the distinction.

```sh
git -C ../example rev-parse review/WO-001 'review/WO-001^'
git -C ../example show review/WO-001:workflow/reports/WO-001.json
git -C ../example diff --name-only 'review/WO-001^' review/WO-001
git -C ../example diff "$ORDER_SHA" 'review/WO-001^'
```

Match the parent with the run's candidate, the report's `candidate`, `proof.candidate` and numbered candidate ref. Check the order, proof, separate Builder and Verifier IDs, criterion evidence, suite result, prior failures and overall PASS. Only the matching report file should follow the candidate. A later source edit invalidates that verdict.

For a local Try, after checking the diff, an authorized agent can prepare a disposable checkout of the exact implementation with `git -C ../example worktree add --detach ../try-wo-001 'review/WO-001^'`. Use a new path, the approved development environment and project-specific startup instructions. This checkout can occupy capacity until safely retired.

Show the owner the full candidate ID in the evidence, a readable review link, results, limitations, rollback and Try. Keep hashes out of routine titles. The owner decides the merge. The bundled GitHub check verifies the Git record with the base policy and runs project checks on the PR head. Review that trust boundary before enabling it. A green check cannot establish the owner’s identity.

## Supervised delivery

Use the project's existing process for remotes, different stacks, unqualified layouts, larger work and CRITICAL changes. Preserve canonical roles, generators, guards, branch rules, stricter provider restrictions, historical decisions and owner-only operations. Check freshness against the authoritative base, overlapping work, waiting PRs and active Builders. Stop at three waiting PRs or active Builders, or an earlier project limit. Do not stack.

For substantial work, pin the base, order digest, scope, tests, authorized actors and rollback. Obtain the applicable explicit owner decision. Use isolated T3 worktrees with the project's own toolchain. Record claims before implementation, preserve failed attempts and cap them at three. Run deterministic checks and use a fresh independent context against the exact candidate. For each critical risk require a separate fresh specialist verdict. Verify each correction and rerun the full suite. These steps require active supervision outside the native adapter. Return the evidence and Try for human acceptance. No automatic push, merge, external operation or deployment.

## Try the integrated feature

**Owner preference for adoption.** Keep existing project-specific Try requirements until deliberately reconciled. For an application, return a working preview of the complete candidate with the feature connected, the candidate SHA, a concise recap, two or three scenarios, known gaps and cleanup. Agents run the technical checks. Give the owner commands for optional reproduction or starting the preview where needed. Routine retesting is not the owner's job.

A worktree supplies code. Dependencies, services, databases, test data, accounts and authorized credential injection need a suitable development environment. Never paste secrets into chat. Confirm the preview serves the reviewed revision. When a prerequisite is missing, say what was tested and what remains unconnected. Define project-specific start, reset and cleanup commands during adoption.

**Hypothetical calendar feature.** Assume conversational logic, an authorized test calendar, a clock and timezone, and a way to read back actual state. Missing pieces must be explicit prerequisites or approved implementation scope. A component test can prove date parsing. An integrated check must follow the request through the conversation logic and calendar operation, read the resulting calendar state and compare it with the confirmation. The owner judges whether the interaction feels trustworthy.

1. Ask “Book a design review tomorrow at 10 for 30 minutes.” Verify one event on the intended date in the test timezone and an accurate confirmation.
2. Ask “Move it to the afternoon.” Expect clarification before a write, then one rescheduled event after specifying a time.
3. Simulate a denied write. Expect a clear explanation, no phantom success and no new event.

Record the IDs of test artifacts. Undo only the identified test changes with authorization. Reverting Git cannot unsend a message, remove an event or restore a database.

## Upgrade or adopt

Use a separate trusted distribution checkout per revision. For a clean managed project with a committed `native-v1` lock, run from the new distribution directory

```sh
git -C ../example switch -c review-taskforce-upgrade &&
python3 -B factory.py ../example --upgrade --dry-run
```

Review the plan first. Then, if authorized, apply and inspect it.

```sh
python3 -B factory.py ../example --upgrade &&
git -C ../example status --short &&
git -C ../example diff
```

Review new files too. A repeat of the same version on the unchanged starter plans zero paths. The factory does not commit upgrades or run the target's code. It preserves local edits when upstream bytes are unchanged. Collisions, missing files, bilateral edits, removed paths, unknown layouts, downgrades and upstream changes to project-owned files need reconciliation. Project-owned files are `PROJECT.md`, `profiles.json`, `workflow/STATE.md` and `workflow/decisions.md`. A preserved local modification to another managed file can still block native binding.

Keep the pre-upgrade commit and old distribution. Test the result in isolation, verify it independently and obtain owner review. On failure preserve wanted work and return to the clean prior checkout. There is no crash-atomic multi-file guarantee. Never force a lock onto an existing project. For unmanaged projects, generate a clean sibling, compare and propose a minimal additive integration. A project can explicitly pin a reviewed repository revision and [component path](CATALOG.md) in its own approved instructions. For a portable reference, record “Use Agentic Workflow at REVIEWED_FULL_SHA, path OPERATING.md, section Supervised delivery. Preserve this project’s existing rules. Review any revision change here.” Replace the placeholder and record the source location. No automatic adoption follows.

## Offline distribution checks

From the reviewed distribution root, use `python3 -B test_factory.py` and `python3 -B test_lanes.py`. In a trusted generated project, run `python3 -B workflow/check.py` on your dedicated review branch to execute guard tests and any project unit tests. Do not run unfamiliar project code in a sensitive environment.

**Known 2.0.0 discrepancy on committed main.** The factory runs checks before the initial commit, when the branch lookup has no resolved HEAD. All 18 starter checks pass there. On a freshly initialized project, running the same checks from committed `main` gives one error in [test_registered_commands](template/workflow/shell/hooks/test_adapter.py). The test assumes a simulated `wrangler deploy` event always gets a denial. The [guard](template/workflow/shell/hooks/guard.py) intentionally treats main differently. The [adapter](template/workflow/shell/hooks/adapter.py) returns an empty object, so the test cannot find `hookSpecificOutput`. An empty response supplies no permission. These checks feed synthetic data to a hook. They do not deploy anything.

To reproduce the supported review path, from the distribution directory with the freshly created, clean example use

```sh
git -C ../example switch -c review-starter &&
(cd ../example && python3 -B workflow/check.py)
```

Expect 18 passing starter checks on that branch. Keep any failing result on main visible. Do not skip tests or change the guard to get a green result. Check all real project changes on the exact candidate.

## Deferred work

Make the adapter test distinguish branch contexts in a future reviewed fix. Pre-submission Builder feedback, more visible approval and completion notifications, confirmed mobile delivery and a universal preview system are outside this release. The current runner tests submitted candidates. Follow the live journal. Define the actual preview commands in each adopting project.
