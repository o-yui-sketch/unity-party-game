# Copilot Agent instructions

This repository is for a small Godot online party game, “Hen-Teko Delivery Center.” Treat the project as being in the prototype stage until implementation and playtests demonstrate otherwise. Photon is the selected online service. The Japanese companion instructions are in `.github/copilot-instructions.ja.md`; keep both files aligned.

## Project rules

- Preserve confirmed goals: Godot, Photon, Steam-first PC evaluation, 2–4 intended players, a 10–15 minute target session, a 2D presentation without 3D models, and one small initial game mode.
- The confirmed core rules are: each player has an individual sorting condition; ship a parcel only if it satisfies every player's condition; sort eight parcels; three mistakes end in failure, including parcels that pass the conveyor's right edge. Keep the condition content, communication method, and other undecided details visibly undecided.
- The local prototype uses a top-down 2D worker who moves with WASD/arrow keys, picks up nearby parcels with Space/Enter, and carries them to shipping or hold zones. X is a hold action only near the hold zone; do not add a separate discard rule.
- The local prototype targets Godot 4.6. Revalidate compatibility before choosing a Photon product/SDK/plan/networking model; Photon Fusion's Godot SDK is only a candidate, and its current terms, limits, and cost must be checked before selection. Do not assume Steamworks features, hosting, or persistence.
- Use Photon for online functionality. Treat Photon client communication as untrusted input; do not assume a client or room participant is a trusted authoritative server. Validate important state transitions for the chosen networking architecture and document its limitations.
- Validate a Windows PC build and a minimal Photon connection early. Steam distribution does not by itself require adding achievements, invitations, leaderboards, or other Steamworks features.
- Prefer Godot and GDScript patterns already present in the project. Preserve project files, scenes, scripts, assets, and required import metadata. Use a Godot-appropriate `.gitignore` for generated cache, local settings, and build output.
- Keep the initial scope small. Do not add accounts, rankings, chat, voice, extra modes, persistence, backends, or packages without a confirmed need.
- Never commit credentials, private keys, or privileged service secrets. Treat identifiers included in a client build as public.
- Use original or appropriately licensed assets. Record asset sources and license terms, and do not add assets with unclear usage rights.
- Godot Engine is MIT-licensed. Include the required notice when distributing and check the licenses of every added addon and asset.
- Make connection, waiting, input, and game states visible to players. Surface recoverable failures and provide a clear retry or exit path where appropriate.
- Consider keyboard and controller operation, readable text, visible focus, and reduced motion where relevant to the selected platform.
- Keep the README and related project documentation aligned with decisions actually made. Distinguish requirements, proposals, and open questions.

## Working approach

- Inspect relevant scenes, scripts, assets, addons, and project settings before editing. Make the smallest complete change and leave unrelated files untouched.
- Ask before making significant game-rule, privacy, platform, paid-service, or data-retention decisions not determined by the project documents.
- Keep a continuous implementation with one primary agent. Delegate only clearly independent, substantial work when requested or necessary; the primary agent owns integration and verification.
- Reuse existing project patterns and helpers. Avoid unnecessary abstractions, dependencies, generated files, or build tooling.
- Validate code changes with the narrowest applicable checks. Run the selected Godot version in headless mode for import and script checks; open the project and build for Windows when the change affects runtime behavior.
- For online changes, test with separate clients. Verify joining, shared state, player-count behavior, phase restrictions, disconnect handling, and visible error states as applicable.
- Do not claim Steam, multiplayer, or build verification unless it was actually performed. State unverified platform limitations clearly.
- Before finishing, review the diff for accidental changes to generated output, credentials, asset licenses, and project documentation.
