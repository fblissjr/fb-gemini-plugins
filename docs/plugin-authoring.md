# Antigravity Plugin Authoring Reference

<!-- path-privacy: skip-file -->

On-demand specification for authoring and maintaining plugins under `skills/<plugin-name>/` in `fb-gemini-plugins` (Antigravity CLI v1.4.0+ / App v2.24.0+ / Gemini Spark).

## Plugin Layout

```text
<plugin-root>/
├── plugin.json                       # Required: Plugin manifest
├── README.md                         # Human-facing plugin documentation
├── assets/
│   └── logo.svg                      # Optional: Square >=128x128 icon (~10% margin)
├── mcp_config.json                   # Optional: MCP servers & connectors (never mcp.json)
├── hooks.json                        # Optional: Lifecycle hooks (MUST be at plugin root)
├── skills/
│   └── <skill-name>/
│       ├── SKILL.md                  # Required (YAML frontmatter starting on line 1)
│       ├── references/               # Optional progressive-disclosure docs
│       ├── scripts/                  # Optional executable helpers
│       └── resources/                # Optional schemas/templates
├── agents/
│   └── <agent-name>.md               # Optional custom subagents (YAML frontmatter + prompt)
├── rules/
│   ├── AGENTS.md                     # Optional always-on plugin rule (no frontmatter)
│   └── <rule-name>.md                # Optional scoped rule (YAML frontmatter required)
└── sidecars/
    └── <sidecar-name>/
        └── sidecar.json              # Optional managed background process / schedule
```

## 1. Plugin Manifest (`plugin.json`) & Workspace Registration

- Schema: `"$schema": "https://antigravity.google/schemas/v1/plugin.json"`.
- Supported runtime & Marketplace fields:
  - `name` (required, lowercase kebab-case `^[a-zA-Z0-9-_]+$`; globally unique)
  - `displayName`, `version` (semver), `description` (required, 1–2 sentences)
  - `logo` (relative path e.g. `"assets/logo.svg"`, square >= 128x128 with ~10% margin)
  - `suggestedPrompts` (up to 3 starter prompts; extras ignored), `disabled` (optional bool)
  - Optional catalog metadata: `author`, `repository`, `homepage`, `license`, `keywords`.
- **Workspace discovery:** `.agents/plugins.json` (`{"entries": [{"path": "skills"}]}`) registers all plugins in this repo. Do NOT symlink plugin skills into `.agents/skills/` (Antigravity does not deduplicate across both).
- **Install directories & sync:** Global plugins live in `<HOME>/.gemini/config/plugins/<dir>/` (or `<HOME>/.gemini/antigravity-cli/plugins/<dir>/`) and sync automatically between Antigravity App and `agy` CLI. Marketplace installs use a 64-bit hash directory name.
- **CLI commands:** `agy plugin install <github-url|local-path|name[@antigravity-plugins-official]>`, `agy plugin list [--json]`, `agy plugin enable|disable|uninstall <name>`, `agy plugin validate [path] [--strict] [--json]`.

## 2. Hooks Configuration (`hooks.json`)

- **Location:** MUST be at `<plugin-root>/hooks.json` (not `hooks/hooks.json`).
- **Execution cwd:** Directory containing `hooks.json` (`skills/<name>/`). Invoke scripts as `bash ./hooks/<script>.sh`.
- **Lifecycle events:** `SessionStart`, `PreInvocation`, `PostInvocation`, `Stop` (flat handler arrays); `PreToolUse`, `PostToolUse` (grouped with `matcher` regex + `hooks` array).
- **stdin JSON (camelCase):** `workspacePaths`, `conversationId`, `transcriptPath`, `artifactDirectoryPath`, `modelName`; `PreToolUse` adds `toolCall.name`, `toolCall.args`, `stepIdx`.
- **`SessionStart` stdout:** `{}` or `{"injectSteps": [{"systemMessage": {"systemMessage": "[plugin:<name>]\n..."}}]}`.
- **`PreToolUse` matchers & stdout:**
  - Tool names: `write_to_file`, `replace_file_content`, `multi_replace_file_content`, `run_command`.
  - Allow: `{"decision": "allow"}`
  - Rewrite (shallow top-level merge into `toolCall.args`): `{"decision": "allow", "reason": "...", "overwrite": {"CodeContent": "..."}}`
  - Block: `{"decision": "deny", "reason": "..."}`
  - Never return `"decision": "auto_approve"` unless explicitly intended to bypass user prompts.

## 3. Skill Definition (`skills/<skill-name>/SKILL.md`)

- YAML frontmatter starts on **line 1** with `---`, containing `name` (lowercase hyphenated) and `description` (third-person with explicit trigger phrases).
- Keep `SKILL.md` concise and self-contained for standalone use in Gemini Spark (`Customize > Skills`) as well as Antigravity (auto-registered as `/<skill-name>`). Put extended playbooks in `references/` and helpers in `scripts/`.
- Invoke helper shell scripts via `bash <script>` or check `[ -r "$SCRIPT" ]` in case executable bits are stripped on checkout.

## 4. MCP Servers (`mcp_config.json`)

- Location: `<plugin-root>/mcp_config.json` (never `mcp.json`). Prefix server keys with `<plugin>-` because MCP server names are global.
- Local `stdio`: `command` (optional `args`, `env`, `cwd`).
- Remote Streamable HTTP / SSE: **`serverUrl`** (`url`/`httpUrl` unsupported in `agy` CLI), optional `headers`, `tools.<name>.eager`, `authProviderType: "google_credentials"`, DCR OAuth or `oauth: {clientId, clientSecret}` (redirect `https://antigravity.google/oauth-callback`), `disabled`, `disabledTools`.

## 5. Plugin Rules (`rules/`)

- `rules/AGENTS.md` or `rules/GEMINI.md`: plain Markdown, **no frontmatter**, always active while plugin is enabled.
- `rules/<name>.md`: **must** start with YAML frontmatter declaring snake_case `trigger` (`always_on`, `model_decision`, `glob`, or `manual`), plus `description` (for `model_decision`) or `globs` (for `glob`). Files missing valid frontmatter are silently discarded.
- Supports `@[label](relative/path.md)` and `@path/to/file`. Enforces a 24 KB (`24,000` bytes) per-file cap and 20,000-token aggregate rules budget.

## 6. Custom Subagents (`agents/<name>.md`)

- Location: `<plugin-root>/agents/<name>.md` (or `agents/<name>/agent.md`) with YAML frontmatter (`name`, `description`, `tools`, `subagent`, `mainAgent`, `model`, `commandExecutionPolicy`, `skills`) + Markdown prompt.
- Valid Antigravity tool names: `view_file`, `write_to_file`, `replace_file_content`, `multi_replace_file_content`, `list_dir`, `find_by_name`, `grep_search`, `search_web`, `read_url_content`, `run_command`, `manage_task`, `schedule`, `invoke_subagent`, `define_subagent`, `send_message`, `manage_subagents`, `ask_question`, `generate_image`.

## 7. Sidecars (`sidecars/<name>/sidecar.json`)

- Location: `<plugin-root>/sidecars/<name>/sidecar.json` (never `sidecars.json` at plugin root). Sidecar ID is `<pluginName>/<sidecarName>`; `cwd` is the sidecar directory.
- Schema: `{"command": "python3", "args": ["worker.py"], "restart_policy": "on-failure"}` (`command` mutually exclusive with `"builtin": "schedule"`; `restart_policy`: `"always"` [default], `"on-failure"`, or `"never"`).

## 8. Version Cascade & `path-privacy` Peer Sync

When bumping a plugin version, update in sync:
1. `skills/<name>/plugin.json` (`version`), `skills/<name>/.claude-plugin/plugin.json` (when present), and `skills/<name>/README.md` (if versioned)
2. `README.md` (catalog table)
3. `CHANGELOG.md`
4. For `path-privacy`: if `install-git-hooks.sh` changes its generated `.git/hooks/` wrapper template, bump `WRAPPER_TEMPLATE_VERSION` in `skills/path-privacy/skills/path-privacy/scripts/install-git-hooks.sh`. When `skills/path-privacy/` changes, run `bash skills/path-privacy/skills/path-privacy/scripts/sync-peer.sh --install --peer <peer-plugin-dir>` and update the peer repo's `.claude-plugin/marketplace.json` + `CHANGELOG.md`.
