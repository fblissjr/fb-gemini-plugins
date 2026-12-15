---
name: heylook-provider
description: Wire an application to heylook (heylookitsanllm), a local multimodal LLM, embedding, and audio server on Apple Silicon serving MLX, gguf, and Apple Neural Engine (CoreAI/CoreML) speech and embedding models over an Anthropic Messages-conformant /v1/messages endpoint plus /v1/presets/{sync,resolve}, /v1/cache/warm, /v1/embeddings, and /v1/audio/*. Use when adding heylook as a provider alongside Gemini, OpenAI or Anthropic, choosing between direct /v1/messages, server-first presets (/v1/presets/sync, /v1/presets/resolve) and the conversation store, wiring Anthropic tools/tool_choice, sending system-prompt images or user-turn video bursts/clips, tuning per-family thinking budgets/effort (incl. budget_tokens: 0 uncap sentinel and per-model defaults), samplers, system prompts, prefix-scoped multimodal caching or /v1/cache/warm, configuring x-api-key or Bearer auth, debugging 400/401/403/404/409/422/429/503 errors, parsing SSE streams, cancelling requests or ending thinking early, computing multimodal embeddings (MLX, gguf, or non-evicting CoreAI ANE), running native STT (MLX or ANE) or streaming PCM16 TTS with cloned voices, instruct, and continuous prosody steering, or porting off the removed OpenAI route. Covers install-local model discovery, capability gating, model-family guidance (Qwen4 MoE, Gemma 4 MoE/Dense, Muse-Glimmer, Qwen3-TTS), Anthropic SDK vs raw HTTP tradeoffs, and patch-aligned client-side image resize. Not for hosted Gemini APIs or working inside heylook itself.
metadata:
  verified_against: "heylookitsanllm 2.0.468"
---

# heylook as an inference provider

Local inference server on Apple Silicon: MLX (`mlx-vlm` via heylook's thin `B=1` CoW runner or `BatchGenerator` fallback), gguf (`llama-server` subprocesses), and isolated non-evicting sidecar workers (`mlx-audio` for MLX STT/TTS and `coreai-ane` for Apple Neural Engine speech and `EmbeddingGemma 2` bundles). Default base `http://localhost:8000`.

`POST /v1/messages` conforms to Anthropic's Messages API (typed content blocks, top-level `system`, `stop_sequences`, Messages SSE grammar with `ping` keepalives and no `[DONE]`), so Anthropic habits mostly transfer. What differs follows from the server being **local and single-user**: model ids belong to the install, capabilities vary per model, images are resized by you, unset sampler fields use the model's own cascade, and a busy server queues rather than scales.

This file states behaviour as of `metadata.verified_against`. For older servers, read `server_version` from `/v1/capabilities`, then `references/older_servers.md`.

<done>
Each line points to the section that states the rule; never weaken a pointer into a second copy.

- Model ids resolved at runtime, never literal in source, and always sent. → `<discovery>`
- Features gated on `capabilities` and `engine`, **plus** handling 400, in-band `invalid_request_error`, and the silent gguf case. → `<discovery>`
- Unset sampler fields omitted for cascade defaults (incl. per-model `thinking_budget_tokens` & `repetition_context_size`, with `budget_tokens: 0` uncap); presets resolved via `POST /v1/presets/resolve` and synced via `POST /v1/presets/sync`; conversation store distinguished from `/v1/messages`. → `<parameters>`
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
curl -s localhost:8000/v1/capabilities  # server version, Metal device, endpoints/features
python3 "${CLAUDE_SKILL_DIR:-skills/heylook-provider/skills/heylook-provider}/scripts/probe.py" --base http://localhost:8000 --need vision
```

`probe.py` automatically sends `--api-key`, `HEYLOOK_API_KEY`, or a mode-`0600` `<HOME>/.heylook/api_key` (`$HEYLOOK_API_KEY_FILE`). It exits `0` when matched, `2` when no model meets `--need` (including an empty roster), and `1` when unreadable (`401` = access gate or proxy requires a key; `403` = heylook Host check; `503 auth_misconfigured` = bad key-file permissions).

**Gate features on `capabilities`, not `modalities`.** Filter chat selectors on `chat`: embedding models advertise `embedding` (`POST /v1/embeddings`, `references/embeddings.md`) and audio models advertise `stt` or `tts` (`tts_streaming`/`voice_cloning`/`tts_instruct`/`tts_prosody`, `references/audio.md`), with **no `chat`** (400 on `/v1/messages`). MLX chat models strip audio towers at load (audio blocks on MLX `/v1/messages` = 400; gguf serves them with a projector). Gate tools on `"tools"`, system images on `"system_media"`, and user video bursts/clips on `"video"`.

Read finer controls from `engine` (`{value, provenance, source}` facts read at `.value`; `thinking`, `vision`, `embedding`, `audio` are plain objects; full shape in `references/wire_reference.md`):

- `engine.runtime.value`: `mlx-vlm`, `llama.cpp`, `mlx-audio`, or `coreai-ane`.
- `engine.context.length.value`: context window ceiling.
- `engine.thinking`: `switch`, `depth` (`values`, `aliases`, `default`, `off`, `changes_prefix`, `unknown`), and `budget`.
- `engine.vision`: `supports_system_media`, `supports_video`, `patch_align_px`, `min_pixels`, `max_pixels`, `native_grid_px`, `temporal_patch_size`, `max_soft_tokens`.
- `engine.decoding`: `mode` (`autoregressive` | `diffusion`), `request_fields` (hide unlisted controls), and loaded MLX `runner` (`b1_runner` vs `batch_generator`).
- `engine.cache`: `reuse_mode` (`cow_prefix` / `cow_prefix_recurrent` on `b1_runner`), `image_reuse`, `memory_budget_bytes`.
- `engine.settings.metal_keep_alive`: post-activity Metal keep-alive seconds (default `120`).
- `engine.template.prefix_stable` and `engine.template.caps` (`chat_template_caps` on loaded gguf; `not_applicable` on MLX).
- `engine.embedding`: `modalities`, `dimensions`, `prompts`, `video_windows`, `audio_windows`, `vision_tokens`, `limits`, `compute: "ane"` (`coreai-ane`).
- `engine.audio`: `kind`, `architecture`, `compute: "ane"`, `sample_rate`, `voices`/`builtin_voices`/`registered_voices`, `speaker_encoder_source`, `supports_prosody`, `prosody_axes`, runtime-bound flags, `limits`.

Handle refusals anyway: MLX refuses non-user images (except `system` on `system_media` templates) and video on non-video/non-user turns (400), `heylook.toml` `capabilities` overrides are honoured verbatim, and gguf forwards to `llama-server` (400 / `invalid_request_error`, or silent 200 ignoring media). Refusals arrive as HTTP 400 non-streaming or in-band `event: error` (`invalid_request_error`) on streams. `GET /openapi.json` outranks all prose.
</discovery>

<parameters>
Choose your integration surface and parameter spellings deliberately:

| Surface | System prompt | Sampler & thinking keys | History / media ownership |
|---|---|---|---|
| **Direct `POST /v1/messages`** | Top-level `system` string or `TextBlock\|ImageBlock` list (`system_prompt` = 422) | Wire names: `thinking` (bool or `{type, budget_tokens}`), `reasoning_effort`, `max_tokens`, etc. | Client owns turns and media; stateless |
| **Presets `/v1/presets` -> `/v1/messages`** | `system_prompt` (`replace\|prepend\|append`), `system_media`, & `composition` recipes -> `system` (or Turn 1 on `"first_user"`) | `POST /v1/presets/resolve` (or `GET .../resolve?model=`) returns filtered `messages_payload` + `resolved_*` without loading | Stateless `/v1/messages` (`preset`/`preset_id`/`sampler` = 422); `POST /v1/presets/sync` (`external_key`, 3-way `auto_update`, `composition`) |
| **Conversation Store `/v1/conversations`** | `system_prompt` + `system_media` (auto-hoisted to Turn 1 on vision models without native `system_media`) | Store names (`enable_thinking`, `thinking_budget_tokens`): `params` 422-validated; `overrides` drops bad keys | SQLite (WAL) store + immutable `/media/{id}` (`Range`) & `/system-media/{id}` blobs + `applied_preset_ids` |

1. **4-layer sampler cascade (omit what you have no opinion on).** `GLOBAL_SAMPLER_FLOOR` (`temp: 1.0`, `top_p: 0.95`, `max_tokens: 16384`, penalties/top_k off) -> **vendor metadata** (`generation_config.json` / GGUF `general.sampling.*`) -> `model.heylook.toml` / `heylook.toml` (incl. per-model `thinking_budget_tokens >= 1` and `repetition_context_size >= 1` on MLX & GGUF; `seed` and `system_prompt` forbidden) -> request. Read `sampler_defaults`/`sampler_sources` on `/v1/models`; never hardcode `max_tokens`.
2. **Server-first presets, stateless `/v1/messages` (`references/routes.md`, `references/client_recipes.md`).** `preset`/`preset_id`/`sampler` on `/v1/messages` return `422`. Inspect machine-readable preset channels and sampler bounds via `GET /v1/presets/schema` (`2.0.448+`). Presets carry optional `tags` (normalized lowercase, max 32), derived `kind` (`base|addon|media|sampler|bundle|recipe`), `channels` (`text|media|params|tags`), & `namespace` (prefix before `:` or `/`; `?kind=&namespace=&tag=`), plus optional `composition` recipe stacks. Fetch via `GET /v1/presets/{id_or_key}` (`id` then `external_key`, slash keys ok), sync via `POST /v1/presets/sync` (`dry_run`/`apply`, 3-way `auto_update` via `seeded_sha256 == prompt_sha256`), and resolve via `POST /v1/presets/resolve` (`model` optional on `2.0.448+` for unfitted composition + trace; `inline_media: false` keeps URL refs). Resolve expands recipes recursively (404 missing ref, 400 cycle/depth > 4, cap 64) without loading models and returns `{model, messages_payload, resolved_system_prompt, resolved_system_media, system_media_placement, resolved_params, resolved_presets, resolved_tags, system_segments, param_sources, shadowed, dropped}`; on `system_media_placement == "first_user"` (e.g. Gemma 4), prepend `resolved_system_media` to Turn 1 user content.
3. **Conversation Store (`/v1/conversations/{id}/generate`).** Server builds prompts, persists turns, and runs detached generations that **outlive client disconnect** (`GET` reports `generating`; stop via `DELETE .../generate`; one run per conversation = `409 generation_in_progress`).
4. **Anthropic SDK vs. raw HTTP (`httpx`/`fetch`).** Set `base_url` to origin (`http://localhost:8000`, no `/v1`) and pass `api_key` (or `auth_token` for Bearer). Tradeoffs: SDK forces `max_tokens`, needs `extra_body` for extensions, and drops `heylook_progress`/`message_stop.performance`; use raw HTTP for full cascade, telemetry, and cancel control.
</parameters>

<wire>
`/v1/messages` is the only inference route (`/v1/chat/completions` is 404; `references/openai_wire.md`).

Key differences from Anthropic's Messages API:

- **`max_tokens` is optional** (see `<parameters>`).
- **`thinking` takes a bool** or `{"type": "enabled"|"disabled", "budget_tokens": N}` (both optional; absent `budget_tokens` inherits model default and drops when thinking is off/unsupported; **`budget_tokens: 0` explicitly uncaps** any model default on MLX & GGUF; gate positive budgets on `thinking_budget`; 400 on MLX harmony; MLX budgets `>= 32` close cleanly on a boundary in the final 15% and hard-close after `budget_tokens + 1` tokens).
- **`reasoning_effort`** uses each model's own vocabulary (`engine.thinking.depth.{values,default,off,unknown}`). Never map generic scales; unoffered values or `thinking: false` + non-off depth under `off_rejects_depth` return pre-stream 400.
- **Engine-neutral Anthropic `tools` / `tool_choice`**: function tools (`{name, description, input_schema}`), `tool_choice` (`auto`, `any`, `none`, `{type: "tool", name}`), `tool_use` / `input_json_delta` / `stop_reason: "tool_use"`, and `tool_result` across MLX and GGUF (gate on `"tools"`, 400 if unsupported; no Anthropic server-side tools).
- **Do NOT use `response_format` (grammar-constrained decoding):** although the server still parses OpenAI-style `response_format` (`json_schema` / `json_object`), **we do not use grammar/outlines constrained decoding and do not plan to** (it masks logits, disables speculative drafting, and returns 400 on harmony, diffusion, and continuations). When an app needs structured output, specify the format in `system` or a composable text `addon` preset (with optional `tags`) and parse/validate client-side. *(Unrelated: `response_format: "pcm"` on `POST /v1/audio/speech` selects audio encoding, not grammar decoding.)*
- **Thinking blocks carry no `signature`** (and no `signature_delta`). Join only `text` blocks for answers (`thinking` echoes under both `thinking` and `text`).
- **`message_start.usage.input_tokens` is 0**; read usage from `message_delta`. Whole prompt = `input_tokens` + `cache_read_input_tokens`.
- **A trailing assistant message is continued**; a thinking-only trailing assistant turn resumes inside that thought.
- **Refused vs ignored fields**: `logprobs`, `top_logprobs`, `sampler`, `preset`, `preset_id` (use `POST /v1/presets/resolve`), `vision_tokens` (refused on `/v1/messages`; gated on `/v1/embeddings`), `steering` (removed `2.0.403`; TTS `prosody` unaffected), `show_special_tokens: true`, and misspellings `enable_thinking`, `max_new_tokens`, `system_prompt`, `chat_template_kwargs` return **422**. Other unknown fields are ignored.
- **System images & user video**: `system` accepts string or `text`+`image` blocks on `"system_media"` models (400 otherwise). User turns accept `{"type": "video", "source": {"type": "frames", "frames": [...], "fps": 2.0}}` (<= 64 frames) or `base64`/`url` clips (<= 64 MiB) on `"video"` MLX models (400 on GGUF/non-video/non-user).
- **Extensions & engine notes**: `min_p`, `repetition_penalty`, `repetition_context_size`, `presence_penalty`, `loop_contrast`, `layer_contrast` (passes through `<think>`), `seed` (`0..4294967294`, `422` outside; stateless per-request `mx.random.key` on MLX), `reasoning_effort`; streams add `heylook_progress` and `message_stop.performance` (incl. `decoding` and `2.0.458+` effective-settings receipt `sampling: {values, sources, dropped?}`). Penalties count generated-only tokens on MLX vs prompt+generated on GGUF; keep `repetition_penalty: 1.0` and `top_k: 0` with `min_p`. MLX `mtp` & `dflash` (`DFlash2`) draft with penalties, `budget_tokens`, and lossless block verification; `loop_contrast`/`layer_contrast`, logit bias, grammar-constrained `response_format`, and prompts past `draft_max_context` run undrafted. Guidance: `references/model_guidance.md`; detail: `references/wire_reference.md`.
</wire>

<caching>
Both engines reuse KV prefixes automatically across turns and requests (MLX via `b1_runner` zero-copy CoW `PrefixCacheStore` + per-image/video `VisionFeatureCache` or `BatchGenerator` APC; gguf via `llama-server` slot cache + `-cram`). Bounded post-activity MLX `MetalKeepAlive` (`engine.settings.metal_keep_alive`, default `120` s) keeps Metal residency warm across conversational pauses. Maximize hits by structuring prompts cleanly:

1. **Put shared instructions and pinned reference images in top-level `system` (exact boundary cached on text and vision)** — place stable images ahead of mutable text (or ahead of Turn 1 text on `"first_user"` hoisting, where MLX `b1_runner` adds a cross-chat APC checkpoint right after leading Turn-1 images) — or put static preamble ahead of variable input in `user_only` turns (coarse interior checkpoints).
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
| 409 | Conflict / not resident | Conversation busy (`generation_in_progress`), `/image-plan` or `/prompt` on unloaded model, unload while generating, preset `name` or `external_key` collision on create/update/sync, cancelled embedding/audio, or existing voice with `overwrite=false` |
| 422 | Malformed body | Refused/misspelt field, empty media payload, out-of-range value, extra field on strict `/v1/embeddings` or `/v1/audio/speech`, or invalid audio upload/voice/flags |
| 429 | Login rate limit | Too many failed `POST /login` attempts (10 per 60 s per peer) + `Retry-After` |
| 500 | Broken model or decode error | Load failure or gguf/audio worker error |
| 503 | Backpressure/OOM (retry), worker stall, unavailable runtime/feature, or bad key | `model_overloaded` + `Retry-After` (backoff), `/v1/embeddings` OOM (`Retry-After`), `/health` `{"status":"stalled"}`, unavailable audio runtime/unbound TTS, or `auth_misconfigured` (fail fast) |

503 `model_overloaded` is normal queue backpressure on a single-user server: retry with backoff on `Retry-After` (floor >= 1s), after checking `error.code != "auth_misconfigured"`. On a stream after headers flush (HTTP 200), late refusals arrive as `event: error` (`invalid_request_error` -> 400 path; `api_error` -> 500 path), ending `/v1/messages` streams immediately. Ignore `ping` and unrecognized events.
</status_codes>

<operations>
- **Cold loads are silent on the wire.** Startup loads nothing; loading finishes before HTTP headers flush (no `message_start`/`ping`). Use `POST /v1/models/{id}/load` (percent-encode `{id}`) for labellable loads (`?warm=true`, `&warm_vision=true` on VLMs); audio and `coreai-ane` embedding `/load` warms isolated workers without evicting the active LLM.
- **One LLM/MLX-embedding model is resident by default (LRU), and one GPU engine family at a time**: switching MLX <-> gguf evicts the other. Isolated `mlx-audio` and `coreai-ane` workers (ANE STT and ANE `EmbeddingGemma 2`, `engine.runtime.value == "coreai-ane"`) live in their own non-evicting pools and never touch the LLM LRU or FIFO gate. Batch GPU work by model.
- **Opt-in access gate + always-on guards.** `HEYLOOK_API_KEY` or mode-`0600` `<HOME>/.heylook/api_key` (`$HEYLOOK_API_KEY_FILE`, never in `heylook.toml`; `heylookllm key [status|create|clear]`, `--rotate`) gates every route, asset, and stream with zero IP exemptions (only `/health` and `/login` assets exempt) via `x-api-key`, `Authorization: Bearer`, or `/login` cookie (`heylook_session`, 429 limit, `POST /logout`). Always-on: `CSP: frame-ancestors 'self'`, `nosniff`, `Referrer-Policy: same-origin` (no CORS; `X-Accel-Buffering: no`; `UVICORN_TIMEOUT_KEEP_ALIVE = 130` s), `Host` check (`allowed_hosts`), media SSRF/size/deadline caps (images <= 25 MiB, videos <= 64 MiB, refuses LAN/loopback/Tailscale `100.64.0.0/10` — send tailnet media inline/base64), and `403 csrf_rejected` on cross/same-site or mismatched-`Origin` writes. `HEYLOOK_ADMIN_TOKEN` is headless-only. Detail: `references/wire_reference.md`.
- **Send a fresh `X-Request-ID` per request** (UUID matches `[A-Za-z0-9._:-]{1,128}`). Reused ids cancel every request sharing them! Track it for `DELETE /v1/requests/{request_id}` (covers `/v1/messages`, `/v1/cache/warm`, `/v1/embeddings` including `coreai-ane`, `/v1/audio/transcriptions` including ANE, and `/v1/audio/speech`; essential for non-streaming calls since hanging up does not stop them; cancelled `/v1/messages` runs return `stop_reason: "max_tokens"`).
- **End thinking early with the same id**: `POST /v1/requests/{request_id}/reasoning-end` closes the open `thinking` block at the next token and continues to the reply (`200` = signalled, not yet closed). Use `DELETE`/`POST` under `/v1/conversations/{id}/generate` for conversation runs.
- **Telemetry is always on and optional per field.** Null-check `performance` (absent in streams vs `null` non-streaming) and every sub-field. Throughput denominator is `generation_duration_ms` (excludes queue wait and load); TTFT is never returned (time the first delta yourself).
</operations>

<references>
| File | Holds | Load when |
|---|---|---|
| `references/wire_reference.md` | Every `/v1/messages` field, block, cascade, caching, stream event, error, Access gate, and `/v1/models` `engine` row | Writing or debugging a request |
| `references/model_guidance.md` | Per-family thinking/CoT budgets, samplers, TTS prosody & latency (Gemma 4, Qwen4, Muse-Glimmer, looped, TTS/ANE) | Tuning a model family or CoT latency |
| `references/older_servers.md` | Version boundaries by topic | Target server predates `metadata.verified_against` |
| `references/openai_wire.md` | Porting off removed `/v1/chat/completions` | Migrating an OpenAI-SDK client |
| `references/embeddings.md` | `POST /v1/embeddings`: multimodal inputs, `limits`, capability-gated `vision_tokens`, `video_windows` & `audio_windows`, OOM `503` | Computing embeddings |
| `references/audio.md` | `/v1/audio/transcriptions` (MLX + CoreAI ANE + `acoustics`), streaming PCM16 `/v1/audio/speech`, `/v1/audio/voices` | Wiring STT, streaming TTS, or named voices |
| `references/routes.md` | Surface comparison matrix, `/health` & `/login`, conversation store, presets, and admin routes | Using presets, conversation store, or admin endpoints |
| `references/gemini_migration.md` | Field mapping and structural mismatches vs Gemini `generateContent` | Adding heylook beside Gemini |
| `references/client_recipes.md` | Auth-ready streaming clients, Anthropic SDK setup, preset expansion, embeddings batching, image resize | Writing client code |
| `scripts/probe.py` | Capability matrix from a live server (`<HOME>/.gemini/config/plugins/heylook-provider/skills/heylook-provider/scripts/probe.py` when installed globally) | Discovery |

Authoritative beyond all of these: the running server's `/openapi.json`, then `docs/api_integration.md` in `heylookitsanllm`.
</references>
