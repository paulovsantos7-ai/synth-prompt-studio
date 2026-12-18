# SYNTH Persona Plugin Specification 1.0 (experimental)

Decision: a persona is a declarative semantic instrument hosted by SYNTH, analogous to a DAW plugin, not an executable VST3 or an autonomous agent. Intent is host-owned. No native binary, Python, Lua, SVG, external URL or script is accepted in the new package. Existing legacy mechanisms are not changed by this revision.

## Container
A `.persona` is a ZIP with exactly `manifest.json`, `genome.json`, and optionally `assets/portrait.png`. Manifest schema `synth.persona/1`, `host_api: 1`, `kind: declarative`, stable `id`, semantic version `X.Y.Z`, SHA-256 of every payload file. Genome contains the TaxonSpec fields except source_zip, including all eight integer 0–100 knobs, declared tabs and host tool identifiers. These are factory defaults, not the current session's knobs or Intent. PNG up to 2048×2048 / 8 MiB; JSON up to 256 KiB per entry; package up to 9 MiB. The host validates paths, duplicates, sizes, schema, and hashes, never extracts arbitrary paths. SHA-256 detects corruption, not publisher identity; install only trusted directives.

## Lifecycle
Install stores original validated packages at `$XDG_DATA_HOME/synth-prompt/persona-plugins/v1/installed` (default `~/.local/share`). ID collisions are rejected, including against native/custom/legacy personas. Export writes a package without overwriting an existing file. Archive is a local preference, not deletion or bypass: hides a persona from inventory and tree; registry retains it so existing projects can resolve IDs. Restore reverses it. Current open project is not reset by archiving. At least one persona must remain visible. Existing native/custom catalogs remain intact. The manager is under Persona → Gerenciar plugins….

## Next revisions
Custom visual surface declarations, user preset files, exact version pinning in projects, upgrades/rollback, uninstall with dependency check, signature verification, plugin chain and bypass are explicitly NOT implemented in v1. The existing compiler remains the only semantic execution path; no new runtime or arbitrary code execution is introduced.
