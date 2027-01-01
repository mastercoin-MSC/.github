<h1 align="center">
  <img src="./mastercoin-logo.svg" alt="Mastercoin" width="136" height="136" /><br />
  Mastercoin
</h1>

Mastercoin is the original token layer on Bitcoin — the protocol that began with the August 2013 Exodus crowdsale and became the Omni Layer. This organisation is its historic home, and as of December 2026 it is active again.

<!-- latest-update:start -->
**Latest update:** [Mastercoin enters 2027](https://mastercoin.org/updates/001-entering-2027.html)
<!-- latest-update:end -->

**Recorded awards:** see [the awards on the Hall of Contributors](https://mastercoin.org/contributors.html#recorded-awards), starting with Alexis (hypothesis-next)

> "The original vision was to take Bitcoin and build on top of it. People who I know who do computer science would recognize the analogy of building protocols on top of each other. For instance, we have ethernet, which is a pretty low-level communication protocol and on top of that we run TCP/IP and on top of that, we run HTTP."
> — J.R. Willett, inventor of Mastercoin

That was the HTTP era — everything in the clear. And now, the natural progression is HTTPS: the same layer, the same assets, the same chain underneath — private by default.

## The revival

**[mastercoin-core](https://github.com/mastercoin-MSC/mastercoin-core)** is the maintained forward implementation of Omni Core, stewarded here under the original Mastercoin name (`mastercoin-qt`, `mastercoind`, `mastercoin-cli` alongside backward-compatible `omnicore*` aliases). Mainnet L1 stays 100% consensus-compatible with Omni Core `v0.12.0.1` — same Bitcoin chain, same property IDs, same rules — while active development builds out the full stack:

- **Why Mastercoin Matters:** [why-mastercoin-matters](https://github.com/mastercoin-MSC/why-mastercoin-matters) — the public research and briefing record: why this protocol matters to the world, the evidence behind each claim, and an open research programme for humans and AI agents.
- **Canonical v2 Specification & Documentation Index:** [MASTERCOIN-SPEC.md](https://github.com/mastercoin-MSC/mastercoin-core/blob/main/doc/mastercoin/MASTERCOIN-SPEC.md) and [doc/mastercoin/README.md](https://github.com/mastercoin-MSC/mastercoin-core/blob/main/doc/mastercoin/README.md).
- **Sequenced Execution Plan:** [REVIVAL-ROADMAP.md](https://github.com/mastercoin-MSC/mastercoin-core/blob/main/doc/mastercoin/REVIVAL-ROADMAP.md) — Stage 0 mainnet replay verification against `v0.12.0.1`, Guix reproducible builds, Bitcoin Core 32.1 port (`port/core-v32.1`), and a standalone `std`-only Rust L1 indexer (`mastercoin-indexer`) to retire the C++ Bitcoin Core fork tax.
- **The 2013 Whitepaper, 10/10 Accounted For:** Every capability audited in [WHITEPAPER-AUDIT.md](https://github.com/mastercoin-MSC/mastercoin-core/blob/main/doc/mastercoin/WHITEPAPER-AUDIT.md) is now live on mainnet, built in `rust/`, or specified to wire-format precision across L1 and L2 (issuance, crowdsales, MetaDEx/DEx, non-custodial 2-of-3 e-commerce escrow & Private Web-of-Trust, bonded pegged currencies, guardian-reversible savings, rate-limited addresses, L2 adaptor-signature DLC conditional contracts, oracle quorums, and DAC shareholder voting).
- **Beyond the Whitepaper — Post-Quantum, Private & Cross-Chain:**
  - **Hybrid Post-Quantum Shielded Layer (`mastercoin-shielded`):** `ML-KEM-768 + X25519` envelopes, 64-bit Bulletproofs, Triptych sender rings, `msc1...` PQ subaddresses, and programmable time-boxed compliance disclosure.
  - **Quantum-Safe Bitcoin (`QSB`):** Hash-based bare-script post-quantum L1 spend authorization (`qs1`/`qsb1`) and public-only multi-GPU fleet grinding, gated at `NEVER_ACTIVATED_BLOCK` on mainnet.
  - **Pair-Agnostic Cross-Chain Atomic Swaps (`mastercoin-swap`):** Trustless `SwapLeg` atomic swaps targeting `BTC/MSC ↔ XMR` first via `secp256k1 ↔ ed25519` cross-curve DLEQ adaptor signatures and extensible across Bitcoin/UTXO, EVM, and Ed25519 chains with zero custodial bridges.
  - **Zero-Friction Desktop & Commerce (`rust/`):** 0-Download Light Mode (`Mastercoin-Qt -light` & `mastercoin-desktop`), hardened RPC firewall (`mastercoin-proxy`), gasless PSBT fee sponsorship (`mastercoin-sponsor`), and a 22-crate Rust workspace (17 pure-`std` crates with zero external `crates.io` dependencies + 5 isolated Plonky3 STARK boundary crates).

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

Please report vulnerabilities privately — see [SECURITY.md](https://github.com/mastercoin-MSC/mastercoin-core/blob/main/SECURITY.md) in `mastercoin-core`, or contact `antonyvo [at] mastercoin.org`. Coordinated disclosure only; do not open public issues for security vulnerabilities.

## Historical repositories

Most other repositories in this organisation date from 2013–2016. They are preserved read-only as the project's historical record and are not maintained. All active development work lives in **[mastercoin-core](https://github.com/mastercoin-MSC/mastercoin-core)**; the briefing and research record lives in **[why-mastercoin-matters](https://github.com/mastercoin-MSC/why-mastercoin-matters)**.
