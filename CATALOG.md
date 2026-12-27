# Agentic Workflow catalog

The first component is **Taskforce 2.0.0**. Its parts below ship together at their existing paths. The operating guide contains [copyable prompts](OPERATING.md#start-a-conversation) and [setup steps](OPERATING.md#prepare-a-native-order). There is no separate skill pack to install.

| Component | Use and entry point | Requirements and boundary |
| --- | --- | --- |
| Project factory | [factory.py](factory.py) checks [manifest.json](manifest.json), creates from [template](template/) or plans a managed upgrade. | Git and Python 3.12. New path or clean locked upgrade branch. No provider needed. |
| Project agreement | Start at [template/AGENTS.md](template/AGENTS.md), then [project overlay](template/PROJECT.md), [state](template/workflow/STATE.md), [decisions](template/workflow/decisions.md) and [loop](template/workflow/LOOP.md). | The factory copies these to the project. Its owner supplies the project knowledge. The agreement covers interrupted approvals and the loop covers checkout admission. |
| Portable roles | [Builder](template/workflow/agents/builder.md), [Verifier](template/workflow/agents/verifier.md) and [Reviewer](template/workflow/agents/reviewer.md). | The Architect is the ongoing conversation. Reviewer is for supervised risk review. [Profiles](template/profiles.json) start empty. |
| Evidence and policy | [Order](template/workflow/work-orders/TEMPLATE.json), [report](template/workflow/reports/TEMPLATE.json), [sensitive paths](template/taskforce.json), [gate](template/workflow/gate.py) and [recorder](template/workflow/record.py). | Git and Python. Validate scope, attempts and evidence. Check human authorization in its original channel. |
| Project checks | [Check runner](template/workflow/check.py), [hook implementations and tests](template/workflow/shell/hooks/), [T3 action](template/t3.json) and [optional PR check](template/.github/workflows/check.yml). | Review hook trust, client compatibility and CI permissions per project. The PR check sits inside the template. |
| T3 adapter | [Prepare](prepare.py) binds one order to the [manual workflow](native/taskforce.ts), [Git and test bridge](native/bridge.py), [capacity checks](native/lanes.py) and [limited historical importer](native/recover.py). | T3 Code 0.1.16 on the [qualified setup](OPERATING.md#automatic-execution-boundary). Keep the trusted release outside the project. |
| Offline checks | [Factory tests](test_factory.py) and [lane tests](test_lanes.py). | Disposable Git repositories, Python and local Git. No agent calls. |

## Where additions belong

This catalog describes reviewed material that exists in this revision. [Maintainer instructions](AGENTS.md) govern contributions to this repository. [Provenance](NOTICE.md) covers the original components. A new entry should make it possible to find the source, understand the problem, run a small example and see prerequisites, origin, rights and tested versions.

A project can adopt a specific component by recording the repository, full reviewed commit, relative path, intended use and any local exceptions in its own approved instructions. Review later changes explicitly. A link alone does not load a skill or change an agent's behavior.
