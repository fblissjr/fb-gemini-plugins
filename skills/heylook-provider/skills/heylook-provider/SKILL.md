---
name: heylook-provider
description: Wire an application to heylook (heylookitsanllm), a local multimodal LLM, embedding, and audio server on Apple Silicon serving MLX, gguf, and Apple Neural Engine (CoreAI/CoreML) speech and embedding models over an Anthropic Messages-conformant /v1/messages endpoint plus /v1/cache/warm, /v1/embeddings, and /v1/audio/*. Use when adding heylook as a provider alongside Gemini, OpenAI or Anthropic, choosing between direct /v1/messages, presets and the conversation store, wiring Anthropic tools/tool_choice, sending system-prompt images or user-turn video bursts/clips, tuning per-family thinking budgets/effort, samplers, steering, system prompts, prefix-scoped multimodal caching or /v1/cache/warm, configuring x-api-key or Bearer auth, debugging 400/401/403/404/409/422/429/503 errors, parsing SSE streams, cancelling requests or ending thinking early, computing multimodal embeddings (MLX, gguf, or non-evicting CoreAI ANE), running native STT (MLX or ANE) or streaming PCM16 TTS with cloned voices, instruct, and continuous prosody steering, or porting off the removed OpenAI route. Covers install-local model discovery, capability gating, model-family guidance (Qwen4 MoE, Gemma 4 MoE/Dense, Muse-Glimmer, Qwen3-TTS), Anthropic SDK vs raw HTTP tradeoffs, and patch-aligned client-side image resize. Not for hosted Gemini APIs or working inside heylook itself.
metadata:
  verified_against: "heylookitsanllm 2.0.388"
---

# heylook as an inference provider

Local inference server on Apple Silicon: MLX (`mlx-vlm` via heylook's thin `B=1` CoW runner or `BatchGenerator` fallback), gguf (`llama-server` subprocesses), and isolated non-evicting sidecar workers (`mlx-audio` for MLX STT/TTS and `coreai-ane` for Apple Neural Engine speech and `EmbeddingGemma 2` bundles). Default base `http://localhost:8000`.

`POST /v1/messages` conforms to Anthropic's Messages API (typed content blocks, top-level `system`, `stop_sequences`, Messages SSE grammar with `ping` keepalives and no `[DONE]`), so Anthropic habits mostly transfer. What differs follows from the server being **local and single-user**: model ids belong to the install, capabilities vary per model, images are resized by you, unset sampler fields use the model's own cascade, and a busy server queues rather than scales.

This file states behaviour as of `metadata.verified_against`. For older servers, read `server_version` from `/v1/capabilities`, then `references/older_servers.md`.

<done>
Each line points to the section that states the rule; never weaken a pointer into a second copy.

- Model ids resolved at runtime, never literal in source, and always sent. → `<discovery>`
- Features gated on `capabilities` and `engine`, **plus** handling 400, in-band `invalid_request_error`, and the silent gguf case. → `<discovery>`
- Unset sampler fields omitted for cascade defaults; presets client-expanded with store-to-wire renames; conversation store distinguished from `/v1/messages`. → `<parameters>`
- Prompt caching kept warm via top-level `system` (including `system_media` images), replayed assistant `thinking` blocks, stable `reasoning_effort`, prefix-scoped multimodal caching (`vision_cached_images`), and optional `POST /v1/cache/warm`. → `<caching>`
- Images downscaled client-side (patch-aligned to `engine.vision.patch_align_px` when known) before the request is built. → `<image_resize>`
- `401` (`auth_required`), `403` (Host check or `csrf_rejected`), and `503` (`model_overloaded` backoff vs `auth_misconfigured` hard error) handled distinctly; in-band `error` events end `/v1/messages` streams and never render as assistant output. → `<status_codes>`
- Optional access key (`x-api-key` or `Authorization: Bearer`), always-on `Origin`/`Sec-Fetch-Site` rules, fresh per-request `X-Request-ID`, and explicit `DELETE` on non-streaming cancel honoured. → `<operations>`
- Telemetry null-checked, with `generation_duration_ms` as the throughput denominator. → `<operations>`
</done>

<discovery>
Model ids are **install-local**. The registry is override-only: any model under a scanned folder is served with derived defaults, so an id that worked on one machine is a 400 on another. There is no default model: a request without `model` is a 400 listing the ids.

Query the live server before writing client code; if it is down, ask the user to start it rather than guessing ids:

```bash
curl -s localhost:8000/v1/models        # add -H "x-api-key: $HEYLOOK_API_KEY" when gated
curl -s localhost:8000/v1/capabilities  # server version, Metal device, optimizations
python3 "${CLAUDE_SKILL_DIR:-skills/heylook-provider/skills/heylook-provider}/scripts/probe.py" --base http://localhost:8000 --need vision
```

`probe.py` automatically sends `--api-key`, `HEYLOOK_API_KEY`, or a mode-`0600` `<HOME>/.heylook/api_key` (`$HEYLOOK_API_KEY_FILE`). It exits `0` when matched, `2` when no model meets `--need` (including an empty roster), and `1` when unreadable (`401` = access gate or proxy requires a key; `403` = heylook Host check; `503 auth_misconfigured` = bad key-file permissions).

**Gate features on `capabilities`, not `modalities`.** Filter chat selectors on `chat`: embedding models advertise `embedding` (`POST /v1/embeddings`, `references/embeddings.md`) and audio models advertise `stt` or `tts`/`tts_streaming`/`voice_cloning`/`tts_instruct`/`tts_prosody` (`/v1/audio/*`, `references/audio.md`), with **no `chat`** (sending `/v1/messages` to an embedding or audio model is a 400). MLX chat models strip audio towers at load, so MLX chat rows never advertise `audio` (sending audio blocks to MLX `/v1/messages` is a 400; gguf serves them with a projector). Gate function calling on `"tools"`, system-prompt image blocks on `"system_media"`, and user-turn video bursts/clips on `"video"`.

Read finer controls from each row's `engine` object (`{value, provenance, source}` facts read at `.value`; `engine.thinking`, `engine.vision`, `engine.steering`, `engine.embedding`, and `engine.audio` are plain objects; full shape in `references/wire_reference.md`):

- `engine.runtime.value`: `mlx-vlm`, `llama.cpp`, `mlx-audio`, or `coreai-ane`.
- `engine.context.length.value`: context window ceiling.
- `engine.thinking`: template switch, `depth` vocabulary (`values`, `aliases`, `default`, `off`, `changes_prefix`, `unknown`), and `budget`.
- `engine.vision`: non-null on vision models (`supports_system_media`, `supports_video`, `patch_align_px`, `min_pixels`, `max_pixels`, `native_grid_px`, `temporal_patch_size`, `max_soft_tokens`).
- `engine.steering`: non-null on `"steering"` MLX models (`source`, `pack`, `axes`, `min_weight`, `max_weight`, `layers`, `apply_in_thinking`).
- `engine.decoding`: `mode` (`autoregressive` | `diffusion`), `request_fields` (hide controls not listed when non-null), and on loaded autoregressive MLX models `runner` (`b1_runner` vs `batch_generator`).
- `engine.cache`: `reuse_mode` (`cow_prefix` / `cow_prefix_recurrent` on `b1_runner`, `checkpoints` / `blocks` on fallback), `image_reuse`, `memory_budget_bytes`.
- `engine.settings.metal_keep_alive`: bounded post-activity Metal residency keep-alive seconds on both MLX (`HEYLOOK_MLX_METAL_KEEP_ALIVE_S`, default `120`) and gguf.
- `engine.template.prefix_stable` and `engine.template.caps` (`chat_template_caps` on loaded gguf; `not_applicable` on MLX).
- `engine.embedding`: non-null on embedding models (`modalities`, `dimensions`, `prompts`, `video_windows`, `limits`, plus `compute: "ane"` on non-evicting `coreai-ane` bundles).
- `engine.audio`: non-null on STT/TTS models (`kind`, `architecture`, optional `compute: "ane"`, `sample_rate`, `voices`, `builtin_voices`, `registered_voices`, `speaker_encoder_source`, `supports_prosody`, `prosody_axes`, `prosody_source`, feature flags, `limits`).

Handle media refusals anyway: MLX refuses images on non-user turns (except `system` on `system_media`-capable templates) and video on non-user turns or non-video models with a 400, explicit `heylook.toml` `capabilities` overrides are honoured verbatim, and gguf forwards blocks to `llama-server` (400 / `invalid_request_error` on rejection, or a silent 200 ignoring the image). Refusals arrive as HTTP 400 non-streaming or an in-band `event: error` (`invalid_request_error`) on streams. `GET /openapi.json` is generated at boot and outranks all prose.
</discovery>

<parameters>
Choose your integration surface and parameter spellings deliberately:

| Surface | System prompt | Sampler & thinking keys | History / media ownership |
|---|---|---|---|
| **Direct `POST /v1/messages`** | Top-level `system` string or `TextBlock\|ImageBlock` list (`system_prompt` = 422) | Wire names: `thinking` (bool or `{type, budget_tokens}`), `reasoning_effort`, `max_tokens`, etc. | Client owns turns and media; stateless |
| **Presets `GET /v1/presets` -> `/v1/messages`** | Preset `system_prompt` (+ optional `system_media`) expanded into top-level `system` | Client expands store `params`: rename `enable_thinking` & `thinking_budget_tokens` -> `thinking`; filter `reasoning_effort` | Client expands preset per request (`preset` on wire = 422); `heylook presets sync` CLI syncs files |
| **Conversation Store `/v1/conversations`** | `system_prompt` + `system_media` columns on conversation | Store names (`enable_thinking`, `thinking_budget_tokens`): `params` 422-validated on write; `overrides` silently drops bad keys | Server SQLite (WAL) store + immutable `/media/{id}` (HTTP `Range`) & `/system-media/{id}` blobs |

1. **4-layer sampler cascade (omit what you have no opinion on).** When `/v1/messages` omits a sampler knob, heylook resolves: `GLOBAL_SAMPLER_FLOOR` (`temperature: 1.0`, `top_p: 0.95`, `max_tokens: 16384`, penalties/top_k off) -> **vendor metadata** (`generation_config.json` on MLX, `general.sampling.*` on GGUF) -> model `heylook.toml` -> request. Inspect resolved values per model via `sampler_defaults` and `sampler_sources` on `/v1/models`. Unlike Anthropic, `max_tokens` is optional: hardcoding a client default overrides every model's vendor/configured floor.
2. **Presets are strictly client-expanded (`references/routes.md`, `references/client_recipes.md`).** Sending `preset` or `sampler` on `/v1/messages` is a 422. Follow the **override-box rule**: if a preset's `system_prompt` is `null` or `""`, leave the caller's or conversation's system prompt untouched rather than blanking it. Always rename `enable_thinking` / `thinking_budget_tokens` to `thinking` and drop unoffered `reasoning_effort` before posting to `/v1/messages`.
3. **Conversation Store (`/v1/conversations/{id}/generate`).** Server builds the prompt, persists turns, and runs generations in a detached task that **outlives client disconnect** (`GET` reports `generating: true|false`; stop only via `DELETE /v1/conversations/{id}/generate`). Only one run per conversation (`409 generation_in_progress`).
4. **Anthropic SDK vs. raw HTTP (`httpx`/`fetch`).** With the Anthropic SDK, set `base_url` to the origin (`http://localhost:8000`, no `/v1`) and pass `api_key` (the real key when the access gate is on, or any placeholder when off; `auth_token` also works via `Authorization: Bearer`). Tradeoffs: the SDK forces `max_tokens` (overriding the cascade), requires `extra_body` for extensions (`min_p`, `repetition_penalty`, `presence_penalty`, `seed`, `reasoning_effort`, `response_format`), and drops `heylook_progress` / `message_stop.performance`. Use raw HTTP when you want full cascade semantics, telemetry, and cancellation control.
</parameters>

<wire>
`/v1/messages` is the only inference route (`/v1/chat/completions` is 404; `references/openai_wire.md`).

Key differences from Anthropic's Messages API:

- **`max_tokens` is optional** (see `<parameters>`).
- **`thinking` takes a bool** or `{"type": "enabled"|"disabled", "budget_tokens": N}` (both fields optional; gate `budget_tokens` on `thinking_budget`; 400 on MLX harmony models).
- **`reasoning_effort`** uses each model's own template vocabulary (`engine.thinking.depth.values`, `depth.default` for what omitting it runs — including operator `chat_template.heylook.jinja` overrides — `depth.off` folds into off, `depth.unknown: "verbatim"` accepts any word). Never map a generic low/medium/high scale or hardcode a vendor default across models; an unoffered value is a 400, as is combining `thinking: false` with a non-off `reasoning_effort` on templates where `off_rejects_depth` is true (pre-stream 400).
- **Engine-neutral Anthropic `tools` / `tool_choice`**: declare function tools (`{name, description, input_schema}`), pass `tool_choice` (`auto`, `any`, `none`, or `{type: "tool", name}`), read `tool_use` blocks / SSE `input_json_delta` / `stop_reason: "tool_use"`, and return `tool_result` blocks across both MLX (`mlx_vlm.tools`) and GGUF (`llama-server`). Gate on `"tools"` (400 if unsupported); Anthropic server-side tools (web search, bash, computer use) are not implemented.
- **`response_format`** uses OpenAI's shape (`json_schema`, `json_object`, `text`); 400 on harmony, diffusion, and continuations.
- **Thinking blocks carry no `signature`**, and there is no `signature_delta`. Join only `text` output blocks for the answer (`thinking` blocks hold reasoning, echoed under both `thinking` and `text`).
- **`message_start.usage.input_tokens` is 0**; read usage from `message_delta`. Whole prompt = `input_tokens` (processed) + `cache_read_input_tokens` (reused).
- **A trailing assistant message is continued**, not answered; a thinking-only trailing assistant turn resumes inside that thought.
- **Refused vs ignored fields**: `logprobs`, `top_logprobs`, `sampler`, `preset`, `vision_tokens`, `show_special_tokens: true`, and misspellings `enable_thinking`, `max_new_tokens`, `system_prompt`, `chat_template_kwargs` are a **422** naming the fix. Other unknown fields are **silently ignored**.
- **System-prompt images & user-turn video**: `system` accepts either a string or an ordered list of `text` and `image` blocks on models advertising `"system_media"` / `engine.vision.supports_system_media` (400 on unsupported templates). User turns accept `{"type": "video", "source": {"type": "frames", "frames": [...], "fps": 2.0}}` (zero-MP4 bursts up to 64 frames) or `base64`/`url` clips (up to 64 MiB) on MLX models advertising `"video"` / `engine.vision.supports_video` (400 on GGUF, non-video MLX, or non-user roles).
- **Extensions & engine notes**: `min_p`, `repetition_penalty`, `repetition_context_size`, `presence_penalty`, `loop_contrast`, `layer_contrast` (passes through `<think>`), `steering` (`{axis: float}` in `[-2.0, 2.0]` on `"steering"` MLX; bypasses `<think>`, preserves APC & MTP), `seed`, `reasoning_effort`, `response_format`; streams add `heylook_progress` and `message_stop.performance` (incl. `performance.decoding`). Penalties count generated-only tokens on MLX vs prompt+generated on GGUF; keep `repetition_penalty: 1.0` and send `top_k: 0` with `min_p`. MLX `mtp` drafts with penalties, `budget_tokens`, and `steering`; `response_format`, `loop_contrast`/`layer_contrast`, logit bias, and prompts past `draft_max_context` run undrafted. Per-family tuning (Gemma 4 `budget_tokens`, Qwen4 tiers/EGV): `references/model_guidance.md`. Detail: `references/wire_reference.md`.
</wire>

<caching>
Both engines reuse KV prefixes automatically across turns and requests (MLX via `b1_runner` zero-copy CoW `PrefixCacheStore` + per-image/video `VisionFeatureCache` or `BatchGenerator` APC; gguf via `llama-server` slot cache + `-cram`). Bounded post-activity MLX `MetalKeepAlive` (`engine.settings.metal_keep_alive`, default `120` s) keeps Metal residency warm across conversational pauses. Maximize hits by structuring prompts cleanly:

1. **Put shared instructions and pinned reference images in top-level `system` (exact boundary cached on text and vision)** — place stable images ahead of mutable system text when using `system_media` — or place static preamble ahead of variable input in `user_only` turns (coarse interior checkpoints).
2. **Preserve assistant `thinking` blocks in multi-turn `messages` history.** `InputContentBlock` accepts `ThinkingBlock`. Replaying prior `thinking` blocks preserves KV prefix hits on models whose templates keep reasoning (e.g. Qwen3.8 on both engines); stripping them breaks the prefix at the closed thought. heylook adapts `thinking` per template (`reasoning_content`, `<think>` tags, or drop).
3. **Keep `reasoning_effort` steady mid-thread** when `engine.thinking.depth.changes_prefix` is true; changing it alters the rendered prefix and forces a full re-prefill.
4. **Prefix-scoped multimodal caching (`b1_runner`):** MLX `b1_runner` (Qwen3.5, Qwen4, Gemma 4) salts each prefix length `m` only by media spans ending `<= m` and caches projected ViT features per image/video (`VisionFeatureCache`). Adding or swapping a later image/video restores earlier prefixes and skips ViT on cached media; pure-text suffixes after a media prefix skip `get_input_embeddings`. Fallback paths still key on the whole image list (`cause == "new_image_set"`).
5. **Pre-warm prefixes (`POST /v1/cache/warm`):** warm `[system + system_media]` once (`messages: []`), or overlap Metal visual prefill with ANE STT via trailing user media + `open_final_user_turn: true` (checkpoints recurrent/DeltaNet right after `<|vision_end|>`). Exact hits skip prefill; cancel with `DELETE /v1/requests/{id}`.
6. **Verify reuse in responses:** check `engine.template.prefix_stable.value` up front and inspect `usage.cache_read_input_tokens` and `performance.cache` (`outcome`, `cause`, `cached_tokens`, `vision_cached_images`, `vision_total_images`).
</caching>

<image_resize>
`/v1/messages` has no server-side resize (`server_side_image_resize: false`); resize client-side before sending: longest edge ~2048px (or a tighter budget for live/webcam frames), photos as JPEG ~0.85 quality, PNG kept as PNG, EXIF orientation applied. When `engine.vision` is populated, snapping dimensions to `patch_align_px` (e.g. `32` on Qwen4, `48` on Gemma 4) and `>= min_pixels` lets MLX take its zero-resample fast path (`2.0.348+`). Only `base64` (raw, no `data:` prefix) and `http(s)` URLs (MLX refuses local paths). Prefer Anthropic's nested `source` object (`/v1/conversations` requires it). `POST /v1/models/{id}/image-plan` (resident models only; 409 otherwise) accepts optional `max_tokens` (`16..16384`) and returns token cost, engine resize `target` (null on gguf), and patch-aligned `recommended` / `recommended_tokens`. Recipes: `references/client_recipes.md`.
</image_resize>

<status_codes>
| Code | Meaning | Response |
|---|---|---|
| 400 | Pick a different model or input | No `model`, unknown/disabled id (ids in `detail`), or model refusal (unoffered capability/depth, over-long prompt, harmony budget/schema, audio on MLX, non-user image on MLX) |
| 401 | Authentication required | `{"error":{"code":"auth_required"}}` (+ `WWW-Authenticate: Bearer`) when the server access gate is on and `x-api-key` / `Authorization: Bearer` / session cookie is missing or invalid; or `X-Heylook-Admin-Token` missing on admin routes |
| 403 | Host or Origin/Sec-Fetch-Site check | Unknown `Host` header (`allowed_hosts` fix in `detail`), or state-changing request (`POST`/`PUT`/`PATCH`/`DELETE`) with mismatched `Origin` or `Sec-Fetch-Site` (`cross-site`/`same-site`) (`{"error":{"code":"csrf_rejected"}}`) |
| 409 | Conflict / not resident | Conversation busy (`generation_in_progress`), `/image-plan` or `/prompt` on unloaded model, unload while generating, cancelled embedding/audio, or existing voice with `overwrite=false` |
| 422 | Malformed body | Refused/misspelt field, empty media payload, out-of-range value, extra field on strict `/v1/embeddings` or `/v1/audio/speech`, or invalid audio upload/voice/flags |
| 429 | Login rate limit | Too many failed `POST /login` attempts (10 per 60 s per peer) + `Retry-After` |
| 500 | Broken model or decode error | Load failure or gguf/audio worker error |
| 503 | Backpressure (retry), unavailable runtime, or key misconfigured | `{"error":{"code":"model_overloaded"}}` + `Retry-After` (retry with backoff), unavailable audio runtime, **or** `{"error":{"code":"auth_misconfigured"}}` (key file has group/other bits or is empty — fail fast, do not retry) |

503 `model_overloaded` is normal queue backpressure on a single-user server: retry with backoff on `Retry-After` (floor >= 1s), after checking `error.code != "auth_misconfigured"`. On a stream after headers flush (HTTP 200), late refusals arrive as `event: error` (`invalid_request_error` -> 400 path; `api_error` -> 500 path), ending `/v1/messages` streams immediately. Ignore `ping` and unrecognized events.
</status_codes>

<operations>
- **Cold loads are silent on the wire.** Startup loads nothing, and loading happens before HTTP headers are written (no `message_start`, no `ping`). Use `POST /v1/models/{id}/load` (percent-encode `{id}`) to turn loads into a labellable request; add `?warm=true` (and `&warm_vision=true` on VLMs) on startup/model-switch. Calling `/load` on an audio model or a `coreai-ane` embedding model warms its isolated worker without evicting the active LLM or entering the LLM FIFO gate.
- **One LLM/MLX-embedding model is resident by default (LRU), and one GPU engine family at a time**: switching MLX <-> gguf evicts the other. Isolated `mlx-audio` and `coreai-ane` workers (ANE STT and ANE `EmbeddingGemma 2`, `engine.runtime.value == "coreai-ane"`) live in their own non-evicting pools and never touch the LLM LRU or FIFO gate. Batch GPU work by model.
- **Opt-in access gate + always-on guards.** `HEYLOOK_API_KEY` or mode-`0600` `<HOME>/.heylook/api_key` (`$HEYLOOK_API_KEY_FILE`, never in `heylook.toml`; `heylookllm key [status|create|clear]`, `--rotate`) gates every route, asset, and stream with zero IP exemptions (only `/health` and `/login` assets exempt) via `x-api-key`, `Authorization: Bearer`, or `/login` cookie (`heylook_session`, 429 limit, safe `?next=`, `POST /logout`). Always-on: `CSP: frame-ancestors 'self'`, `nosniff`, `Referrer-Policy: same-origin` (no CORS; `X-Accel-Buffering: no`; `UVICORN_TIMEOUT_KEEP_ALIVE = 130` s), `Host` check (`allowed_hosts`), media SSRF/size caps (images <= 25 MiB, videos <= 64 MiB), and `403 csrf_rejected` on cross/same-site or mismatched-`Origin` writes (`tailscale serve` needs `.ts.net` in `allowed_hosts`). `HEYLOOK_ADMIN_TOKEN` (`X-Heylook-Admin-Token`) is headless-only (UI never sends it). Detail: `references/wire_reference.md`.
- **Send a fresh `X-Request-ID` per request** (UUID matches `[A-Za-z0-9._:-]{1,128}`). Reused ids cancel every request sharing them! Track it for `DELETE /v1/requests/{request_id}` (covers `/v1/messages`, `/v1/cache/warm`, `/v1/embeddings` including `coreai-ane`, `/v1/audio/transcriptions` including ANE, and `/v1/audio/speech`; essential for non-streaming calls since hanging up does not stop them; cancelled `/v1/messages` runs return `stop_reason: "max_tokens"`).
- **End thinking early with the same id**: `POST /v1/requests/{request_id}/reasoning-end` closes the open `thinking` block at the next token and continues to the reply (`200` = signalled, not yet closed). Use `DELETE`/`POST` under `/v1/conversations/{id}/generate` for conversation runs.
- **Telemetry is always on and optional per field.** Null-check `performance` (absent in streams vs `null` non-streaming) and every sub-field. Throughput denominator is `generation_duration_ms` (excludes queue wait and load); TTFT is never returned (time the first delta yourself).
</operations>

<references>
| File | Holds | Load when |
|---|---|---|
| `references/wire_reference.md` | Every `/v1/messages` field, block, cascade, caching, stream event, error, Access gate, and `/v1/models` `engine` row | Writing or debugging a request |
| `references/model_guidance.md` | Per-family thinking/CoT budgets, samplers, steering & latency (Gemma 4, Qwen4, Muse-Glimmer, looped, TTS/ANE) | Tuning a model family or CoT latency |
| `references/older_servers.md` | Version boundaries by topic | Target server predates `metadata.verified_against` |
| `references/openai_wire.md` | Porting off removed `/v1/chat/completions` | Migrating an OpenAI-SDK client |
| `references/embeddings.md` | `POST /v1/embeddings`: multimodal inputs, `limits`, `video_windows` (`"fps"` default vs `"content"`, overlapping `stride` on MLX + ANE) | Computing embeddings |
| `references/audio.md` | `/v1/audio/transcriptions` (MLX + CoreAI ANE + `acoustics`), streaming PCM16 `/v1/audio/speech`, `/v1/audio/voices` | Wiring STT, streaming TTS, or named voices |
| `references/routes.md` | Surface comparison matrix, `/health` & `/login`, conversation store, presets, and admin routes | Using presets, conversation store, or admin endpoints |
| `references/gemini_migration.md` | Field mapping and structural mismatches vs Gemini `generateContent` | Adding heylook beside Gemini |
| `references/client_recipes.md` | Auth-ready streaming clients, Anthropic SDK setup, preset expansion, embeddings batching, image resize | Writing client code |
| `scripts/probe.py` | Capability matrix from a live server (`<HOME>/.gemini/config/plugins/heylook-provider/skills/heylook-provider/scripts/probe.py` when installed globally) | Discovery |

Authoritative beyond all of these: the running server's `/openapi.json`, then `docs/api_integration.md` in `heylookitsanllm`.
</references>
