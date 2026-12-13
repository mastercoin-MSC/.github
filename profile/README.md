# Mastercoin

Mastercoin is the original token layer on Bitcoin — the protocol that began with the August 2013 Exodus crowdsale and became the Omni Layer. This organisation is its historic home, and as of December 2026 it is active again.

In J.R. Willett's own words: "The original vision was to take Bitcoin and build on top of it. People who I know who do computer science would recognize the analogy of building protocols on top of each other. For instance, we have ethernet, which is a pretty low-level communication protocol and on top of that we run TCP/IP and on top of that, we run HTTP." That was the HTTP era — everything in the clear. And now, the natural progression is HTTPS: the same layer, the same assets, the same chain underneath — private by default.

## The revival

**[mastercoin-core](https://github.com/mastercoin-MSC/mastercoin-core)** is a maintained fork of Omni Core, stewarded here under the original Mastercoin name. It is consensus-compatible with Omni Core v0.12.0.1 today — same chain, same rules — and it is where the active work happens:

- the maintenance upstream is no longer doing, including a port to Bitcoin Core 32.1
- a full mainnet replay (Stage 0) to verify consensus compatibility against Omni Core
- the unbuilt half of the original whitepaper — see the [whitepaper audit](https://github.com/mastercoin-MSC/mastercoin-core/blob/maintained/doc/mastercoin/WHITEPAPER-AUDIT.md)
- a privacy foundation and live BTC ↔ XMR atomic swaps
- the [revival roadmap](https://github.com/mastercoin-MSC/mastercoin-core/blob/maintained/doc/mastercoin/REVIVAL-ROADMAP.md), including the Rust-first architecture policy for all new layers

## Contributing

Contributions are welcome — issues, reviews, and pull requests on mastercoin-core. Commits require a DCO sign-off (`git commit -s`). New feature activations are gated on a re-issued activation authority; consensus-touching work happens only on feature branches.

## Security

Please report vulnerabilities privately — see [SECURITY.md](https://github.com/mastercoin-MSC/mastercoin-core/blob/maintained/SECURITY.md) in mastercoin-core, or contact antonyvo [at] mastercoin.org. Coordinated disclosure only; nothing is published outside that process.

## The other repositories

Most other repositories here date from 2013–2016. They are the project's historical record and are being archived as such — read-only, preserved, and not maintained. The living project is mastercoin-core.
