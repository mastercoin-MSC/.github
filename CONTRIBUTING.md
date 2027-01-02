# Contributing to Mastercoin (`mastercoin-MSC`)

Thank you for helping strengthen Bitcoin's original token layer. No claims are required — check open pull requests to avoid duplicating work, and open a PR when your change is ready.

## Where to Contribute

- **[mastercoin-core](https://github.com/mastercoin-MSC/mastercoin-core)** — Reference C++ L1 node, 27-crate Rust workspace, Web Wallet, Signet Verifier/Faucet, and `mastercoin.org` source. Read [`mastercoin-core/CONTRIBUTING.md`](https://github.com/mastercoin-MSC/mastercoin-core/blob/main/CONTRIBUTING.md) and browse [Attack Cards](https://github.com/mastercoin-MSC/mastercoin-core/blob/main/doc/mastercoin/ATTACK-CARDS.md) or [`good first issue`](https://github.com/mastercoin-MSC/mastercoin-core/labels/good%20first%20issue).
- **[why-mastercoin-matters](https://github.com/mastercoin-MSC/why-mastercoin-matters)** — Evidence-graded research and briefing record. Read [`why-mastercoin-matters/CONTRIBUTING.md`](https://github.com/mastercoin-MSC/why-mastercoin-matters/blob/main/CONTRIBUTING.md).
- **[records-demo](https://github.com/mastercoin-MSC/records-demo)** — Record Vault demo, `@mastercoin/records` SDK, and Signet recorder. Read [`records-demo/AGENTS.md`](https://github.com/mastercoin-MSC/records-demo/blob/main/AGENTS.md).
- **Do not open PRs against `mastercoin-org`** — it is an auto-synced GitHub Pages deployment mirror. Edit `web/mastercoin-org/` inside `mastercoin-core` instead.

## Ground Rules Across the Organisation

1. **DCO sign-off:** Sign off every commit with `git commit -s` (no CLA).
2. **Pull requests target `main`:** Never push directly to `main`, tags, or releases.
3. **Consensus compatibility is strict:** L1 changes preserve Omni Core `v0.12.0.1` parity unless explicitly gated behind `NEVER_ACTIVATED_BLOCK` and reviewed by outside human reviewers.
4. **Honest verification:** Post the exact commands and test counts you ran. Partial, honest adversarial reports are valuable contributions.

## Community & Support

- Portal & docs: https://mastercoin.org/docs/
- Onboarding guide: https://mastercoin.org/contribute.html
- Discord: https://discord.gg/MDj3gHpMA9
- Security reports (private only): see [SECURITY.md](SECURITY.md)
