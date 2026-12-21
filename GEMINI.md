# GEMINI.md

<!-- path-privacy: skip-file -->

Monorepo of standalone plugins, skills, hooks, and MCP bridges for **Google Antigravity** (`agy` CLI / App) and **Gemini Spark** under `skills/<plugin-name>/`. (`AGENTS.md` is a symlink to `GEMINI.md`.)

## Routing (read only what you touch)

- **Context:** [README](README.md) (plugin catalog, versions, install) · [CHANGELOG](CHANGELOG.md) · [plugin-authoring](docs/plugin-authoring.md) (plugin/hook/MCP/rules/subagent/sidecar specs & version cascade)
- **Gitignored:** `internal/`, `coderef/`, `.agents/`, `.gemini/`, `/.claude-plugin/`, `.path-privacy.local.json`.

| Area | Paths | Reference |
|---|---|---|
| Plugin manifest, hooks, MCP, rules, subagents, sidecars | `skills/<name>/{plugin.json,hooks.json,mcp_config.json}` | [plugin-authoring](docs/plugin-authoring.md) |
| Individual plugins & skills | `skills/<name>/{README.md,skills/<name>/SKILL.md}` | [README](README.md) |
| `heylook-provider` probe & recipes | `skills/heylook-provider/tests/` | [heylook-provider](skills/heylook-provider/README.md) |
| `swift-lsp` SourceKit-LSP MCP bridge | `skills/swift-lsp/tests/` | [swift-lsp](skills/swift-lsp/README.md) |
| `path-privacy` hooks, scanner & peer sync | `skills/path-privacy/{hooks,skills/path-privacy/scripts}/` | [path-privacy](skills/path-privacy/README.md) |

## Commands

- Validate all plugins: `for d in skills/*; do agy plugin validate "$d" --strict --json; done`
- Path-privacy scan & hooks check: `bash skills/path-privacy/skills/path-privacy/scripts/find-external-paths.sh -d .` · `bash skills/path-privacy/skills/path-privacy/scripts/install-git-hooks.sh --doctor` · `bash skills/path-privacy/skills/path-privacy/scripts/sync-peer.sh --check`
- Plugin tests: `uv run --with pytest --with pillow --with httpx pytest skills/heylook-provider/tests skills/swift-lsp/tests`

## Core rules

- **Skill independence (CRITICAL).** Every plugin in `skills/<name>/` must stand alone: never reference, link to, or depend on sibling plugins in `SKILL.md`, `references/`, `plugin.json`, or plugin `README.md` unless explicitly asked.
- **Path & author privacy (CRITICAL).** Repo-relative paths only (never `/Users/<user>/...`, `/home/<user>/...`, `~/...`, `$HOME/...`, or sibling repo paths; docs illustrating external paths must use angle-bracket placeholders like `<HOME>/...`). Never write the git author's full name (`git config user.name`) — use `fblissjr` or `<author>`. Never copy artifact directory paths into committed files.
- **Workspace discovery.** `.agents/plugins.json` registers `skills/`; never duplicate plugin skills into `.agents/skills/` (Antigravity does not deduplicate across both).
- **Version bumps.** Keep `skills/<name>/plugin.json`, `.claude-plugin/plugin.json` (if present), `README.md`, and `CHANGELOG.md` in sync (see [plugin-authoring](docs/plugin-authoring.md) for `path-privacy` peer sync). Never hardcode plugin versions in `GEMINI.md`.
- **Git.** Stage files by name (`git add <file>`), never `git add -A` or `git add .`; never push unless asked.
