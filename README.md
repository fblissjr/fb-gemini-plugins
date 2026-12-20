# fb-gemini-plugins

<!-- path-privacy: skip-file -->

Native plugins, skills, and hooks for **Google Antigravity** (`agy` CLI v1.4.0+ and Antigravity App v2.24.0+), **Gemini CLI**, and **Gemini Spark** (`Customize > Skills` and Gemini Enterprise).

## Plugin & Skill Catalog

| Plugin | Version | Platforms | Description |
|--------|---------|-----------|-------------|
| **[council-of-rivals](skills/council-of-rivals/)** | `0.1.2` | Antigravity, Gemini Spark | Adversarial multi-persona collision arena & Double-Crux extractor: casts 3–5 conflicting minds with incompatible incentives to cross-examine your idea and isolate the **Crux Map ($\mathcal{C}$)** and 24-hour decisive test. |
| **[epistemic-fork](skills/epistemic-fork/)** | `0.1.0` | Antigravity, Claude Code, Gemini Spark | Specification & Judgment Matrix engine (Herdağdelen, Joren, & Tamkin 2026): separates verifiable procedural hygiene from underdetermined judgment axes across 4 modes (`matrix`, `sweep`, `lock`, `audit`) with a stdlib multiverse CLI (`scripts/spec_matrix.py`). |
| **[heylook-provider](skills/heylook-provider/)** | `0.30.18` | Antigravity, Claude Code, Gemini Spark | Local Apple Silicon multimodal LLM, embedding & audio server ([`heylookitsanllm`](https://github.com/fblissjr/heylookitsanllm)) integration & capability probe (`scripts/probe.py`): covers `/v1/messages` (native pure-MLX `runtime: "mlx"`, `system_media` images, user-turn `video` bursts/clips, Anthropic `tools`/`tool_choice`, `thinking.budget_tokens: 0` uncap sentinel, `thinking.prefix`, `preserve_thinking`, `thinking_loop_guard` incl. Muse channel-hop budgets, `top_n_sigma` + reply-only `SS_XTC`, `layer_contrast` across 4 native MLX families, `loop_contrast` retired/`422`, `cache_prompt: false` bypass, `performance.{cache,speculative,sampling}` telemetry, and `response_format` removed/`422`), shared-prefix `POST /v1/messages/branches` (`2..8` arms, `ForkedPrefixKVCache`, 2-kernel Metal cascade), unload-safe `/v1/models/{id}/image-plan`, server-first composable `/v1/presets/{schema,export,import,sync,resolve}` (with `description` `v9`, structured `help`, and 12-preset `Knobs` catalog), `/v1/cache/warm`, `/v1/embeddings` (MLX, gguf & non-evicting CoreAI ANE), native `/v1/audio/{transcriptions,speech,voices}` (MLX + CoreAI ANE STT, streaming PCM16 TTS with simultaneous cloning, `instruct` & `prosody` steering), per-family model guidance (Gemma 4, Qwen4, Muse-Glimmer 1.5, Mistral 5, Qwen3-TTS), runtime discovery, opt-in `x-api-key`/Bearer access gate & top-level `trusted_proxies` / always-on browser guards, system prompts vs. presets vs. cascade vs. SQLite store, prefix-scoped multimodal caching & `MetalKeepAlive`, and patch-aligned client-side image resize. |
| **[hypothetical-diff](skills/hypothetical-diff/)** | `0.3.0` | Antigravity, Gemini Spark | Generalizes HyDE (Gao et al. 2023) to universal **Before/After diffs ($\hat{\Delta}$)** across any domain, tone, and granularity (`L0` atomic micro-choices to `L4` macro eras, turn-by-turn rallies, multi-horizon timelines, and Monte Carlo envelopes). |
| **[macos-media-capture](skills/macos-media-capture/)** | `0.1.0` | Antigravity, Claude Code, Gemini Spark | Swift 6.4 & macOS 27.2+ ("Golden Gate") media capture architecture: Two-Gear `ScreenCaptureKit` (`SCRecordingOutput` + 15s `SCClipBufferingOutput`), zero-copy `IOSurface` + `CVMetalTextureCache` compositing & runtime `.metal` shaders, SDK 27 `AVAssetWriter`/`AVAssetReader` receivers, zero-driver `CoreAudio` `CATapDescription` process taps with planar/interleaved 48 kHz normalization & Track-0 Master Mix, ANE `SpeechAnalyzer` captions, self-excluded (`sharingType = .none`) Liquid Glass `NSPanel` HUDs, `Carbon.HIToolbox` global hotkeys, and sticky-TCC local codesigning. |
| **[omni-flash-prompting](skills/omni-flash-prompting/)** | `0.1.0` | Antigravity, Claude Code, Gemini Spark | Structured prompting, storyboard choreography, and 12-rule prompt linter/compiler (`scripts/omni_prompt.py`) for **Gemini Omni 1.2 Flash (`gemini-omni-1.2-flash`)** across 3s–15s generation, Minimal Delta + Anchor editing, up to 6 image + 3 video references, extensions, and 720p-to-4K draft-to-upscale loops. |
| **[path-privacy](skills/path-privacy/)** | `0.22.0` | Antigravity, Claude Code | Keeps personal identifiers and external paths out of repo files, commit messages, PR descriptions, and branch names. Auto-rewrites in-repo absolute paths to relative form and blocks external paths and the git `user.name` full name via `PreToolUse` and git hooks. |
| **[sparring-partner](skills/sparring-partner/)** | `0.1.2` | Antigravity, Gemini Spark | Live 1-on-1 in-character roleplay and conversation flight simulator across negotiations, interviews, sales objections, and difficult talks. Locks a **Sealed Envelope** (secret BATNA, triggers, and `Trust`/`Patience` meters) under Fog of War until the debrief. |
| **[swift-lsp](skills/swift-lsp/)** | `0.3.0` | Antigravity, Claude Code, Gemini Spark | SourceKit-LSP (`xcrun sourcekit-lsp`) MCP bridge, macro-capable `swiftc -dump-ast -disable-sandbox` fallback, Xcode **macOS 27.2+ ("Golden Gate") / iOS 27.2+** `.swiftinterface` & C/ObjC `.h` framework header inspector, & bundled Apple Agent Skills search (`scripts/sourcekit_mcp.py`): provides symbol-anchored `hover`, `definition`, `references`, `symbols`, dual-platform (`macos` + `ios` simulator) live diagnostics with per-target `Package.swift` flags, and direct `.swiftinterface` + `.h` (`SwiftUI`, `AppKit`, `CoreAI`, `FoundationModels`, `SwiftData`, `Testing`, `Evaluations`, `ScreenCaptureKit`, `CoreVideo`, `VideoToolbox`, `AVFoundation`, `CoreAudio`) & Apple guide lookup. |
| **[video-understanding](skills/video-understanding/)** | `0.1.0` | Antigravity, Claude Code, Gemini Spark | Video, image, and audio understanding router with a strict Native-First Gate (`$0` local `.1fps` frame-hold companions and crops via `scripts/gemini_media.py` first; Gemini Interactions API escalation for `>100 MB` clips, slicing, agentic video, `box_2d`/masks, and transcription). |

## Installation

### 1. Google Antigravity (`agy` CLI & Antigravity App)

Plugins installed in **Antigravity App** and **Antigravity CLI (`agy`)** share `~/.gemini/config/plugins/` and **automatically synchronize across both surfaces** ([Marketplace docs](https://antigravity.google/docs/marketplace/)). Opening this repository as a workspace also auto-registers all plugins via `.agents/plugins.json`.

#### A. From Your Shell (`agy plugin`)

```bash
# Install a single plugin directly from GitHub (replace <plugin> with any name above)
agy plugin install https://github.com/fblissjr/fb-gemini-plugins/tree/main/skills/<plugin>

# Bulk-install all plugins in this repo from GitHub
agy plugin install https://github.com/fblissjr/fb-gemini-plugins/tree/main/skills

# Install from a local checkout
agy plugin install ./skills/<plugin>

# Install an official Marketplace plugin (@antigravity-plugins-official is the default)
agy plugin install <plugin-name>@antigravity-plugins-official

# List, enable, disable, or uninstall plugins
agy plugin list [--json]
agy plugin enable <plugin>
agy plugin disable <plugin>
agy plugin uninstall <plugin>
```

#### B. Inside the `agy` Interactive CLI (`/plugin` / `/plugins`)

- **Interactive Plugin Manager UI**: Run `/plugin` (or `/plugins`) to open the TUI manager:
  - Press `Tab` to switch between **Installed** and **Discover** tabs, start typing to search/filter, and press `Enter` to expand plugin details.
  - In **Discover**, highlight **`+ Install from local directory...`** and press `Enter` to enter `./skills/<plugin>` (or press `Ctrl+S` on a Marketplace entry to install/uninstall).
  - In **Installed**, press `Space` to toggle enable/disable (prompts for required MCP credentials if needed) or `Ctrl+S` to uninstall.
- **Inline `/plugin` slash commands**:
  ```text
  /plugin install ./skills/<plugin>
  /plugin install <plugin-name>@antigravity-plugins-official
  /plugin list
  /plugin enable <plugin>
  /plugin disable <plugin>
  /plugin uninstall <plugin>
  ```

#### C. In the Antigravity App (`Customizations > Marketplace` & `Installed`)

1. In the left sidebar, click **Customizations** (below *Automations*).
2. **Marketplace tab**: Browse or search curated Marketplace plugins; click any card to inspect its details and click **Add** (or click **`+`** in the list) to install.
3. **Installed tab**: Plugins installed via `agy plugin install` or `/plugin` appear here automatically. Click the **`⋮`** menu beside any plugin (or open its detail card) to **enable/disable**, configure API keys/OAuth, launch **suggested starter prompt chips**, or **Uninstall**.

### 2. Gemini CLI

```bash
gemini skills install https://github.com/fblissjr/fb-gemini-plugins.git --path skills/<plugin>/skills/<plugin>
```

### 3. Gemini Spark (`Customize > Skills`)

- **Single-file upload**: Upload `skills/<plugin>/skills/<plugin>/SKILL.md` under **Customize $\rightarrow$ Skills**.
- **Full bundle ZIP (with `references/` and `scripts/`)**:
  ```bash
  (cd skills/<plugin>/skills/<plugin> && zip -r ../../../../<plugin>-skill.zip SKILL.md references/ scripts/)
  ```

### 4. Per-Repository Git Hooks (`path-privacy`)

To enforce `path-privacy` on terminal/GUI commits made outside the agent harness:

```bash
bash ~/.gemini/config/plugins/path-privacy/skills/path-privacy/scripts/install-git-hooks.sh -C <repo-path>
bash ~/.gemini/config/plugins/path-privacy/skills/path-privacy/scripts/install-git-hooks.sh --doctor
```

## Development & Validation

```bash
# Validate all plugin manifests, skills, and hooks
for p in skills/*; do agy plugin validate "$p" --strict; done

# Check git hook installation health & scan working tree for path/name leaks
bash skills/path-privacy/skills/path-privacy/scripts/install-git-hooks.sh --doctor
bash skills/path-privacy/skills/path-privacy/scripts/find-external-paths.sh -d .
```

## License

[MIT](LICENSE)
