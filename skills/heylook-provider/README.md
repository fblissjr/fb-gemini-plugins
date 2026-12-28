# heylook-provider

*Last updated: 2026-12-28*

Integration knowledge and runtime capability discovery for [heylook](https://github.com/fblissjr/heylookitsanllm) (`heylookitsanllm`), a local multimodal LLM, embedding, and audio server on Apple Silicon serving MLX, gguf, and Apple Neural Engine (`coreai-ane`) models. Built for **Google Antigravity** (`agy` CLI v1.4.0+ and Antigravity App v2.24.0+), **Gemini CLI**, **Gemini Spark** (`Customize > Skills`), and **Claude Code** when applications add `heylook` as an inference provider — not for working inside the server codebase.

## Installation

### 1. Google Antigravity (`agy` CLI & Antigravity App)

Plugins installed in **Antigravity CLI (`agy`)** and **Antigravity App** share `~/.gemini/config/plugins/` and synchronize automatically across both surfaces ([Marketplace docs](https://antigravity.google/docs/marketplace/)).

- **From your shell (`agy plugin`)**:
  ```bash
  # Install directly from GitHub
  agy plugin install https://github.com/fblissjr/fb-gemini-plugins/tree/main/skills/heylook-provider

  # Or install from a local checkout of fb-gemini-plugins
  agy plugin install ./skills/heylook-provider

  # List, toggle, uninstall, or validate
  agy plugin list
  agy plugin enable heylook-provider
  agy plugin disable heylook-provider
  agy plugin validate ./skills/heylook-provider --strict
  ```
- **Inside the `agy` interactive CLI (`/plugin` / `/plugins`)**:
  - Run `/plugin install ./skills/heylook-provider` inline, or run `/plugin` (alias `/plugins`), press `Tab` to switch to **Discover**, and select **`+ Install from local directory...`** (`Space` toggles enable/disable in **Installed**; `Ctrl+S` installs/uninstalls).
- **In the Antigravity App**:
  - Open **Customizations** in the left sidebar $\rightarrow$ **Marketplace** (to browse and click **Add** / **`+`**) or **Installed** (where plugins installed via `agy` appear automatically; use the **`⋮`** menu or detail card to enable/disable, run suggested starter prompt chips, or uninstall).

### 2. Gemini CLI

```bash
gemini skills install https://github.com/fblissjr/fb-gemini-plugins.git --path skills/heylook-provider/skills/heylook-provider
```

### 3. Gemini Spark & Gemini App (`Customize > Skills`)

- **Option A — Single-File Upload or Paste**:
  Upload or paste `skills/heylook-provider/skills/heylook-provider/SKILL.md` in **Customize $\rightarrow$ Skills**.
- **Option B — Full Skill Package ZIP Upload (Includes `references/` and `scripts/`)**:
  ```bash
  (cd skills/heylook-provider/skills/heylook-provider && zip -r ../../../../heylook-provider-skill.zip SKILL.md references/ scripts/)
  ```
  Upload `heylook-provider-skill.zip` via **Skills $\rightarrow$ + $\rightarrow$ Upload skill**.

### 4. Claude Code

```bash
/plugin install heylook-provider@fb-claude-skills
```

## Skills

| Skill | Trigger | Description |
|-------|---------|-------------|
| `heylook-provider` | "add heylook as a provider", "heylook API", a 400/401/403/404/409/422/429/503 from a heylook request, configuring `x-api-key` or Bearer auth, wiring `tools`/`tool_choice`, sending `system_media` images or user-turn `video` bursts/clips, warming prefixes via `/v1/cache/warm`, parsing its SSE stream, cancelling an in-flight request or ending thinking early, computing embeddings (MLX, gguf, or non-evicting `coreai-ane`), wiring native STT (MLX or ANE) or streaming PCM16 TTS with cloning, `instruct`, and `prosody` steering, using its conversation store or presets | Runtime model discovery against install-local ids, capability gating, auth & browser-origin guards, patch-aligned client-side image resize, prefix-scoped multimodal caching, isolated ANE/audio workers, and the deliberate differences from Anthropic's spec |

## Invocation

```text
/heylook-provider
```

Or automatically, when a session is wiring an app to heylook or debugging a request against it.

## Capability Probe CLI (`scripts/probe.py`)

```bash
# Print full capability matrix (models, provider, context length, thinking depth vocabulary, capabilities)
python3 skills/heylook-provider/skills/heylook-provider/scripts/probe.py --base http://localhost:8000

# Require specific capabilities (exits 0 if matched, 2 if unmatched, 1 if server unreadable)
python3 skills/heylook-provider/skills/heylook-provider/scripts/probe.py --base http://localhost:8000 --need vision

# Machine-readable JSON output
python3 skills/heylook-provider/skills/heylook-provider/scripts/probe.py --base http://localhost:8000 --json
```

## What it carries

heylook exposes `/v1/messages` plus shared-prefix `POST /v1/messages/branches`
(`2..8` lockstep MLX arms with `branch_index` SSE multiplexing; OpenAI-compatible
`/v1/chat/completions` was removed in heylook 1.79.66). An Anthropic SDK habit
mostly transfers; what does not is everything following from the server being
**local and single-user**:

- Model ids are **install-local** — the registry is override-only, so the
  served roster is whatever the operator downloaded. Discovery is not
  optional, a literal id in source is a 400 on another machine, and there is
  no default model to fall back on.
- **Capabilities are per-model**, and narrower than the declared modalities.
  Gating on them is necessary and not sufficient: gguf carries no capability
  guard, an operator can override a model's list outright, and the refusal
  that follows has two shapes — a 400, or an in-band error event on a stream.
  Context length, the thinking-depth vocabulary and the request fields an
  engine reads come from each model's `engine` object.
- `max_tokens` on an `image` block (`2.0.586+`) sets that picture's own vision-token
  budget. It is the control that works on Gemma 4, which resizes every picture to
  fill one tier. Elsewhere the client still downscales before sending
  (snapping to `engine.vision.patch_align_px` when available to hit MLX's
  zero-resample fast path), and `/v1/models/{id}/image-plan` reports what a
  size costs the model (exact when loaded, or static checkpoint estimates with
  `estimated: true` when unloaded on `2.0.528+`) plus optional `max_tokens`
  patch-aligned `recommended` dimensions.
- `max_tokens` is **optional** — absent means the server's 4-layer sampler cascade
  decides (floor, vendor `generation_config` / GGUF header, model `model.heylook.toml`
  incl. per-model `thinking_budget_tokens` and `repetition_context_size` defaults
  across MLX and GGUF, request with `thinking.budget_tokens: 0` explicit uncap
  sentinel), so a client-side default carried over from Anthropic code silently
  overrides the model's configured floor.
- **Parameter layering across surfaces**: top-level `system` on stateless `/v1/messages`
  (`preset`/`preset_id`/`sampler` = 422) vs. server-first `/v1/presets`
  (`GET /v1/presets/{id_or_key}`, rename-safe 3-way `POST /v1/presets/sync` via
  `external_key` + `seeded_sha256`, and static capability-filtered
  `POST /v1/presets/resolve` / `GET /v1/presets/{id_or_key}/resolve` with
  `prompt_mode` chaining and base64 `system_media` inlining without loading
  unloaded models) vs. `/v1/conversations` (server-owned history, detached
  generation runs that outlive disconnect, and store-keyed `params` / `overrides`),
  plus Anthropic SDK vs. raw HTTP tradeoffs.
- **Prefix-scoped multimodal caching, `/v1/cache/warm`, & `MetalKeepAlive`**:
  keeping shared instructions and pinned `system_media` images in top-level
  `system`, replaying assistant `thinking` blocks in `messages` history,
  keeping `reasoning_effort` steady when `changes_prefix` is true, reusing
  prior prefixes and per-image/video ViT features (`vision_cached_images`) when
  adding or swapping images/videos on `b1_runner`, pre-warming prefixes off the
  critical path via `POST /v1/cache/warm` (`messages: []` or
  `open_final_user_turn: true`), per-request `cache_prompt: false` cold
  prefill (`2.0.498+`; leaves warm entries alone on MLX only), and relying on bounded
  post-activity MLX `MetalKeepAlive` across multi-second conversational pauses.
- A busy server answers **503 with `Retry-After`**, which is a queue rather
  than a quota (and transient Metal OOM answers **503** non-streaming with
  `{"detail": "..."}` or in-band SSE `event: error` `overloaded_error`,
  `2.0.590+`).
- A cold model load happens **before the response begins**, putting nothing on
  the connection — indistinguishable from a hang on a non-streaming call.
  `POST /v1/models/{id}/load` moves that wait somewhere you can label it.
- Hanging up on a non-streaming request does not stop it. There is no
  disconnect polling, so an abandoned run keeps the GPU and blocks the queue;
  `X-Request-ID` is the handle and `DELETE /v1/requests/{id}` is the stop.
- **Opt-in server-wide access gate + always-on browser guards (`2.0.263`–`2.0.266`)**:
  when `HEYLOOK_API_KEY` or a mode-`0600` `<HOME>/.heylook/api_key` is set
  (managed as a plain file via `heylookllm key [status|create|clear]`, with
  `create --rotate` to replace the key before re-copying the file over SSH to
  any remote client host), one ASGI gate covers every route, static asset, and
  SSE stream (`x-api-key`, `Authorization: Bearer`, or `/login` session cookie;
  only `/health` and `/login` assets are exempt, with zero source-IP
  exemptions). Independently of any key, the server sends no CORS headers,
  attaches a tightened app CSP (`frame-ancestors 'self'`), enforces
  `allowed_hosts` on `Host`, trusts rightmost forwarded headers from top-level
  `trusted_proxies` in `heylook.toml` (with per-peer `429` throttling on
  `/login` and invalid `x-api-key`/`Bearer` attempts), and refuses state-changing requests
  (`POST`/`PUT`/`PATCH`/`DELETE`) with `403 csrf_rejected` whenever `Origin`
  mismatches `Host` (or a listed `X-Forwarded-Host` for `tailscale serve`) or
  `Sec-Fetch-Site` is `cross-site`/`same-site`. `HEYLOOK_ADMIN_TOKEN` stays an
  optional second factor for headless admin callers only (the web UI never sends
  it).

Plus the deliberate spec differences (`thinking` also takes a bool, depth is
each model's own `reasoning_effort` vocabulary, `system` accepts `text`+`image`
blocks on `"system_media"` models, user turns accept zero-MP4 `frames` bursts
or clips on `"video"` MLX models, engine-neutral `tools` / `tool_choice` gated
on `"tools"`, grammar-constrained `response_format` is removed (`422` — prompt for format or use `tools` + validate client-side instead), removed and misspelt fields
are refused while other unknown fields are ignored, and heylook's stream
extensions including `performance.decoding` and `performance.sampling`), alongside isolated non-evicting
workers for Apple Neural Engine `coreai-ane` embeddings and STT, streaming
containerless PCM16 TTS (`/v1/audio/speech`) with simultaneous cloning,
`instruct`, and continuous `prosody` steering, and server-side named voices
(`/v1/audio/voices`). That list is hand-maintained and
has shipped incomplete, so the skill defers to the server's `/openapi.json`.

Beyond the skill body: reference files (full wire reference, per-family model
guidance for Gemma 4 MoE/Dense, Qwen4 MoE, Muse-Glimmer, looped transformers,
Qwen3-TTS, and CoreAI ANE, every heylook
route grouped by who calls it, with the SQLite-backed conversation store's
differences from `/v1/messages` and the v4 Anatomy applet endpoints, native audio STT/TTS/voices reference, Gemini migration, and client code run against a live
server: streaming, a cancellable non-streaming call, the conversation store,
preset expansion, thinking controls, native audio, and `POST /v1/embeddings`)
and a stdlib `probe.py` that prints a capability matrix from a live server,
with each model's context length and thinking-depth vocabulary.
The body states current behaviour only, so it stays under the size at which
it would be truncated when re-attached after compaction.

## Source of truth

The skill's frontmatter names the heylookitsanllm version it was verified
against — one home for that number, so this page does not carry a copy to
drift. It cites the running server's `/openapi.json` — generated from the
code at boot, with no committed artifact to drift — as authoritative over
its own prose. The longer-form version of the same contract lives in that
repo at
[docs/api_integration.md](https://github.com/fblissjr/heylookitsanllm/blob/main/docs/api_integration.md).

Reverify when heylook's schema module or Messages route changes. That is the
signal; nothing here runs on a calendar.
