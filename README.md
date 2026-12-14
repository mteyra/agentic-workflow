# Agentic Workflow

I got tired of rebuilding my development workflow every time I changed models, coding apps, subscriptions or computers. I want to be able to put a project down, come back with different tools and find out what I decided, what I tried, what failed and which version I can actually use.

This is my personal, evolving system for doing that. **Taskforce** is the development workflow. The [catalog](CATALOG.md) lists what I use today. The [operating guide](OPERATING.md) is the practical reference for running it.

## A question, a small edit and a feature

These are ordinary messages I can type in a project conversation.

> Explain how we decide which files to include. Answer only. No changes.

> QUICK if eligible. In docs/usage.md change “List the file.” to “List the files.” Show me the diff.

> Act as Architect. Design a filter for archived items. Agree with me on what happens to old data and how I can try it. Tell me the tier and team before preparing an order. Wait for my decision.

A question needs no team. QUICK is deliberately narrow. A feature normally needs a reviewed scope, a Builder and an independent Verifier. Sensitive work gets extra review. The labels describe the process I want. Typing them does not start automation.

## What Taskforce does

For supported work the Architect and I agree on an immutable order. I check the exact scope and model choices in T3 and choose **go** or **hold**. T3 coordinates implementation in an isolated checkout, deterministic testing, independent review and any bounded corrections. I get the verified commit, evidence and a way to try the result. I decide what to merge.

One example of the difference between advice and enforcement is the **three-attempt limit**. Before starting a Builder, the [native workflow](native/taskforce.ts) reserves a numbered claim. The [Git bridge](native/bridge.py) checks the approved order, previous claims and commit chain, then creates the claim only if it is absent. It refuses a fourth. A failed implementation remains in the history. An interrupted attempt can consume a claim even without a finished candidate. Starting another conversation does not restore the budget.

| What I want to keep | Where it lives | What changing tools means |
| --- | --- | --- |
| Reasoning and roles | Short, readable instructions | Choose an authorized model and check how its client loads instructions and applies permissions. |
| Execution | T3 Code, a manual workflow definition and trusted local steps | Another orchestrator needs an adapter for approvals, isolation, claims and evidence. A new computer needs a suitable runtime. |
| Project knowledge | Git history, decisions, orders, tests and reports | These travel with the project when preserved. Local refs, live approvals, sessions and checkout state need separate care. |

## Try the starter locally

Use Git with your own author identity and Python 3.12. Choose an unused directory outside your projects. Review the source before running it. For repeatable installation, get the full public commit ID you trust and set `REVIEWED_SHA` to it. Keep this checkout separate from the project it creates.

```sh
git clone --single-branch --no-tags https://github.com/mteyra/agentic-workflow.git agentic-workflow &&
cd agentic-workflow &&
git switch --detach "${REVIEWED_SHA:?Set REVIEWED_SHA to the reviewed full Git SHA}" &&
test "$(git rev-parse HEAD)" = "$REVIEWED_SHA" &&
test -z "$(git status --porcelain)"
```

From that clean checkout, with a new sibling path named `example`, run

```sh
python3 -B factory.py ../example --dry-run &&
python3 -B factory.py ../example &&
git -C ../example status --short --branch
```

Expect a plan, then a local Git repository on `main` with the starter checks passing. Look at `../example/AGENTS.md`, `PROJECT.md` and `workflow/LOOP.md` inside the new project. No provider, remote, T3 registration or live workflow is created. The manifest checks file consistency. It cannot authenticate the release by itself.

For a first conversation, open **Add project** in T3, select the new directory, then **New thread**. Check the environment, workspace, single authorized provider, model and permission mode before you send anything. On a new setup, have the project owner authorize a suitable conversation account first. Ask the first question above. For implementation, use [the baseline and approval steps](OPERATING.md#prepare-a-native-order). Bring your own authorized accounts. Never put credentials into the project.

**Known 2.0.0 check limitation.** Creation runs 18 starter checks successfully before the initial commit. For subsequent project checks use a review branch. On committed `main` one adapter test expects a denial where the hook returns a neutral response. See [the reproduction and limits](OPERATING.md#offline-distribution-checks). This never authorizes deployment.

To check the distribution without calling a model, run `python3 -B test_factory.py` and `python3 -B test_lanes.py` from its root.

If you already have a project, [compare or upgrade it](OPERATING.md#upgrade-or-adopt) on a separate branch. Keep its decisions, toolchain and safeguards. Do not initialize over it.

## What has been exercised

This tree uses Taskforce **2.0.0**. Its factory, project skeleton, native code and tests retain the released behavior. The public documentation and manifest have their own Git revision. A prior release archive and this checkout have different bytes.

I used the automatic path for a bounded local Python CLI with 21 passing tests and fresh independent review. The tested host used Linux, T3 Code 0.1.16, Python 3.12.3, Git 2.43.0, Node 24.24.0 and bubblewrap 0.9.0. The automatic path requires an existing test baseline, no Git remote and small Python-only source changes. The [exact limits](OPERATING.md#automatic-execution-boundary) matter.

For a web application, remote repository, sensitive change or other stack I use [supervised delivery](OPERATING.md#supervised-delivery) with the project's own tools. Hook support varies by client. Tests can miss behavior. A fresh reviewer can be wrong. Hosted CI, cross-host recovery and phone notifications are outside the demonstrated guarantees.

I add a tool, prompt or skill to the catalog when it solves a real recurring problem and survives review. The [release notes](CHANGELOG.md) keep deferred work separate from current behavior. See the [MIT license](LICENSE) and [provenance notes](NOTICE.md).
