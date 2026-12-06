# Copilot Agent instructions

This repository is for a small Unity online party game. Treat the project as being in the planning stage until implementation and playtests demonstrate otherwise. Photon is the selected online service. The Japanese companion instructions are in `.github/copilot-instructions.ja.md`; keep both files aligned.

## Project rules

- Preserve confirmed goals: Unity, Photon, 2–4 intended players, a 10–15 minute target session, browser-first platform evaluation, and a small first release.
- Keep undecided details visibly undecided. Do not invent game rules, a Photon product or SDK, a Unity version, a hosting plan, or a persistence requirement.
- Use Photon for online functionality. Select the suitable Photon product, SDK, plan, and networking model only after checking the game rules, supported platforms, expected player count, current terms, limits, and cost. Do not replace Photon with another provider without explicit approval.
- Validate the intended platform and a minimal Photon connection early. In particular, verify browser-build compatibility with the selected Unity and Photon versions rather than assuming it.
- Prefer Unity and C# conventions already present in the project. Preserve Unity `.meta` files and commit the project files needed to open the project from a clean checkout. Use a Unity-appropriate `.gitignore` for generated files and local settings.
- Keep the initial game scope small. Do not add accounts, rankings, chat, voice, extra modes, persistence, backends, or packages without a confirmed need.
- Treat Photon client communication as untrusted input. Do not assume a client or a Photon room participant is a trusted authoritative server. Validate important state transitions according to the chosen Photon architecture and document limitations.
- Never commit credentials, private keys, or privileged service secrets. Treat identifiers included in a client build as public; keep privileged secrets on a trusted service if one is later required.
- Use original or appropriately licensed assets. Record asset sources and license terms, and do not add assets with unclear usage rights.
- Make connection, waiting, input, and game states visible to players. Surface recoverable failures and provide a clear retry or exit path where appropriate.
- Consider keyboard and controller operation, readable text, visible focus, and reduced motion where relevant to the selected platform.
- Keep this README and related project documentation aligned with decisions actually made. Distinguish requirements, proposals, and open questions.

## Working approach

- Inspect the relevant scenes, scripts, assets, packages, and project settings before editing. Make the smallest complete change and leave unrelated files untouched.
- Ask before making significant game-rule, privacy, platform, paid-service, or data-retention decisions not determined by the project documents.
- Keep a continuous implementation with one primary agent. Delegate only clearly independent, substantial work when requested or necessary; the primary agent owns integration and verification.
- Reuse existing project patterns and helpers. Avoid unnecessary abstractions, dependencies, generated files, or build tooling.
- Validate code changes with the narrowest applicable checks. Open the project in the selected Unity Editor and build for the target platform when the change affects Unity compilation or runtime behavior.
- For online changes, test with separate clients. Verify joining, shared state, player-count behavior, turn or phase restrictions, disconnect handling, and visible error states as applicable.
- Do not claim browser or multiplayer verification unless it was actually performed. State unverified platform limitations clearly.
- Before finishing, review the diff for accidental changes to Unity metadata, generated output, credentials, asset licenses, and project documentation.
