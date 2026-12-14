# Provenance

Agentic Workflow includes the Taskforce 2.0.0 factory, role instructions, templates, local checks and T3 integration. The project guard and associated tests in [the hook directory](template/workflow/shell/hooks/) were adapted from earlier private project work. The guard retains its derivation notice. The [MIT license](LICENSE) covers the material contributed here.

The T3 adapter uses the T3 Code workflow interface. The hook configurations target client-specific event formats. Git, Python, Node, bubblewrap, system utilities, T3 Code, provider clients and model services are external prerequisites where used. Their terms and licenses remain their own. No model weights, provider clients or third-party skill collections are bundled.

The [optional project check](template/.github/workflows/check.yml) references [actions/checkout](https://github.com/actions/checkout/tree/11bd71901bbe5b1630ceea73d27597364c9af683) at a pinned revision. Its code is retrieved separately when that check runs.
