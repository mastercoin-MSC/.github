<h1 align="center">
  <img src="./mastercoin-logo.svg" alt="Mastercoin" width="136" height="136" /><br />
  Mastercoin
</h1>

<p align="center">
  <a href="https://mastercoin.org/">mastercoin.org</a> ·
  <a href="https://mastercoin.org/docs/">Docs</a> ·
  <a href="https://mastercoin.org/download.html">Download v24.1.0rc1</a> ·
  <a href="https://wallet.mastercoin.org/">Web Wallet</a> ·
  <a href="https://signet.mastercoin.org/">Signet Verifier</a> ·
  <a href="https://faucet.mastercoin.org/">Faucet</a> ·
  <a href="https://records-demo.mastercoin.org/">Records Demo</a> ·
  <a href="https://mastercoin.org/security.html">Security &amp; PGP</a> ·
  <a href="https://mastercoin.org/status.html">Live Status</a> ·
  <a href="https://discord.gg/MDj3gHpMA9">Discord</a>
</p>

Mastercoin is the original token layer on Bitcoin — the protocol that began with the August 2013 Exodus crowdsale and became the Omni Layer. This organisation is its historic home, and as of December 2026 it is active again.

<!-- latest-update:start -->
**Latest update:** [002: Phases 0–2 Complete — the signed 24.1 release, the first recorded award, and a proposal to retire the activation multisigs](https://mastercoin.org/updates/002-phases-0-2-complete.html)
<!-- latest-update:end -->

**Recorded awards:** see [the awards on the Hall of Contributors](https://mastercoin.org/contributors.html#recorded-awards), starting with [Alexis (hypothesis-next) — Award 2027-001](https://mastercoin.org/contributors/awards/2027-001-alexis/) (GPG-signed, anchored in Bitcoin mainnet block `#982,651`).

> "The original vision was to take Bitcoin and build on top of it. People who I know who do computer science would recognize the analogy of building protocols on top of each other. For instance, we have ethernet, which is a pretty low-level communication protocol and on top of that we run TCP/IP and on top of that, we run HTTP."
> — J.R. Willett, inventor of Mastercoin

That was the HTTP era — everything in the clear. And now, the natural progression is HTTPS: the same layer, the same assets, the same chain underneath — private by default.

## The revival

**[mastercoin-core](https://github.com/mastercoin-MSC/mastercoin-core)** is the maintained forward implementation of Omni Core, stewarded here under the original Mastercoin name (`mastercoin-qt`, `mastercoind`, `mastercoin-cli` alongside backward-compatible `omnicore*` aliases). Mainnet L1 stays 100% consensus-compatible with Omni Core `v0.12.0.1` — the full Bitcoin mainnet replay matched every checkpoint including block `980,413`, and the first GPG-signed pre-release (`v24.1.0rc1`) is published — while active development builds out the full stack:

- **Docs & Specifications Hub:** [mastercoin.org/docs](https://mastercoin.org/docs/) — 27 rendered specifications and guides synced directly from `doc/mastercoin/` (`MASTERCOIN-SPEC.md`, `REVIVAL-ROADMAP.md`, `WHITEPAPER-AUDIT.md`, `FEATURE-GATES.md`, and more).
- **Why Mastercoin Matters:** [why-mastercoin-matters](https://github.com/mastercoin-MSC/why-mastercoin-matters) — the public research and briefing record: why this protocol matters to the world, the evidence behind each claim, and an open research programme for humans and AI agents.
- **Where the Roadmap Stands (Jan 2027):** Phases 0–2 are complete (Omni `v0.12.0.1` replay match + signed `v24.1.0rc1` pre-release, inherited feature-gate inventory, and non-custodial Rust commerce rails). Phase 3 upgrades (including removing legacy STO fees), shielded privacy (`MCPT` / `mastercoin-shielded`), and L1 QSB remain gated at `NEVER_ACTIVATED_BLOCK` or Signet-only on mainnet pending outside review and audit.
- **The 2013 Whitepaper, 10/10 Accounted For:** Every capability audited in [WHITEPAPER-AUDIT.md](https://github.com/mastercoin-MSC/mastercoin-core/blob/main/doc/mastercoin/WHITEPAPER-AUDIT.md) is live on mainnet, built in `rust/`, or specified to wire-format precision across L1 and L2 (issuance, crowdsales, MetaDEx/DEx, non-custodial 2-of-3 e-commerce escrow & Private Web-of-Trust, bonded pegged currencies, guardian-reversible savings, rate-limited addresses, L2 adaptor-signature DLC conditional contracts, oracle quorums, and DAC shareholder voting).
- **Beyond the Whitepaper — Post-Quantum, Private & Cross-Chain:**
  - **Plonky3 STARK & Hybrid-PQ Shielded Layer:** Hash-only zero-trusted-setup STARK proofs (`mastercoin-stark`, Signet rehearsal live) plus `ML-KEM-768 + X25519` envelopes, 64-bit Bulletproofs, Triptych sender rings, and `msc1...` PQ subaddresses (`mastercoin-shielded`).
  - **Quantum-Safe Bitcoin (`QSB`):** Hash-based bare-script post-quantum L1 spend authorization (`qs1`/`qsb1`) and public-only multi-GPU fleet grinding; L1 QSB stays gated at `NEVER_ACTIVATED_BLOCK` on mainnet.
  - **Pair-Agnostic Cross-Chain Atomic Swaps (`mastercoin-swap`):** Trustless `SwapLeg` atomic swaps targeting `BTC/MSC ↔ XMR` first via `secp256k1 ↔ ed25519` cross-curve DLEQ adaptor signatures with zero custodial bridges.
  - **Modular 27-Crate Rust Workspace (`rust/`):** 13 pure-`std` zero-`crates.io` crates, 7 RustCrypto-custody crates (via `mastercoin-shielded`'s `chacha20poly1305` + `argon2`), and 7 isolated Plonky3 STARK boundary crates (`mastercoin-ledger-core` itself has zero `[dependencies]`).

## Active repositories

| Repository | Purpose | Live / Entry |
| --- | --- | --- |
| **[mastercoin-core](https://github.com/mastercoin-MSC/mastercoin-core)** | Reference C++ L1 node (Bitcoin Core 24.1 + Omni `v0.12.0.1`), 27-crate Rust workspace, Web Wallet, and `mastercoin.org` source | [mastercoin.org](https://mastercoin.org/) · [Releases](https://github.com/mastercoin-MSC/mastercoin-core/releases) |
| **[why-mastercoin-matters](https://github.com/mastercoin-MSC/why-mastercoin-matters)** | Evidence-graded research, governance, culture, and briefing record | [README](https://github.com/mastercoin-MSC/why-mastercoin-matters) |
| **[records-demo](https://github.com/mastercoin-MSC/records-demo)** | Client-side encrypted attestations anchored to Bitcoin (OpenTimestamps & Signet Class C) + `@mastercoin/records` SDK | [records-demo.mastercoin.org](https://records-demo.mastercoin.org/) |
| **[mastercoin-org](https://github.com/mastercoin-MSC/mastercoin-org)** | GitHub Pages deployment mirror (auto-synced from `mastercoin-core/web/mastercoin-org`) | [mastercoin.org](https://mastercoin.org/) |
| **[.github](https://github.com/mastercoin-MSC/.github)** | Organisation profile, default community health files, and daily maintenance checks | [Org maintenance](https://github.com/mastercoin-MSC/.github/issues) |

## Contributing

Contributions are welcome — issues, reviews, and pull requests target `main` on [mastercoin-core](https://github.com/mastercoin-MSC/mastercoin-core) (see [CONTRIBUTING.md](https://github.com/mastercoin-MSC/mastercoin-core/blob/main/CONTRIBUTING.md)). Commits require a DCO sign-off (`git commit -s`). Mainnet consensus compatibility is strictly preserved: new L1 consensus features ship on feature branches behind `NEVER_ACTIVATED_BLOCK` gates until verified and explicitly scheduled.

<!-- milestones:start -->
## Milestones

- [Phase 0: First release (24.1 rc)](https://github.com/mastercoin-MSC/mastercoin-core/milestone/1) — 7 open, 2 closed; no due date
- [Phase 3: L1 protocol upgrades](https://github.com/mastercoin-MSC/mastercoin-core/milestone/2) — 3 open, 1 closed; no due date
- [Phase 4: Shielded privacy and audit](https://github.com/mastercoin-MSC/mastercoin-core/milestone/3) — 15 open, 8 closed; no due date
- [Phase 5: Real economy](https://github.com/mastercoin-MSC/mastercoin-core/milestone/4) — 18 open, 5 closed; no due date
<!-- milestones:end -->

<!-- good-first-issues:start -->
## Good first issues

- [Hunt for tests that pass by not running](https://github.com/mastercoin-MSC/mastercoin-core/issues/1174)
- [Verify a public claim against the code (claims-vs-code sweep)](https://github.com/mastercoin-MSC/mastercoin-core/issues/1173)
- [Break it: malformed payloads against the freeze/unfreeze decoder](https://github.com/mastercoin-MSC/mastercoin-core/issues/1172)
- [Break it: shielded pool spent-registry and nullifier paths](https://github.com/mastercoin-MSC/mastercoin-core/issues/1171)
- [Break it: hunt for a gameable leg in the swap stack](https://github.com/mastercoin-MSC/mastercoin-core/issues/1170)
- [Call for adversarial review — audit it, break it](https://github.com/mastercoin-MSC/mastercoin-core/issues/299)
<!-- good-first-issues:end -->

## Community

The official Mastercoin Discord is [discord.gg/MDj3gHpMA9](https://discord.gg/MDj3gHpMA9) — a permanent invite (never expires, unlimited uses) that lands in `#general`:

- **`#announcements`** — releases, live Signet/mainnet milestones, security advisories (read-only)
- **`#general`** — introductions, protocol discussion, community Q&A
- **`#engineering`** — Mastercoin Core, Plonky3 STARK shielded transfers, MCQR post-quantum signatures, trustless swaps, MCP & wallet tooling
- **`#contributors`** — onboarding, `good first issue` help, PR reviews

## Security

Please report vulnerabilities privately — see [SECURITY.md](https://github.com/mastercoin-MSC/mastercoin-core/blob/main/SECURITY.md) or [mastercoin.org/security.html](https://mastercoin.org/security.html), or contact `antonyvo [at] mastercoin.org`. Coordinated disclosure only; do not open public issues for security vulnerabilities.

## Historical repositories

Most other repositories in this organisation date from 2013–2016. They are preserved read-only as the project's historical record and are not maintained. Active development lives in **[mastercoin-core](https://github.com/mastercoin-MSC/mastercoin-core)**, **[records-demo](https://github.com/mastercoin-MSC/records-demo)**, and **[why-mastercoin-matters](https://github.com/mastercoin-MSC/why-mastercoin-matters)**.
