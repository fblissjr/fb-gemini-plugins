---
name: heylook-provider
description: Wire an app to heylook (heylookitsanllm), a local Apple Silicon multimodal LLM, embedding, and audio server (MLX, gguf, CoreAI ANE) via /v1/messages, /v1/presets, /v1/cache/warm, /v1/embeddings, and /v1/audio/*. Use for runtime discovery, capability gating, samplers, thinking, caching, SSE, auth, errors, embeddings, or STT/TTS. Not for hosted Gemini APIs or working inside heylook.
metadata:
  verified_against: "heylookitsanllm 2.0.590"
---

# heylook as an inference provider

Local Apple Silicon inference server: MLX (native pure-MLX `models/` + `_primitives/` `b1_runner`; zero `mlx-vlm` from `2.0.527+`), gguf (`llama-server`), and non-evicting sidecars (`mlx-audio` STT/TTS; `coreai-ane` ANE speech & `EmbeddingGemma 2`). Default base: `http://localhost:8000`.

`<plugin-root>` is `<HOME>/.gemini/config/plugins/heylook-provider` (installed) or `skills/heylook-provider` (repo checkout). Behaviour reflects `metadata.verified_against`; check `server_version` on `/v1/capabilities`.

<done>
- Model ids resolved at runtime, never literal, and always sent. → `<discovery>`
- Features gated on `capabilities` and `engine`, plus 400 / in-band `invalid_request_error` / silent gguf handling. → `<discovery>`
- Unset sampler fields omitted for cascade defaults (`budget_tokens: 0` uncaps); presets synced/resolved via `/v1/presets/{sync,resolve}`; conversation store kept distinct from `/v1/messages`. → `<parameters>`
- Prompt caching kept warm via top-level `system` (+ `system_media`), replayed `thinking`, stable `reasoning_effort`, prefix-scoped media caching, and optional `POST /v1/cache/warm`. → `<caching>`
- Images downscaled client-side (snapped to `engine.vision.patch_align_px`) before sending. → `<image_resize>`
- `401`, `403` (Host vs `csrf_rejected`), and `503` (`model_overloaded` backoff vs `auth_misconfigured` fail-fast) handled distinctly; in-band `error` ends streams immediately. → `<status_codes>`
- Optional access key, always-on `Origin`/`Sec-Fetch-Site` guards, fresh per-request `X-Request-ID`, and `DELETE` on non-streaming cancel. → `<operations>`
- Telemetry null-checked; throughput denominator is `generation_duration_ms`. → `<operations>`
</done>

<discovery>
Model ids are **install-local** (override-only registry; no default model). Query the live server before writing client code; if down, ask the user to start it:

```bash
curl -s localhost:8000/v1/models        # add -H "x-api-key: $HEYLOOK_API_KEY" when gated
curl -s localhost:8000/v1/capabilities
python3 "<plugin-root>/skills/heylook-provider/scripts/probe.py" --base http://localhost:8000 --need vision
```

`probe.py` checks `--api-key`, `HEYLOOK_API_KEY`, or mode-`0600` `<HOME>/.heylook/api_key` (`$HEYLOOK_API_KEY_FILE`). Exits `0` matched, `2` unmet need, `1` unreadable (`401`/`403`/`503 auth_misconfigured`).

**Gate on `capabilities`, not `modalities`.** Filter chat selectors on `chat`; embeddings advertise `embedding` (`references/embeddings.md`) and audio advertises `stt`/`tts` (`references/audio.md`) with **no `chat`** (400 on `/v1/messages`). MLX chat models strip audio towers at load (audio blocks = 400; gguf serves them with a projector). Gate tools on `"tools"`, system images on `"system_media"`, video bursts/clips on `"video"`.

Read finer controls from `engine` (`{value, provenance, source}` facts at `.value`; `thinking`, `vision`, `embedding`, `audio` are plain objects; full schema in `references/auth_and_discovery.md`):
- `runtime.value` (`mlx`, `llama.cpp`, `mlx-audio`, `coreai-ane`), `context.length.value`, `settings.metal_keep_alive` (default `120` s), `health_warnings`, `template.{prefix_stable,caps}`.
- `thinking` (`switch`, `depth.{values,aliases,default,off,changes_prefix,unknown}`, `budget`), `vision` (`supports_system_media`, `supports_video`, `patch_align_px`, `min_pixels`, `max_pixels`, `native_grid_px`, `temporal_patch_size`, `max_soft_tokens`, `supported_soft_tokens`).
- `decoding` (`mode`, `request_fields`, `continue_final_message`, `min_branch_batch_size`, MLX `runner: "b1_runner"`), `cache` (`reuse_mode`, `image_reuse`, `memory_budget_bytes`, `vision_cache_budget_bytes`, `warm_open_user_turn`).
- `embedding` (`modalities`, `dimensions`, `prompts`, `video_windows`, `audio_windows`, `vision_tokens`, `limits`, `compute: "ane"`), `audio` (`kind`, `architecture`, `compute: "ane"`, `sample_rate`, voices, `supports_prosody`, `prosody_axes`, `limits`).

Handle refusals anyway (MLX refuses non-user images except `system_media` and non-user/non-video video; `heylook.toml` `capabilities` overrides are verbatim; gguf forwards to `llama-server` and can silently return 200 ignoring media). `GET /openapi.json` outranks all prose.
</discovery>

<parameters>
| Surface | System prompt | Sampler & thinking keys | History / media ownership |
|---|---|---|---|
| **Direct `POST /v1/messages`** | Top-level `system` string or `TextBlock\|ImageBlock` list (`system_prompt` = 422) | `thinking` (bool or `{type, budget_tokens}`), `reasoning_effort`, `max_tokens` | Client owns turns & media; stateless |
| **Presets `/v1/presets` -> `/v1/messages`** | `system_prompt` (`replace\|prepend\|append`), `system_media`, `composition` -> `system` (or Turn 1 on `"first_user"`) | `POST /v1/presets/resolve` (or `GET .../resolve?model=`) returns filtered `messages_payload` without loading | Stateless `/v1/messages` (`preset`/`preset_id`/`sampler` = 422); `POST /v1/presets/sync` (`external_key`, `auto_update`) |
| **Conversation Store `/v1/conversations`** | `system_prompt` + `system_media` (auto-hoisted to Turn 1 without native `system_media`) | Store names (`enable_thinking`, `thinking_budget_tokens`): `params` 422-validated; `overrides` drops bad keys | SQLite WAL + `/media/{id}` (`Range`) & `/system-media/{id}` + detached runs (`409 generation_in_progress`) |

- **4-layer sampler cascade (omit unset fields):** `GLOBAL_SAMPLER_FLOOR` (`temp: 1.0`, `top_p: 0.95`, `max_tokens: 16384`, penalties/top_k off) -> vendor metadata -> `model.heylook.toml` / `heylook.toml` (`thinking_budget_tokens >= 1`, `repetition_context_size >= 1`; `seed`/`system_prompt` forbidden) -> request. Read `sampler_defaults`/`sampler_sources` on `/v1/models`.
- **Anthropic SDK vs raw HTTP:** Set `base_url` to origin (no `/v1`), pass `api_key`. SDK forces `max_tokens`, needs `extra_body` for extensions, and drops `heylook_progress`/`message_stop.performance`; prefer raw HTTP.
</parameters>

<wire>
Main route: `POST /v1/messages` (plus `POST /v1/messages/branches`; `/v1/chat/completions` is 404). Key deltas from Anthropic:
- **`max_tokens` optional.**
- **`thinking`:** bool or `{"type", "budget_tokens": N, "prefix": "..."}` (`budget_tokens: 0` uncaps; Muse channel-hop supported `2.0.553+`; 400 on MLX harmony; MLX `>= 32` closes in final 15%). `prefix` (`<= 4096` chars): `422` if `disabled`, `400` on non-thinking, continuations, warm open-turn, or a `reasoning_effort` that turns thinking off (`2.0.565+`). Also `preserve_thinking` and MLX `thinking_loop_guard` (`"off"|"standard"|"strict"`).
- **`reasoning_effort`:** use only `engine.thinking.depth.{values,default,off,unknown}`; never map generic scales (`400` on unoffered values or `thinking: false` + non-off under `off_rejects_depth`).
- **Branches (`POST /v1/messages/branches`, `2.0.556+`):** prefill once on `"shared_prefix_batch"` MLX models, decode `2..8` arms (`BranchArmParams`, `extra="forbid"`; GGUF/`layer_contrast > 0` -> `400`). Streams tag `branch_index`, ending with `event: branches_stop`.
- **Tools:** Anthropic function `tools`/`tool_choice`, `tool_use`/`input_json_delta`/`stop_reason: "tool_use"`, `tool_result` across MLX and GGUF (gate on `"tools"`, 400 if unsupported; no server-side tools).
- **`response_format` removed (`422`):** no grammar decoding on `/v1/messages` (TTS `response_format: "pcm"|"wav"` unaffected).
- **Thinking blocks:** no `signature`/`signature_delta`; join only `text` blocks.
- **Usage & continuation:** `message_start.usage.input_tokens` is `0`; read `message_delta` (prompt = `input_tokens + cache_read_input_tokens`). Trailing assistant message is continued (thinking-only resumes thought).
- **Refused (`422`) vs ignored:** `logprobs`, `top_logprobs`, `sampler`, `preset`, `preset_id`, `vision_tokens` (embeddings only), `steering`, `response_format` (TTS unaffected), `loop_contrast` (retired `2.0.551`; use `layer_contrast`; ignored only in `2.0.563`–`2.0.564`), `show_special_tokens: true`, and misspellings (`enable_thinking`, `max_new_tokens`, `system_prompt`, `chat_template_kwargs`) return `422`. Other unknown fields are ignored.
- **System images & video:** `system` accepts `text`+`image` on `"system_media"` models. User turns accept `video` (`frames` <= 64 or `base64`/`url` <= 64 MiB) on `"video"` MLX models (400 on GGUF/non-video/non-user).
- **Extensions:** `min_p`, `top_n_sigma`, `xtc_probability`/`xtc_threshold` (MLX reply-only `SS_XTC`; GGUF coin-flip), `repetition_penalty`, `repetition_context_size`, `presence_penalty`, `layer_contrast` (4 native MLX families), `seed` (`0..4294967294`), `cache_prompt: false`. Detail: `references/wire_reference.md`, `references/model_guidance.md`.
</wire>

<caching>
Both engines reuse KV prefixes (`b1_runner` CoW `PrefixCacheStore` + `VisionFeatureCache`; gguf slot cache + `-cram`). `MetalKeepAlive` defaults to `120` s.
1. Put shared instructions/media in top-level `system` (or leading Turn-1 images on `"first_user"`).
2. Replay assistant `thinking` blocks; keep `reasoning_effort` steady when `changes_prefix` is true.
3. Prefix-scoped multimodal caching salts prefix length `m` only by media ending `<= m`; `cache_prompt: false` leaves cached entries alone on MLX only (on gguf it still replaces the live prompt).
4. Pre-warm via `POST /v1/cache/warm` (`messages: []`, or trailing user media + `open_final_user_turn: true` to overlap Metal prefill with ANE STT). Leave `thinking.prefix` off both shapes (`400`). Cancel via `DELETE /v1/requests/{id}`.
5. Verify via `engine.template.prefix_stable.value`, `usage.cache_read_input_tokens`, and `performance.cache`.
</caching>

<image_resize>
**Detail per image (`2.0.586+`):** `max_tokens` beside `source` on an `image` block (`16..16384`). Gemma 4 snaps down to `engine.vision.supported_soft_tokens` (`[70, 140, 280, 560, 1120]`) and always fills that step, so client-side shrinking saves nothing there; other MLX models shrink to fit; gguf ignores it. Omitted = Auto (`engine.vision.max_soft_tokens`, set by checkpoint or `image_max_tokens`). **`max_soft_tokens` is only the Auto default, never a ceiling** — build pickers from `supported_soft_tokens` so `1120` (dense OCR/small print/UI) stays selectable even when Auto is `280` or `560`. Keep `max_tokens` steady per image across turns (cache); pass `budgets` to `/image-plan`. Older servers ignore it silently.

Otherwise resize client-side (longest edge ~2048px, JPEG ~0.85, PNG as PNG, EXIF applied). Snap to `engine.vision.patch_align_px` (`32` Qwen4, `48` Gemma 4, `28` Mistral 5) and `>= min_pixels` for MLX zero-resample. Raw `base64` (no `data:` prefix) or `http(s)` URLs only (MLX refuses local paths). Use `POST /v1/models/{id}/image-plan` (optional `max_tokens` `16..16384`) for exact resident token cost or static unloaded estimates (`estimated: true`; `400` text-only, `409` missing geometry).
</image_resize>

<status_codes>
| Code | Meaning | Action |
|---|---|---|
| 400 | Bad model/input | Missing/unknown id or capability/depth/media refusal (detail lists ids/reason) |
| 401 | Auth required | `error.code = "auth_required"` (`x-api-key`, `Bearer`, session cookie, or `X-Heylook-Admin-Token`) |
| 403 | Host / CSRF | Unknown `Host` (`allowed_hosts`) or bad `Origin`/`Sec-Fetch-Site` (`csrf_rejected`) |
| 409 | Conflict / unloaded | `generation_in_progress`, `/prompt` unloaded, `/image-plan` missing geometry, preset/voice collision, cancelled job |
| 422 | Validation error | Refused/misspelled field, out-of-range bound, empty media, extra field on strict routes |
| 429 | Auth rate limit | Per-peer `/login` or bad API-key throttle + `Retry-After` |
| 500 | Load / decode failure | Broken model or worker error |
| 503 | Backpressure / OOM / stall / bad key | `model_overloaded` + `Retry-After` (backoff) vs Metal OOM (`{"detail": "..."}`, no `Retry-After`, `2.0.590+`) vs `/health` `stalled` vs `auth_misconfigured` (fail fast) |

Late stream refusals arrive as `event: error` (`invalid_request_error` / `overloaded_error` / `api_error`) and end the stream immediately. Ignore `ping` and unknown events.
</status_codes>

<operations>
- **Cold loads are silent** (no SSE headers until ready). Pre-load with `POST /v1/models/{id}/load[?warm=true&warm_vision=true]`.
- **Residency:** One GPU engine family at a time (MLX <-> gguf evicts). Isolated `mlx-audio` and `coreai-ane` workers never evict the LLM or touch the GPU FIFO gate.
- **Access gate & guards:** `HEYLOOK_API_KEY` or mode-`0600` `<HOME>/.heylook/api_key` (`heylookllm key [status|create|clear]`) gates all routes except `/health` and `/login` assets (zero IP exemptions). Always-on: unified `_CSP_APP` (self-hosted `/docs`; `/redoc` removed), `nosniff`, no CORS, `allowed_hosts`, top-level `trusted_proxies`, SSRF/size caps (`25 MiB` img / `64 MiB` video, blocks `100.64.0.0/10`), `ClientWriteStallMiddleware` (`60s`), `csrf_rejected`. `HEYLOOK_ADMIN_TOKEN` is headless-only.
- **Per-request `X-Request-ID`** (`[A-Za-z0-9._:-]{1,128}`): reused ids cancel every sharing request! Track it for `DELETE /v1/requests/{id}` (essential for non-streaming; cancelled returns `stop_reason: "max_tokens"`) and `POST /v1/requests/{id}/reasoning-end` (`200` = signalled, not yet closed). Conversation runs use `/v1/conversations/{id}/generate`.
- **Telemetry:** Null-check `performance` and sub-fields; throughput denominator is `generation_duration_ms`; TTFT is never returned (time first delta yourself).
</operations>

<references>
| File | Holds |
|---|---|
| `references/wire_reference.md` | `/v1/messages` request body, content blocks, caching, streaming, telemetry |
| `references/auth_and_discovery.md` | HTTP errors, Access gate & browser guards, `X-Request-ID`/cancelling, `/v1/models` `engine` schema, `image-plan` |
| `references/model_guidance.md` | Per-family thinking/CoT budgets, samplers, TTS prosody & latency |
| `references/embeddings.md` | `POST /v1/embeddings` multimodal inputs, limits, `vision_tokens`, `video_windows`/`audio_windows`, OOM `503` |
| `references/audio.md` | `/v1/audio/transcriptions` (MLX/ANE + `acoustics`), streaming PCM16 `/v1/audio/speech`, `/v1/audio/voices` |
| `references/routes.md` | Surface matrix, residency pools, `/health` & `/login`, conversation store, presets, admin |
| `references/gemini_migration.md` | Field mapping & mismatches vs Gemini `generateContent` |
| `references/client_recipes.md` | Auth-ready streaming clients, Anthropic SDK, presets, embeddings batching, image resize |
| `scripts/probe.py` | Live server capability matrix probe |

Authoritative beyond all of these: live `/openapi.json`, then `docs/api_integration.md` and `docs/api_contract.md` in `heylookitsanllm`.
</references>
