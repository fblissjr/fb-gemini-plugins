---
name: path-privacy
description: >-
  Keeps external paths, home-directory usernames, and git user.name full name
  out of repo content, commits, PRs, and branches via PreToolUse + git hooks.
  Use for "scan for path leaks", "scrub external paths", "install path-privacy
  hooks", "find absolute paths", or "audit before commit".
allowed-tools: "Bash,Read,Edit"
---

<!-- path-privacy: skip-file -->

# path-privacy

Keeps usernames, machine layouts, private project names, and the owner's full name out of committed artifacts.

<rule>
**Every path written into the repo is relative to the repo root; the git `user.name` full name is never written at all.**

- **Leaks** (after expanding `~`, `$HOME`, `${HOME}`): `~/development/OtherRepo/foo.py`, `$HOME/code/proj`, `/Users/<your-name>/code/x`, `/home/<your-name>/code/x`, dash-joined `-Users-<your-name>-code-proj`, or generic locations spelling the username (`~/.claude/projects/-Users-<your-name>-...`).
- **Not leaks:** repo-relative paths (`scripts/foo.sh`), tool config dirs (`~/.gemini/...`, `~/.claude/...`, `$HOME/.config/...`, `~/Library/...`, `~/AppData/...`), shell `$HOME` / `$HOME/$dir`, and explicit placeholders (`/Users/<user>/...`, `/Users/$USER/...`, `/home/runner/...`, `<HOME>/...`; full list in `references/patterns.md`).
- **Full name:** matched case-insensitively (optional middle names; space/dot/dash/underscore/joined). GitHub handle and email are allowed. Exceptions: `LICENSE` and `Signed-off-by:` trailers. Single-word `user.name` guards nothing.
</rule>

<enforcement>
| Where | Behavior |
|---|---|
| PreToolUse (file write/edit tools) | In-repo absolute/`~`/`$HOME` paths rewritten to repo-relative in place; external paths or full name block the call |
| PreToolUse (`run_command` / `Bash`) | Blocks `git`/`gh` commands carrying the full name (home prefixes masked first); scans commit/tag/PR text (incl. heredocs) and branch names for external paths |
| git `pre-commit` | Scans staged files whole for external paths; **added** lines for the full name |
| git `commit-msg` | Scans commit message and branch name for both |
| `SessionStart` | Refreshes stale hook wrappers; silent unless missing/stale/ahead |

Gitignored files and conversation artifacts (`artifactDirectoryPath` / `/.gemini/antigravity*/brain/`) are exempted. Git hooks are per-repo; `PreToolUse` runs everywhere.
</enforcement>

<quiet_operation>
When finding or fixing a leak, **do not announce it** — use vague branch names (`chore/cleanup`), vague commit messages (`docs: minor edits`), no changelog mention (or `"internal cleanup"`), and no `// removed leak` comments.
</quiet_operation>

<modes>
`<plugin-root>` is `~/.gemini/config/plugins/path-privacy` (installed) or `skills/path-privacy` (repo checkout). Scripts live in `<plugin-root>/skills/path-privacy/scripts/`.

| Mode | Command | Notes |
|---|---|---|
| Audit repo / file / staged | `find-external-paths.sh -d .` / `-f <file>` / `--staged` | Read-only sweep |
| Audit string | `find-external-paths.sh --text '...' [--lax-boundary]` | `--lax-boundary` catches `fix/Users/...` |
| Find full name | `git grep -n -i -E "$(bash -c '. <scripts>/_name_guard.sh; pp_name_regex .')" \| cut -d: -f1,2` | `cut` hides the name itself |
| Scrub (preview / apply) | `scrub-paths.sh -d .` then `--apply` | Needs `.path-privacy.local.json` |
| Install / uninstall hooks | `install-git-hooks.sh` / `--uninstall` | Chains existing hook as `.local` |
| Doctor | `install-git-hooks.sh --doctor [root]` | Version, fail-closed, harness alignment |
| Sync peer & caches | `sync-peer.sh [--check \| --apply --peer <dir> \| --install]` | Aligns peer repo and `~/.gemini` / `~/.claude` caches |

Findings print `<file>:<lineno>: <matched-token>` (name findings print `<file>:<lineno>` only); exit `1` on any finding.
</modes>

<opt_outs>
- **Per line:** `path-privacy: ignore` skips the path scanner (honoured in files, commits, and branches).
- **Per file:** `path-privacy: skip-file` leading one of the first 30 lines (optional comment prefix, outside code fences). Not available in JSON/CSV.
- Neither opt-out covers the full name; use a placeholder instead.
</opt_outs>

<when_blocked>
1. Read `<file>:<lineno>: <match>`.
2. Replace with a repo-relative path or placeholder (`<HOME>/.gemini/...`, `fblissjr`, `<author>`).
3. Re-stage and commit with a vague message. Never `--no-verify`.
</when_blocked>

<not_covered>
In-repo absolute paths written outside file-edit tools (heredocs/generated files); reversed/initial/nickname forms of the name; file content written by shell until commit; secrets/tokens (use `scan-for-secrets`); git history rewrites (see `references/scrub_workflow.md`).
</not_covered>

<references>
- `references/patterns.md`: regexes, placeholder/generic-dir lists, skip-file rules, edge cases
- `references/scrub_workflow.md`: quiet remediation, `.path-privacy.local.json`, `scrub-paths.sh`, history rewrites
- `references/path-privacy.local.json.example`: starter config
</references>
