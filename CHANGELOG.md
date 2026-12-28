# Changelog

<!-- path-privacy: skip-file -->

All notable changes to `fb-gemini-plugins` are documented in this file.

## [0.43.22] - 2026-12-28

### Changed

- **`heylook-provider` (`v0.30.24` -> `v0.30.25`, verified against `heylookitsanllm 2.0.590`)**:
  - **Metal OOM error contract (`SKILL.md`, `references/{wire_reference,auth_and_discovery,client_recipes}.md`, `README.md`, `tests/test_recipes.py`):** documented non-streaming HTTP `503` (`{"detail": "..."}`, no `Retry-After`) and streaming SSE `event: error` with `error.type: "overloaded_error"`; updated `Overloaded`, `_http_error`, and `stream_message` recipes and added unit tests covering plain-`503` OOM and `overloaded_error` vs `api_error` / `invalid_request_error`.
  - **Off-depth cascade override (`references/wire_reference.md`):** noted that omitting `thinking` while passing a `reasoning_effort` in `engine.thinking.depth.off` resolves `enable_thinking: false` (`sources.enable_thinking = "request"`) and drops thinking-only model defaults (`2.0.590+`).
  - **Qwen 4 `kv_bits` & `Muse-Glimmer 1.5` video (`references/{auth_and_discovery,routes,model_guidance}.md`):** documented `MLXModelConfig.kv_bits` (`4 | 8`, reload-required, `QSAQuantizedKVCache` with truthful `observed` `value: null` skip reporting) and `Muse-Glimmer 1.5` native user-turn `"video"` support (`video_compression_ratio > 1`).
  - **Retired `pipeline_*` references (`references/{wire_reference,auth_and_discovery,routes,model_guidance}.md`):** removed `engine.decoding.pipeline`, `draft_blocked: "pipeline_parallel"`, and `file_only` `pipeline_peers` after single-workstation cleanup.

## [0.43.21] - 2026-12-25

### Fixed

- **`heylook-provider` (`v0.30.23` -> `v0.30.24`, verified against `heylookitsanllm 2.0.587`)**:
  - **Gemma 4 vision token budgets (`SKILL.md`, `references/{model_guidance,wire_reference,auth_and_discovery,client_recipes}.md`, `tests/test_recipes.py`):** aligned Gemma 4 tier guidance with Google's official `[70, 140, 280, 560, 1120]` budgets (removing the note that steered clients away from `1120` for dense OCR/small print/charts/UI), clarified that `MLXModelConfig.image_max_tokens` / `engine.vision.max_soft_tokens` is only the model's Auto default — never a ceiling on per-image `max_tokens` — and added the tested `image_detail_options(row)` helper so client pickers read `engine.vision.supported_soft_tokens` and keep `1120` selectable even when Auto is `280` or `560`.

## [0.43.20] - 2026-12-22

### Added

- **`heylook-provider` (`v0.30.22` -> `v0.30.23`, verified against `heylookitsanllm 2.0.586`)**:
  - `max_tokens` on an `image` block (`SKILL.md`, `references/{wire_reference,model_guidance,client_recipes}.md`, `README.md`): one picture's own vision-token budget (`2.0.586+`). On Gemma 4 it picks the tier; shrinking the picture client-side never lowered the cost there.
  - `budgets` on `POST /v1/models/{id}/image-plan` (`references/{routes,auth_and_discovery,client_recipes}.md`): the cost of images that carry one.
  - `background: true` on `POST /v1/cache/warm` (`references/{routes,client_recipes}.md`, `2.0.582+`).

## [0.43.19] - 2026-12-21

### Fixed

- **`heylook-provider` (`v0.30.21` -> `v0.30.22`, verified against `heylookitsanllm 2.0.575`)**: corrects three statements that client apps could copy into bugs. The server's behaviour on them did not change.
  - `POST /v1/cache/clear` (`references/routes.md`): the busy `503` carries `error.code: "model_overloaded"` + `Retry-After`. `MODEL_BUSY` is the server's internal marker and is not the wire code.
  - `thinking.prefix` on `POST /v1/cache/warm` (`SKILL.md`, `references/{routes,wire_reference,client_recipes}.md`): `400` unless `messages` ends with a `user` turn, so a system-only warm (`messages: []`) must leave it off. Only the `open_final_user_turn: true` refusal was documented.
  - `cache_prompt: false` (`SKILL.md`, `README.md`, `references/wire_reference.md`): leaves cached entries alone on MLX only. On gguf the request still takes the single slot, replaces the live prompt, and can discard a saved one.
  - `engine.health_warnings` (`references/auth_and_discovery.md`): no longer called metadata-only (`2.0.574` also reads a few embedding scales on 4-bit Gemma 4 builds).

## [0.43.18] - 2026-12-21

### Changed

- **`heylook-provider` (`v0.30.20` -> `v0.30.21`, verified against `heylookitsanllm 2.0.573`)**:
  - `POST /v1/cache/clear` (`references/routes.md`): waits briefly (`CLEAR_CACHE_WAIT_S`) and answers `503 MODEL_BUSY` while a model is generating or stays busy (`2.0.570+`) instead of `200 {"deleted_count": 0}`.
  - `GET /v1/admin/models/{id}/chat-template` (`references/routes.md`, `references/wire_reference.md`): now reports `replay_stable` and `replay_note` (`2.0.573+`) verifying exact thinking replay for `preserve_thinking: true`.
  - MLX `presence_penalty` & `thinking_loop_guard` (`references/wire_reference.md`): documented `repetition_context_size` (`64`-token default window on MLX, `2.0.566+`) and `thinking_loop_guard` cycle-span checks (`2.0.572+`).
  - Bundled presets table (`references/model_guidance.md`): added `loop_guard: standard` to `ideation-brainstorm` and clarified MLX vs GGUF XTC behavior on `creative-storyteller-capped`.

## [0.43.17] - 2026-12-21

### Fixed

- **`heylook-provider` (`v0.30.19` -> `v0.30.20`, verified against `heylookitsanllm 2.0.565`)**:
  - `loop_contrast` answers `422` again (retired `2.0.551`, ignored only in `2.0.563`–`2.0.564`; use `layer_contrast` instead): restored to the refused list in [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md) (fixing the broken table before `chat_template_kwargs` and `stream_options`), [`references/auth_and_discovery.md`](skills/heylook-provider/skills/heylook-provider/references/auth_and_discovery.md), and [`references/model_guidance.md`](skills/heylook-provider/skills/heylook-provider/references/model_guidance.md).
  - `thinking.prefix` (`SKILL.md`, `references/wire_reference.md`): added `400` refusal when a `reasoning_effort` turns the model's thinking off (`2.0.565+`; shared check across both engines) and noted sending the same `thinking.prefix` to `/v1/cache/warm` to warm a prefixed request.
  - Conversation generate & presets resolve ([`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md)): a stored `thinking_prefix` is also omitted when the model's default depth is an off value (`heylook.toml` `reasoning_effort`, else the template's default); when sent, the conversation stream opens the reply's thinking with it and the saved row's `thinking` starts with it (`/v1/messages` still does not repeat a prefix); preset resolve drops with `thinking is disabled` for switch-off and with a depth reason for an off depth (preset or model default).

## [0.43.16] - 2026-12-21

### Fixed

- **`heylook-provider` (`v0.30.18` -> `v0.30.19`, verified against `heylookitsanllm 2.0.564`)**: `2.0.559`–`2.0.562` changed no `/v1` behaviour (model importer, frontend, docs).
  - `loop_contrast` is ignored like any unknown field since `heylookitsanllm 2.0.563`, no longer a `422`: moved out of the refused lists in [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md) and [`references/wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), corrected in [`references/model_guidance.md`](skills/heylook-provider/skills/heylook-provider/references/model_guidance.md), and dropped from the preset-resolve capability filter in [`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md).
  - `thinking_prefix` (`2.0.564`): presets and conversations store the thinking opener; `/v1/presets/resolve` emits it as `messages_payload.thinking.prefix` (dropped with `thinking is disabled` when thinking resolves off), and the conversation generate route sends it only on a fresh reply that thinks. The stream does not repeat the prefix.

## [0.43.15] - 2026-12-20

### Changed

- **`heylook-provider` (`v0.30.17` -> `v0.30.18`, verified against `heylookitsanllm 2.0.558`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), [`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), [`references/model_guidance.md`](skills/heylook-provider/skills/heylook-provider/references/model_guidance.md), [`references/client_recipes.md`](skills/heylook-provider/skills/heylook-provider/references/client_recipes.md), [`references/gemini_migration.md`](skills/heylook-provider/skills/heylook-provider/references/gemini_migration.md), [`README.md`](skills/heylook-provider/README.md), and [`tests/test_recipes.py`](skills/heylook-provider/tests/test_recipes.py) for `heylookitsanllm 2.0.533`–`2.0.558` (`2.0.558` is frontend unification, JS splits, and internal cache/parity hardening with no `/v1/*` wire changes):
    - Added `POST /v1/messages/branches` (`2..8` lockstep arms, `BranchArmParams`, `branch_index` SSE multiplexing + `branches_stop`), `"shared_prefix_batch"`, `engine.decoding.min_branch_batch_size` (`2`), `HEYLOOK_SHARED_PREFIX_SDPA=0` (`ForkedPrefixKVCache` + 2-kernel Metal cascade), and `build_branches_body` / `stream_branches` client recipes with unit tests.
    - Documented `top_n_sigma`, `xtc_probability`/`xtc_threshold` (MLX deterministic reply-only `SS_XTC` vs GGUF coin-flip), `thinking.prefix` (`<= 4096` chars), `preserve_thinking`, `loop_contrast` retired (`422`), `layer_contrast` across 4 native MLX families (Muse `output_multiplier` fix), and Muse channel-hop `thinking.budget_tokens` + `thinking_loop_guard`.
    - Documented `engine.vision.supported_soft_tokens` (`[70, 140, 280, 560, 1120]` on Gemma 4), `MLXModelConfig.image_max_tokens`, Muse/Mistral zero-resample sizing, `presets.description` (`v9`), `/v1/presets/schema` structured `help` (`VALID_HELP_BADGES`), the new 12-preset `Knobs` catalog, `17` bundled chat-template variants, and modularized `docs/api_contract/*.md` + `docs/api_integration/*.md` docs.

## [0.43.14] - 2026-12-19

### Changed

- **`heylook-provider` (`v0.30.16` -> `v0.30.17`, verified against `heylookitsanllm 2.0.532`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), [`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), and [`references/client_recipes.md`](skills/heylook-provider/skills/heylook-provider/references/client_recipes.md) for `heylookitsanllm 2.0.532`: unified `_CSP_APP` across every route including self-hosted `/docs` (no CSP path exemptions; `/redoc` removed), documented the narrowing effect of setting top-level `trusted_proxies`, and cited `LOGIN_RATE_LIMIT_MAX_FAILURES` / `API_KEY_RATE_LIMIT_MAX_FAILURES` instead of raw throttle numbers.

## [0.43.13] - 2026-12-19

### Changed

- **`heylook-provider` (`v0.30.15` -> `v0.30.16`, verified against `heylookitsanllm 2.0.531`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), [`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), [`references/model_guidance.md`](skills/heylook-provider/skills/heylook-provider/references/model_guidance.md), [`references/client_recipes.md`](skills/heylook-provider/skills/heylook-provider/references/client_recipes.md), [`references/gemini_migration.md`](skills/heylook-provider/skills/heylook-provider/references/gemini_migration.md), [`README.md`](skills/heylook-provider/README.md), and tests for `heylookitsanllm 2.0.495`–`2.0.531`:
    - Standardized MLX `engine.runtime.value` on `"mlx"` (post-`mlx-vlm` exit in `2.0.527`, retiring text diffusion and documenting native `tool_parsers/`).
    - Documented per-request `cache_prompt: false` cache bypass (`2.0.498+`), unload-safe static-geometry `POST /v1/models/{id}/image-plan` (`estimated: true`, `400` text-only, `409` only when static geometry is absent, `2.0.528+`/`2.0.530+`), additive `performance.{cache,speculative}` and `ModelMetrics` cache-occupancy fields (`2.0.510+`), `engine.health_warnings`, `draft_blocked: "pipeline_parallel"`, `APC_CHECKPOINT_ENTRIES = 64`, and `ClientWriteStallMiddleware` (`60s` stalled-reader abort, `2.0.522+`).
    - Corrected `[settings].trusted_proxies` to top-level `trusted_proxies` in `heylook.toml` (plus distinct `429` throttling thresholds: `10/60s` on `POST /login` vs. `20/60s` on invalid `x-api-key`/`Bearer`).
    - Updated `model_guidance.md` for native pure-MLX `Gemma 4` (`dspark`), `Muse-Glimmer 1.5` (depth-only `reasoning_effort`, bidirectional SWA `DFlash2` `bs=8`), and `Mistral 5` (Pixtral `patch_align_px = 28`, Tekken v15 `[THINK]`, bundled MTP).

## [0.43.12] - 2026-12-15

### Changed

- **`heylook-provider` (`v0.30.12` -> `v0.30.13`, verified against `heylookitsanllm 2.0.469`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), [`references/gemini_migration.md`](skills/heylook-provider/skills/heylook-provider/references/gemini_migration.md), and [`references/model_guidance.md`](skills/heylook-provider/skills/heylook-provider/references/model_guidance.md) for `heylookitsanllm 2.0.469`: grammar-constrained `response_format` was removed from `/v1/messages` and now returns `422` (specify structure in `system` / composable text `addon` presets or use Anthropic `tools`; `/v1/audio/speech` `response_format` is unaffected).
  - Removed obsolete legacy reference files `references/older_servers.md` (−545 lines) and `references/openai_wire.md` (−124 lines), bringing `SKILL.md` cleanly under Antigravity's `24,000`-byte `--strict` cap.

## [0.43.11] - 2026-12-15

### Changed

- **`heylook-provider` (`v0.30.11` -> `v0.30.12`, verified against `heylookitsanllm 2.0.464`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), [`references/wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), and [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md) for `heylookitsanllm 2.0.459`–`2.0.464`: documented server-first `GET /v1/presets/export` (single JSON w/ base64-inlined `system_media`, single MD, or flat ZIP) and `POST /v1/presets/import` (`dry_run` / `overwrite`), slash-containing `external_key` support on `PUT`/`DELETE /v1/presets/{id}` (`2.0.459+`), canonical `performance.sampling.dropped[].reason` enum values (`"thinking_disabled" | "unsupported_depth" | "unsupported_capability"`), and the `< 2.0.460` compatibility boundary.

## [0.43.10] - 2026-12-15

### Changed

- **`heylook-provider` (`v0.30.9` -> `v0.30.11`, verified against `heylookitsanllm 2.0.458`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), [`references/wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), [`references/client_recipes.md`](skills/heylook-provider/skills/heylook-provider/references/client_recipes.md), [`references/gemini_migration.md`](skills/heylook-provider/skills/heylook-provider/references/gemini_migration.md), and [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md):
    - Synced to `heylookitsanllm 2.0.458`: `GET /v1/presets/schema`, optional `model` + resolution trace (`system_segments`, `param_sources`, `shadowed`, `resolved_tags`) on `/v1/presets/resolve`, `presets.tags` / `channels` / `media` kind, wire `kind: "lens"` -> `"addon"` (`2.0.456`), and per-turn `performance.sampling` (`{values, sources, dropped?}`) effective-settings receipt on `/v1/messages` (`2.0.458`).
    - Made explicit in `SKILL.md`, `references/wire_reference.md`, and `references/gemini_migration.md` that our apps do **not** use grammar-constrained decoding (`response_format` `json_schema`/`json_object`) and do not plan to — use prompt instructions / text `addon` presets + client-side validation instead.

## [0.43.9] - 2026-12-14

### Changed

- **`heylook-provider` (`v0.30.8` -> `v0.30.9`, verified against `heylookitsanllm 2.0.438`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), [`references/client_recipes.md`](skills/heylook-provider/skills/heylook-provider/references/client_recipes.md), [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md), and [`tests/test_recipes.py`](skills/heylook-provider/tests/test_recipes.py) for `2.0.433`–`2.0.438`:
    - Documented server-derived preset `kind` (`base`/`lens`/`sampler`/`bundle`/`recipe`) and `namespace` (prefix before `:` or `/`, `null` for personal; `GET /v1/presets?kind=&namespace=`), recursive recipe `composition` stacks (`404` missing ref, `400` cycle/depth > 4, cap 64), `inline_media`, `resolved_system_prompt`/`resolved_system_media`/`resolved_params` on `/v1/presets/resolve`, and `conversations.applied_preset_ids`.
    - Documented universal `system_media` `first_user` hoisting (`2.0.438+`): `system_media_placement: "native" | "first_user" | "dropped" | null` on `/v1/presets/resolve`, automatic Turn-1 hoisting on `/v1/conversations/{id}/generate` with cross-chat MLX APC prefix checkpointing, and a `hoist_system_media_to_first_user()` client helper in `client_recipes.md`.
    - Added `Before 2.0.429`, `Before 2.0.433`, and `Before 2.0.438` compatibility boundaries to `references/older_servers.md`.

## [0.43.8] - 2026-12-14

### Changed

- **`heylook-provider` (`v0.30.7` -> `v0.30.8`, verified against `heylookitsanllm 2.0.434`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/audio.md`](skills/heylook-provider/skills/heylook-provider/references/audio.md), [`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), and [`references/embeddings.md`](skills/heylook-provider/skills/heylook-provider/references/embeddings.md) for `2.0.429+`–`2.0.432+`: model-agnostic content-addressed managed voice store (`data/voices/` + SQLite `voices`), `GET /v1/audio/voices` (`?owner_app=`), model-agnostic `DELETE /v1/audio/voices/{name}`, upload `owner_app` + `acoustics` + `413` quotas (`HEYLOOK_MAX_VOICES`, `HEYLOOK_MAX_VOICES_BYTES`), `GET /v1/admin/storage` & `POST /v1/admin/storage/prune` (`dry_run: true`, `orphan_min_age_seconds: 60`), and interleaved multimodal `EmbeddingGemma 2` `prompt_name` alignment across MLX and `coreai-ane`.

## [0.43.7] - 2026-12-13

### Changed

- **`heylook-provider` (`v0.30.6` -> `v0.30.7`, verified against `heylookitsanllm 2.0.428`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/audio.md`](skills/heylook-provider/skills/heylook-provider/references/audio.md), and [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md) for `2.0.428+` sharing pre-ECAPA-TDNN reference conditioning (edge silence trim, DC removal, `-18 dBFS` active-speech RMS normalization, and `> 8 s` multi-segment averaging at natural ECAPA norm) with `Base` ICL's `speaker_embed` branch while keeping `ref_codes` and vocoder priming untouched.

## [0.43.6] - 2026-12-13

### Changed

- **`heylook-provider` (`v0.30.5` -> `v0.30.6`, verified against `heylookitsanllm 2.0.426`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/audio.md`](skills/heylook-provider/skills/heylook-provider/references/audio.md), and [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md) for server-side pre-ECAPA-TDNN reference conditioning (edge-silence trimming, DC removal, `-18 dBFS` active-speech RMS normalization under `-1 dBFS` peak ceiling, and multi-segment averaging across up to 6 overlapping `6 s` windows on clips `> 8 s`) in `CustomVoice` `x_vector_only` voice cloning (`2.0.426+`).

## [0.43.5] - 2026-12-13

### Changed

- **`heylook-provider` (`v0.30.4` -> `v0.30.5`, verified against `heylookitsanllm 2.0.425`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/audio.md`](skills/heylook-provider/skills/heylook-provider/references/audio.md), [`references/client_recipes.md`](skills/heylook-provider/skills/heylook-provider/references/client_recipes.md), [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md), and [`tests/test_recipes.py`](skills/heylook-provider/tests/test_recipes.py) for `POST /v1/audio/speech` Talker `top_k` (`0..2048`) and decoupled Code Predictor `subtalker_temperature` (`0.0..2.0`, incl. `0.0` greedy), `subtalker_top_k`, and `subtalker_top_p` (`2.0.425+`), plus Base ICL vs. CustomVoice `x_vector_only` voice-cloning clip guidance.

## [0.43.4] - 2026-12-13

### Changed

- **`heylook-provider` (`v0.30.3` -> `v0.30.4`, verified against `heylookitsanllm 2.0.424`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/audio.md`](skills/heylook-provider/skills/heylook-provider/references/audio.md), [`references/client_recipes.md`](skills/heylook-provider/skills/heylook-provider/references/client_recipes.md), [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md), and [`tests/test_recipes.py`](skills/heylook-provider/tests/test_recipes.py) for optional stateless per-request `seed` (`0..4294967294`) on `POST /v1/audio/speech` (`2.0.424+`), including optional `seed` forwarding in `build_tts_speech_body` / `stream_tts_pcm` and the `Before 2.0.424` compatibility boundary.

## [0.43.3] - 2026-12-12

### Changed

- **`heylook-provider` (`v0.30.2` -> `v0.30.3`, verified against `heylookitsanllm 2.0.422`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), [`references/wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), [`references/model_guidance.md`](skills/heylook-provider/skills/heylook-provider/references/model_guidance.md), [`references/client_recipes.md`](skills/heylook-provider/skills/heylook-provider/references/client_recipes.md), and [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md) for `heylookitsanllm` `2.0.418`–`2.0.422`:
    - Documented `GET`/`HEAD /health` active-worker stall telemetry (`503 {"status": "stalled"}` past `HEYLOOK_WORKER_STALL_SECONDS`, default `300s`, `<= 0` disables; idle never stalls; still unauthenticated with zero extra fields disclosed).
    - Documented MLX `b1_runner` `DFlash` / causal sliding-window `DFlash2` support alongside `mtp` with Sun et al. lossless block verification, `PrefixCacheStore` / `/v1/cache/warm` persistence, penalties, and `thinking.budget_tokens`, plus Qwen4 pure-JIT fused MoE, QSA short-context skip, hardened thinking / XML `<tool_call>` parsers, and PLE hash-seed load guard (`2.0.421`–`2.0.422`).
    - Documented `2.0.422` stateless per-request `seed` (`mx.random.key`), wide-vocab fast Metal sampling (2-stage `top_k`, top-512 exactness-checked `top_p`, zero-sort `min_p`), mid-prefill abort cache preservation (retaining completed prefill chunks + drafter prefiller state for edited-tail retries), automatic next-turn / agent-step prefix checkpoints (`common_prefix - 1`), and aligned Track 1 / VisionANE version milestones (`2.0.418`–`2.0.422`).

## [0.43.2] - 2026-12-12

### Changed

- **`heylook-provider` (`v0.30.1` -> `v0.30.2`)**:
  - Updated [`references/embeddings.md`](skills/heylook-provider/skills/heylook-provider/references/embeddings.md) for the expanded 10-bucket `coreai-ane` `EmbeddingGemma 2` Vision tower (adding exact 16:9 `384x720`/`576x1056` and 9:16 `720x384`/`1056x576` buckets alongside 4:3/3:2, 1:1, and 3:4/2:3, aligning 16:9 and 9:16 images with MLX `Gemma4ImageProcessorPil` at `0.9985+` cosine).

## [0.43.1] - 2026-12-12

### Changed

- **`heylook-provider` (`v0.30.0` -> `v0.30.1`)**:
  - Updated [`references/embeddings.md`](skills/heylook-provider/skills/heylook-provider/references/embeddings.md) with three empirical `EmbeddingGemma 2` integration caveats:
    - Clarified `coreai-ane` Vision's 6 static aspect buckets (`480x672`/`672x480`/`528x528` and `672x960`/`960x672`/`768x768`) vs. MLX's arbitrary 48 px-aligned resize (`0.994–0.9999` on bucket-matched aspects vs. `~0.970–0.987` on extreme 16:9 / `9:19.5` aspect ratios).
    - Documented that literal media placeholder tokens (`<|image|>`, `<|video|>`, `<|audio|>`) in text blocks paired with media return `400` on both MLX and `coreai-ane`.
    - Noted MLX `audio.windows` 640-sample (`40 ms`) SSCP tail padding vs. unpadded non-windowed MLX audio on short ragged (`< 30 s`) clips (`~0.987` cosine at `1.3 s`, exact on 40 ms multiples).

## [0.43.0] - 2026-12-12

### Added

- **`heylook-provider` (`v0.29.3` -> `v0.30.0`, verified against `heylookitsanllm 2.0.418`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), [`references/wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), [`references/client_recipes.md`](skills/heylook-provider/skills/heylook-provider/references/client_recipes.md), [`references/model_guidance.md`](skills/heylook-provider/skills/heylook-provider/references/model_guidance.md), [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md), [`README.md`](skills/heylook-provider/README.md), and [`tests/test_recipes.py`](skills/heylook-provider/tests/test_recipes.py) for `heylookitsanllm` `2.0.418`:
    - Documented server-first preset endpoints and metadata while keeping `/v1/messages` strictly stateless (`preset`, `preset_id`, and `sampler` return `422`): `external_key`, `seeded_sha256`, server-computed `prompt_sha256`, `prompt_mode` (`replace | prepend | append`), `GET /v1/presets/{id_or_key}` (`id` first, fallback `external_key`, supporting slash-containing keys), `POST /v1/presets/sync` (`dry_run`/`apply`, rename-safe `external_key` matching, name-match key stamping with `409` conflict guard, 3-way `auto_update` via `seeded_sha256 == prompt_sha256` with `remote_system_prompt` on `skip_existing`, `sync_params`/`reset_params`), and `POST /v1/presets/resolve` / `GET /v1/presets/{id_or_key}/resolve?model=<id>` (left-to-right chaining, base64 `system_media` inlining, static capability filtering without loading unloaded models).
    - Documented per-model `thinking_budget_tokens` (`>= 1`) and `repetition_context_size` (`>= 1`) defaults on `model.heylook.toml` across both MLX and GGUF (`seed` and `system_prompt` forbidden), the `thinking.budget_tokens: 0` explicit uncap sentinel overriding model defaults on both engines, and updated bundled creative presets (`top_p: 1.0`, graceful thinking budgets on `creative-brainstorm`, `creative-storyteller-fast`, and `creative-plotted-noir`).
    - Added verified pure-Python `build_preset_sync_body`, `build_preset_resolve_body`, `sync_presets`, `resolve_presets_to_messages`, and `get_preset` recipes plus zero-budget uncap tests in `tests/test_recipes.py`.

## [0.42.3] - 2026-12-11

### Changed

- **`heylook-provider` (`v0.29.2` -> `v0.29.3`, verified against `heylookitsanllm 2.0.415`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/embeddings.md`](skills/heylook-provider/skills/heylook-provider/references/embeddings.md), [`references/audio.md`](skills/heylook-provider/skills/heylook-provider/references/audio.md), [`references/model_guidance.md`](skills/heylook-provider/skills/heylook-provider/references/model_guidance.md), [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md), and [`tests/test_probe.py`](skills/heylook-provider/tests/test_probe.py) for `heylookitsanllm` `2.0.410`–`2.0.415`:
    - Documented capability-gated `/v1/embeddings` `vision_tokens` (`[140, 280]` on `coreai-ane`, `[70, 140, 280, 560, 1120]` on MLX; pinning a shared budget aligns FP16 ANE and BF16 MLX/CUDA into the same cosine space), symmetric sliding `audio_windows` (`max_seconds: 30.0`, `supports_stride: true`, `max_windows: 256`, mean-pooled primary for `> 30 s` clips), transient Metal/ANE OOM retryable `503` (`Retry-After`; MLX clears its cache on the worker under `_gen_gate`, ANE leaves MLX untouched), CoreAI ANE `NaN`/`Inf`/zero-norm vector validation (`2.0.410`), and `EmbeddingGemma 2` text-only vs. multimodal prompt hygiene.
    - Documented `2.0.411`–`2.0.412` runtime TTS capability truthfulness: loaded `/v1/models` rows reflect actual bound `supports_ref_audio`/`supports_prosody`/`prosody_axes` state, and `/v1/audio/speech` returns `503` (instead of silently dropping `prosody` or returning `422`) when the runtime overlay, `speaker_encoder` graft, or prosody pack failed to bind at load.

## [0.42.2] - 2026-12-11

### Changed

- **`heylook-provider` (`v0.29.1` -> `v0.29.2`, verified against `heylookitsanllm 2.0.403`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), [`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), [`references/model_guidance.md`](skills/heylook-provider/skills/heylook-provider/references/model_guidance.md), [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md), [`README.md`](skills/heylook-provider/README.md), and [`tests/test_probe.py`](skills/heylook-provider/tests/test_probe.py) for `heylookitsanllm` `2.0.390`–`2.0.403`:
    - Removed LLM activation steering (`steering` / `engine.steering` / `steering_axes`) and `cot_thermostat` references (`2.0.403`); `steering` on `/v1/messages` is now a `422` retired field (TTS `prosody` steering on `/v1/audio/speech` is unaffected).
    - Removed `optimizations` from `/v1/capabilities` documentation (`2.0.390`).
    - Documented `seed` bounds (`0..4294967294`, `2.0.391`), client media URL SSRF single-lookup pinning with Tailscale `100.64.0.0/10` refusal and `120s` total download deadline across images, video, embedding media, and TTS `ref_audio` (`2.0.391`–`2.0.393`), and MLX `thinking.budget_tokens` hard-close at `budget_tokens + 1` tokens (`2.0.400`).

## [0.42.1] - 2026-12-10

### Changed

- **`heylook-provider` (`v0.29.0` -> `v0.29.1`, verified against `heylookitsanllm 2.0.388`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), [`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), [`references/model_guidance.md`](skills/heylook-provider/skills/heylook-provider/references/model_guidance.md), and [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md) for `heylookitsanllm` `2.0.384`–`2.0.388`:
    - Documented `2.0.387` graceful sentence/paragraph-boundary MLX `thinking.budget_tokens` close (`GracefulThinkingBudgetCriteria`: final 15% of budgets `>= 32`, hard cap at 100%, MTP stays active; budgets `< 32` and live `reasoning-end` stay immediate).
    - Updated Qwen4 and Gemma 4 guidance in `model_guidance.md`: neither family ships an active `steering_axes/` sidecar by default (safe-KL `0.05`-nat single-layer EGV stays subtle next to plain `presence_penalty` / `temperature` + graceful `thinking.budget_tokens`); noted Qwen4 `256`–`384` graceful budget + concise-thinking pairing and Gemma 4 `2.0.386`–`2.0.388` runtime behavior (`non_rope_media_suffix_only`, sparse top-K Leviathan, load-time Q/K(/V) fusion, `T=1` fused Metal `Experts` on undrafted turns, nested `<model>/mtp/` QAT drafter).
    - Noted `DELETE /api/applets/anatomy/runs/{run_id}` (`2.0.384+`) in `routes.md` and added `2.0.384`–`2.0.388` version boundaries in `older_servers.md`.

## [0.42.0] - 2026-12-10

### Added

- **`heylook-provider` (`v0.28.3` -> `v0.29.0`, verified against `heylookitsanllm 2.0.383`)**:
  - Added [`references/model_guidance.md`](skills/heylook-provider/skills/heylook-provider/references/model_guidance.md) with per-family client guidance for **Gemma 4 MoE/Dense** (boolean-only thinking switch, curbing edit/JSON CoT latency ~2x with `thinking.budget_tokens: 512..1024` while keeping MTP active and visual grounding intact, why terse-thought prompting fails on Gemma 4 unlike Qwen4, avoiding `repetition_penalty > 1.05` on softcapped logits, `patch_align_px: 48` + image-first caching across render gaps, and QAT 4-bit `g32` vs 8-bit tradeoffs), **Qwen4 MoE** (`off|low|high|xhigh` trained tiers with `medium` untrained, `top_k: 0` + `min_p: 0.05` over vendor `top_k: 20`, pre-`GR Write` EGV `steering`, stochastic vs greedy evaluation), **Muse-Glimmer** (GGUF vs MLX penalty asymmetry), **looped transformers**, **bundled `--bundled` preset profiles**, and **Qwen3-TTS / CoreAI ANE placement**.

### Changed

- **`heylook-provider` (`v0.28.3` -> `v0.29.0`, verified against `heylookitsanllm 2.0.383`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), [`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md), [`references/client_recipes.md`](skills/heylook-provider/skills/heylook-provider/references/client_recipes.md), and [`README.md`](skills/heylook-provider/README.md) for `heylookitsanllm` `2.0.380`–`2.0.383`: documented `/loom` and `/loom.html` `307 -> /#/loom` redirects (`2.0.380`), the Steering Anatomy applet routes (`/api/applets/anatomy/runs*` in `2.0.380`, plus opt-in resident-model live capture `GET /api/applets/anatomy/status` and `POST /api/applets/anatomy/capture` in `2.0.383` with `201`/`409`/`400`/`503`/`499` semantics), updated the Anthropic SDK `extra_body` recipe away from `"medium"`, and cross-linked `references/model_guidance.md`.

## [0.41.3] - 2026-12-10

### Changed

- **`heylook-provider` (`v0.28.2` -> `v0.28.3`, verified against `heylookitsanllm 2.0.379`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), [`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), [`references/audio.md`](skills/heylook-provider/skills/heylook-provider/references/audio.md), [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md), and [`README.md`](skills/heylook-provider/README.md) for `heylookitsanllm` `2.0.375`–`2.0.378`: documented preset and admin prefix-snapshot endpoints, `GET /v1/ui/applets`, `/login`'s six exempt static assets and non-redirecting JSON `401` on `/api/*`, `engine.decoding.steering_axes` (`write_site`) and `prefix_snapshot`, updated the top-level `steering` example to `{"entropy": 0.5}`, noted `top_k: 0` on bundled creative presets (`2.0.377`), and recorded the unsteered `CustomVoice`/`VoiceDesign` TTS `max_tokens` EOS guardrail (`2.0.375`).

## [0.41.2] - 2026-12-10

### Changed

- **`heylook-provider` (`v0.28.1` -> `v0.28.2`, verified against `heylookitsanllm 2.0.376`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), and [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md) for `heylookitsanllm 2.0.376`: removed retired `weight_patch` / `weight_patch_scale` references (`DecodingInfo` no longer emits `weight_patch_scale`), and updated `engine.steering` example axes to `["entropy", "anti_loop", "brevity"]` matching pre-`GR Write` EGV packs.

## [0.41.1] - 2026-12-09

### Changed

- **`heylook-provider` (`v0.28.0` $\rightarrow$ `v0.28.1`, verified against `heylookitsanllm 2.0.373`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/embeddings.md`](skills/heylook-provider/skills/heylook-provider/references/embeddings.md), and [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md) for `heylookitsanllm` `2.0.372`–`2.0.373`: multi-function CoreML ANE `EmbeddingGemma 2` `seq_128..seq_2048` routing (`max_input_tokens: 2048`, `video_windows.max_seconds: 13.0` — read dynamically rather than hardcoding legacy `512` / `3.0` clamps) and `2.0.373` TTS `prosody` `tts_eos` / `max_tokens` duration hardening.

## [0.41.0] - 2026-12-09

### Added

- **`heylook-provider` (`v0.27.4` $\rightarrow$ `v0.28.0`, verified against `heylookitsanllm 2.0.368`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), [`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md), and [`tests/test_probe.py`](skills/heylook-provider/tests/test_probe.py) to cover `heylookitsanllm 2.0.368` continuous post-prefix multi-axis MLX activation steering: `"steering"` capability and `engine.steering` discovery (`source`, `pack`, `axes`, `min_weight`, `max_weight`, `layers`, `apply_in_thinking`), per-request and stored `steering: dict[str, float]` (`[-2.0, 2.0]`, up to 32 axes, bypassing `<think>` spans by default while preserving `PrefixCacheStore` / APC hits and MTP speculative drafting), `422`/`400` validation boundaries, conversation-store axis filtering, and `performance.decoding.steering` telemetry.

## [0.40.3] - 2026-12-09

### Changed

- **`heylook-provider` (`v0.27.3` $\rightarrow$ `v0.27.4`, verified against `heylookitsanllm 2.0.366`)**:
  - Added the **Parallel residency pools & workload placement** matrix (`ModelRouter` Metal, `AudioRouter` isolated Metal sidecar, `CoreAIRouter` Apple Neural Engine) to [`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md) matching `heylookitsanllm` `docs/api_integration.md` §12, and bumped `metadata.verified_against` in [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md).

## [0.40.2] - 2026-12-09

### Changed

- **`heylook-provider` (`v0.27.2` $\rightarrow$ `v0.27.3`, verified against `heylookitsanllm 2.0.364`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), and [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md) to reflect the `2.0.364` retirement of `/v1/notebooks` and narrowing of `POST /v1/data/clear` to `{conversations_deleted}`.

## [0.40.1] - 2026-12-09

### Changed

- **`heylook-provider` (`v0.27.1` $\rightarrow$ `v0.27.2`, verified against `heylookitsanllm 2.0.363`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/audio.md`](skills/heylook-provider/skills/heylook-provider/references/audio.md), [`references/embeddings.md`](skills/heylook-provider/skills/heylook-provider/references/embeddings.md), [`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md), [`references/client_recipes.md`](skills/heylook-provider/skills/heylook-provider/references/client_recipes.md), and [`tests/test_probe.py`](skills/heylook-provider/tests/test_probe.py) to cover `heylookitsanllm` `2.0.362`–`2.0.363`:
    - Stateless physical `acoustics` object on `POST /v1/audio/transcriptions` (`rms_db`, `peak_db`, `voiced_s`, `voiced_ratio`, `pause_ratio`, `f0_median_hz`, `f0_iqr_st`, `hf_lf_db`, `words_per_sec`, with `null` pitch/spectral balance on silence or unvoiced speech) across both `mlx-audio` and `coreai-ane` STT.
    - Overlapping `windows.stride` (`> 0`, non-boolean, stopping without a redundant tail once reaching clip end, `len(windows) <= 256` -> `400` above cap) and `engine.embedding.video_windows.{supports_stride, max_windows}` parity across both MLX and CoreAI ANE `EmbeddingGemma 2` bundles (fixing the prior stale ANE no-video note).
    - `heylook presets sync` `system_media` forwarding and `--sync-params` vs `--reset-params` semantics (`2.0.362`).

## [0.40.0] - 2026-12-09

### Added

- **`macos-media-capture` (`v0.1.0`)**:
  - New standalone skill & plugin for Swift 6.4 and macOS 27.2+ ("Golden Gate") native media capture pipelines: Two-Gear `ScreenCaptureKit` (`SCRecordingOutput` before `startCapture()` vs. 15s `SCClipBufferingOutput` after `startCapture()`), zero-copy `IOSurface` + `CVMetalTextureCache` compositing and runtime `.metal` compute shaders, SDK 27 `AVAssetWriter.inputPixelBufferReceiver` / `inputReceiver` and `AVAssetReader.outputProvider` $\rightarrow$ ANE `SpeechAnalyzer`, zero-driver `CoreAudio` `CATapDescription` process taps with 2-call `CMSampleBufferGetAudioBufferListWithRetainedBlockBuffer` planar/interleaved 48 kHz normalization and Track-0 Master Mixing (with `0.05s` silent-tap holdoff), self-excluded (`sharingType = .none`) Liquid Glass `NSPanel` HUDs, `Carbon.HIToolbox` global hotkeys, continuous-squircle `AppIcon.icns`, and sticky-TCC local codesigning.
  - Includes progressive-disclosure references [`screencapturekit-metal-and-avassetwriter.md`](skills/macos-media-capture/skills/macos-media-capture/references/screencapturekit-metal-and-avassetwriter.md) and [`coreaudio-taps-mixing-and-sticky-tcc.md`](skills/macos-media-capture/skills/macos-media-capture/references/coreaudio-taps-mixing-and-sticky-tcc.md).
- **`swift-lsp` (`v0.2.0` $\rightarrow$ `v0.3.0`)**:
  - Added fast (`<15ms`) C / Objective-C framework `.h` header parsing (`find_module_header_files`, `parse_clang_header_declarations`, `"AVFoundation": ["AVFoundation", "AVFAudio"]`) to [`sourcekit_mcp.py`](skills/swift-lsp/skills/swift-lsp/scripts/sourcekit_mcp.py) with unit test coverage in [`test_sourcekit_mcp.py`](skills/swift-lsp/tests/test_sourcekit_mcp.py), enabling `swift_sdk_interface` to resolve `ScreenCaptureKit`, `CoreVideo`, `VideoToolbox`, `AVFoundation`, and `CoreAudio` declarations directly from installed Xcode SDK headers.
  - Added Section 6 to [`swift6-concurrency-diagnostics.md`](skills/swift-lsp/skills/swift-lsp/references/swift6-concurrency-diagnostics.md) covering multi-target actor-isolation firewalls (`private nonisolated final class ...: @unchecked Sendable`), `NSLock.withLock` in `async` functions, `nonisolated(nonsending)` + `CMReadySampleBuffer` / `CVReadOnlyPixelBuffer` bridging, `isolated deinit`, and Seatbelt-safe Swift Testing `.enabled(if: ...)` traits.

### Changed

- **`swift-lsp` (`v0.2.0` $\rightarrow$ `v0.3.0`)**:
  - Updated [`SKILL.md`](skills/swift-lsp/skills/swift-lsp/SKILL.md), [`dual-sdk-macos-ios-27.md`](skills/swift-lsp/skills/swift-lsp/references/dual-sdk-macos-ios-27.md), [`sourcekit-lsp-and-indexing.md`](skills/swift-lsp/skills/swift-lsp/references/sourcekit-lsp-and-indexing.md), [`plugin.json`](skills/swift-lsp/plugin.json), [`.claude-plugin/plugin.json`](skills/swift-lsp/.claude-plugin/plugin.json), and [`skills/swift-lsp/README.md`](skills/swift-lsp/README.md) with C/ObjC `.h` header lookup, `NSApp.activate()`, `.foregroundStyle(.tint)`, and sandboxed SwiftPM / headless multi-module iOS 27.2 Simulator verification commands.

## [0.39.1] - 2026-12-09

### Changed

- **`heylook-provider` (`v0.27.0` $\rightarrow$ `v0.27.1`, verified against `heylookitsanllm 2.0.360`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`references/audio.md`](skills/heylook-provider/skills/heylook-provider/references/audio.md), [`references/routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), [`references/older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md), [`references/client_recipes.md`](skills/heylook-provider/skills/heylook-provider/references/client_recipes.md), and [`tests/test_recipes.py`](skills/heylook-provider/tests/test_recipes.py) to cover `heylookitsanllm` `2.0.357`–`2.0.360`: `X-Audio-Voice-Cache` response header (`prefix_hit | prefix_miss | hit | miss | na`), intra-clause `prosody_end` trajectories (including `{}` decay-to-neutral and neutral-to-target ramps), and `heylook presets sync --bundled`.

## [0.39.0] - 2026-12-09

### Added

- **`heylook-provider` (`v0.26.0` $\rightarrow$ `v0.27.0`, verified against `heylookitsanllm 2.0.356`)**:
  - Documented native system-prompt images (`system_media` capability, `TextBlock | ImageBlock` `system` lists, SQLite `system_media` on conversations/notebooks/presets, sparse-PATCH preservation on `PUT /v1/presets/{id}`, portable base64 JSON/ZIP preset export/import, and `/system-media/{media_id}` routes) and user-turn `type: "video"` content blocks (`frames` zero-MP4 bursts up to 64 frames plus `base64`/`url` clips up to 64 MiB, `"video"` capability, and HTTP `Range` / `206` conversation media serving).
  - Documented `POST /v1/cache/warm` (`CacheWarmRequest`/`CacheWarmResponse`, `messages: []` system-only warm, `open_final_user_turn: true` recurrent/DeltaNet media warm, exact-hit skip, and `DELETE /v1/requests/{id}` cancellation), prefix-scoped multimodal APC + per-image/video `VisionFeatureCache` (`performance.cache.{vision_cached_images, vision_total_images}`), derived `engine.vision` geometry, budget-aware `POST /v1/models/{id}/image-plan` (`max_tokens` $\rightarrow$ `recommended` / `recommended_tokens`) with MLX's zero-resample fast path, bounded post-activity MLX `MetalKeepAlive` (`engine.settings.metal_keep_alive`), and `performance.decoding` (`DecodingInfo`).
  - Documented non-evicting CoreML Apple Neural Engine (`coreai-ane`) `EmbeddingGemma 2` embeddings (`engine.embedding.compute == "ane"`, `CoreAIRouter` isolation bypassing LLM LRU and FIFO gate, dynamic `limits.items` chunking, and cross-runtime vector space separation).
  - Documented `Qwen3-TTS` `CustomVoice` simultaneous voice cloning + `instruct` + continuous mid-layer `prosody` axis steering (`"tts_prosody"`, `prosody: dict[str, float]` in `-2.0..2.0`, `builtin_voices` vs `registered_voices`, `422` built-in name guard, atomic 3-cache eviction, `TalkerPrefixCache` 96-slot reuse, and the omit-`instruct` rule whenever `prosody` is active).
  - Added executable client recipes and pytest coverage in [`references/client_recipes.md`](skills/heylook-provider/skills/heylook-provider/references/client_recipes.md), [`tests/test_recipes.py`](skills/heylook-provider/tests/test_recipes.py), and [`tests/test_probe.py`](skills/heylook-provider/tests/test_probe.py) (`warm_cache`, `pick_ane_embedding_model`, `pick_tts_model`, `build_tts_speech_body`, `max_tokens` on `image_plan`, and `v2.0.356` probe matrices).

### Changed

- **`heylook-provider` (`v0.26.0` $\rightarrow$ `v0.27.0`, verified against `heylookitsanllm 2.0.356`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), [`audio.md`](skills/heylook-provider/skills/heylook-provider/references/audio.md), [`embeddings.md`](skills/heylook-provider/skills/heylook-provider/references/embeddings.md), [`routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), [`older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md), [`gemini_migration.md`](skills/heylook-provider/skills/heylook-provider/references/gemini_migration.md), [`openai_wire.md`](skills/heylook-provider/skills/heylook-provider/references/openai_wire.md), and [`skills/heylook-provider/README.md`](skills/heylook-provider/README.md) with all `2.0.340`–`2.0.356` wire contracts, `heylook presets sync` CLI, `UVICORN_TIMEOUT_KEEP_ALIVE = 130`, `layer_contrast` `<think>` passthrough, and version boundaries (also updated the stale `tools`/`tool_choice` row in `openai_wire.md`).

## [0.38.0] - 2026-12-08

### Added

- **`heylook-provider` (`v0.25.4` $\rightarrow$ `v0.26.0`, verified against `heylookitsanllm 2.0.339`)**:
  - Added [`references/audio.md`](skills/heylook-provider/skills/heylook-provider/references/audio.md) covering isolated, non-evicting native audio endpoints: `POST /v1/audio/transcriptions` (MLX `parakeet`, `nemotron_asr`, `cohere_asr`/`cohere_asr_v2` plus Apple Neural Engine `coreai-ane` `.aimodel`/`.mlmodelc` speech bundles via `heylook-coreai-worker`), streaming containerless PCM16 and WAV `POST /v1/audio/speech` (`extra="forbid"`, inline base64/URL `ref_audio` only, capability-gated `instruct`, bounded sampling knobs), and `POST /v1/audio/voices` / `DELETE /v1/audio/voices/{model}/{name}` named voice registry with live worker cache invalidation.
  - Added native STT/TTS discovery and client recipes in [`references/client_recipes.md`](skills/heylook-provider/skills/heylook-provider/references/client_recipes.md) with automated tests in [`tests/test_recipes.py`](skills/heylook-provider/tests/test_recipes.py) and `coreai-ane` / `stt` / `tts` probe coverage in [`tests/test_probe.py`](skills/heylook-provider/tests/test_probe.py).

### Changed

- **`heylook-provider` (`v0.25.4` $\rightarrow$ `v0.26.0`, verified against `heylookitsanllm 2.0.339`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), [`routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), [`older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md), and [`skills/heylook-provider/README.md`](skills/heylook-provider/README.md) for `heylookitsanllm` `2.0.283`–`2.0.339`:
    - **Engine-neutral Anthropic `tools` / `tool_choice` (`2.0.283+`)**: replaced the retired "No tools (`422`)" guidance with accurate MLX + GGUF function-calling coverage (`tool_use`, `tool_result`, SSE `input_json_delta`, `stop_reason: "tool_use"`, `"tools"` capability gating).
    - **SQLite (WAL) conversation store (`2.0.283+`)**: replaced stale DuckDB references in `SKILL.md` and `routes.md`.
    - **Wire & security updates (`2.0.316`–`2.0.338`)**: documented `loop_contrast` / `layer_contrast`, `off_rejects_depth` pre-stream `400`, `warm_vision=true` and isolated audio `/load`, `POST /login` `429` rate limiting + safe `?next=`, `X-Content-Type-Options: nosniff` / `Referrer-Policy: same-origin` / `X-Accel-Buffering: no`, remote image SSRF / 25 MiB caps, direct macOS `mlx-audio` packaging (`2.0.336`), and all `2.0.283`–`2.0.338` version boundaries in `older_servers.md`.

## [0.37.4] - 2026-11-23

### Changed

- **`heylook-provider` (`v0.25.3` $\rightarrow$ `v0.25.4`, verified against `heylookitsanllm 2.0.272`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), [`older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md), and [`skills/heylook-provider/README.md`](skills/heylook-provider/README.md) for `heylookitsanllm` `2.0.267`–`2.0.272`:
    - **Template `reasoning_effort` defaults & HF `{%- generation %}` caveat**: clarified that omitting `reasoning_effort` applies `engine.thinking.depth.default` from the in-force template (including operator `chat_template.heylook.jinja` overrides, so clients should read `depth.default` rather than assuming a publisher default), and documented that HuggingFace training-only `{%- generation %}` / `{%- endgeneration %}` Jinja tags cause standard Jinja2 template detection to fail silently (`engine.thinking: null`, no `reasoning_effort`) until cleaned in `chat_template.heylook.jinja`.
    - **Owned `b1_runner` `SpeculativeSession`, stateful drafter KV, & drafter discovery (`2.0.267`–`2.0.271`)**: documented stop-before-commit `[prompt + gen]` cache preservation across mid-round EOS stops on hybrid recurrent models, stateful drafter KV persistence across turns, nested `<model>/mtp/` and quantized `*-MTP-<quant>` MLX drafter discovery, and recorded `2.0.267`, `2.0.268`, `2.0.269`, and `2.0.271` version boundaries in `older_servers.md`.

## [0.37.3] - 2026-11-21

### Changed

- **`heylook-provider` (`v0.25.2` $\rightarrow$ `v0.25.3`)**:
  - Updated [`scripts/probe.py`](skills/heylook-provider/skills/heylook-provider/scripts/probe.py) and [`tests/test_probe.py`](skills/heylook-provider/tests/test_probe.py): an explicitly configured `HEYLOOK_API_KEY_FILE` (such as `/etc/heylook/api_key` at mode `0640`) now refuses only group-write and world permission bits (`0o027`), while auto-discovered `<HOME>/.heylook/api_key` retains strict mode `0600` (`0o077`).

## [0.37.2] - 2026-11-21

### Changed

- **`heylook-provider` (`v0.25.1` $\rightarrow$ `v0.25.2`, verified against `heylookitsanllm 2.0.266`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), and [`skills/heylook-provider/README.md`](skills/heylook-provider/README.md) for `heylookitsanllm 2.0.266`: removed 1Password references so `heylookllm key [status|create|clear]` documents plain mode-`0600` `<HOME>/.heylook/api_key` management (`create --rotate` replaces the key on the server, followed by re-copying the file over SSH to any remote client host).

## [0.37.1] - 2026-11-21

### Changed

- **`heylook-provider` (`v0.25.0` $\rightarrow$ `v0.25.1`, verified against `heylookitsanllm 2.0.265`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), and [`skills/heylook-provider/README.md`](skills/heylook-provider/README.md) for `heylookitsanllm 2.0.265`: documented `heylookllm key [status|create|sync|clear]` with 1Password as the master copy (in a custom vault accessible to 1Password service accounts rather than `Private`/`Personal`/`Employee`/`Shared`, so headless peer machines can `op read` the item) and mode-`0600` `<HOME>/.heylook/api_key` as the sole file read at server startup so unattended reboots never block or fail closed on a locked vault.

## [0.37.0] - 2026-11-21

### Changed

- **`heylook-provider` (`v0.24.0` $\rightarrow$ `v0.25.0`, verified against `heylookitsanllm 2.0.264`)**:
  - Updated [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md), [`wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), [`routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md), [`embeddings.md`](skills/heylook-provider/skills/heylook-provider/references/embeddings.md), [`openai_wire.md`](skills/heylook-provider/skills/heylook-provider/references/openai_wire.md), [`gemini_migration.md`](skills/heylook-provider/skills/heylook-provider/references/gemini_migration.md), and [`older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md) for `heylookitsanllm` `2.0.262`–`2.0.264`:
    - **Server-wide ASGI access gate (`2.0.263`)**: documented opt-in `AccessGateMiddleware` (`HEYLOOK_API_KEY` or mode-`0600` `<HOME>/.heylook/api_key`, never in `heylook.toml`), all three credential paths (`x-api-key`, `Authorization: Bearer`, and `heylook_session` cookie via `/login` + `/logout`), zero source-IP exemptions, unauthenticated `GET/HEAD /health` (`{"status": "ok"}`), read-only `access` summary on `GET /v1/admin/config`, `401 auth_required` vs. `503 auth_misconfigured`, and why `HEYLOOK_ADMIN_TOKEN` is headless-only (never sent by the web UI).
    - **Always-on browser origin & framing guards (`2.0.264`)**: documented unconditional `Content-Security-Policy: frame-ancestors 'self'` (`+ X-Frame-Options: SAMEORIGIN`) on every HTTP response and `403 csrf_rejected` on state-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`, WebSockets) whose `Sec-Fetch-Site` is `cross-site`/`same-site` or whose `Origin` does not match `Host` (or a recognized `X-Forwarded-Host` in `own_names` / `allowed_hosts` for `tailscale serve`), while non-browser HTTP clients omitting both headers pass.
    - **Version boundary (`2.0.262`)**: recorded the `b1_runner` MTP standby `end_thinking_criteria` fix in `older_servers.md`.
  - Updated [`scripts/probe.py`](skills/heylook-provider/skills/heylook-provider/scripts/probe.py) and [`tests/test_probe.py`](skills/heylook-provider/tests/test_probe.py): `probe.py` now resolves `--api-key`, `HEYLOOK_API_KEY`, or mode-`0600` `<HOME>/.heylook/api_key` (`$HEYLOOK_API_KEY_FILE`), strips both `Authorization` and `x-api-key` on cross-origin redirects, gives tailored `401` diagnostics (with vs. without key), and surfaces `503 auth_misconfigured` `chmod 600` hints.
  - Updated [`client_recipes.md`](skills/heylook-provider/skills/heylook-provider/references/client_recipes.md) and [`tests/test_recipes.py`](skills/heylook-provider/tests/test_recipes.py): added optional `api_key` / `HEYLOOK_API_KEY` header wiring across Python and TypeScript client recipes, guarded `_http_error` / `streamMessage` so `503 auth_misconfigured` fails fast instead of retrying as `Overloaded`, and added automated recipe tests covering both paths.

## [0.36.0] - 2026-11-20

### Changed

- **`heylook-provider` (`v0.23.4` $\rightarrow$ `v0.24.0`, verified against `heylookitsanllm 2.0.261`)**:
  - Overhauled [`SKILL.md`](skills/heylook-provider/skills/heylook-provider/SKILL.md) with compact `<parameters>` and `<caching>` sections covering surface selection (direct `/v1/messages` vs. client-expanded `/v1/presets` vs. server-owned `/v1/conversations`), the 4-layer sampler cascade, Anthropic SDK vs. raw HTTP tradeoffs, and multi-turn prompt-caching hygiene (top-level `system` boundary, replaying `thinking` blocks, steady `reasoning_effort`, single-turn multi-image sets). Replaced the `~/` probe path with `<HOME>/...` for strict path privacy.
  - Updated [`wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md): added the 4-layer sampler cascade and cross-engine penalty asymmetry (MLX generated-only vs. gguf prompt+generated window), `ThinkingBlock` input replay and `performance.cache.cause` diagnostics, fixed MLX `mtp` speculative penalty drafting (`presence_penalty`, `repetition_penalty`, `thinking.budget_tokens`, and Leviathan rejection sampling vs. `draft_max_context` / `dflash` / structured output), and added `engine.decoding.runner` (`b1_runner` vs. `batch_generator`), `engine.decoding.pipeline`, `engine.cache.reuse_mode` (`cow_prefix` / `cow_prefix_recurrent`), `engine.cache.image_reuse`, `engine.cache.memory_budget_bytes`, and `checkpoint_entries` (`32`).
  - Updated [`routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md): added a top-level surface comparison matrix, documented detached server-owned conversation generations that outlive client disconnect and `generating: bool` on list/get, `applied_preset_id` explicit stamping, the preset override-box rule and `PUT /v1/presets/{id}` `params` replacement semantics, `engine_gaps` on gguf `chat-template` reads, `409` read-only mode, and `422` `file_only` fields (`server_binary`, `extra_args`, `chat_template_path`, `rpc`, `pipeline_peers`).
  - Updated [`embeddings.md`](skills/heylook-provider/skills/heylook-provider/references/embeddings.md), [`gemini_migration.md`](skills/heylook-provider/skills/heylook-provider/references/gemini_migration.md), [`openai_wire.md`](skills/heylook-provider/skills/heylook-provider/references/openai_wire.md), and [`older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md): added dynamic `engine.embedding.limits` sub-batching and MLX text-batching guidance, automatic prefix caching vs. Gemini `cachedContents`, Anthropic SDK caveats, and `2.0.246`–`2.0.261` version boundaries.
  - Updated [`client_recipes.md`](skills/heylook-provider/skills/heylook-provider/references/client_recipes.md) and added [`tests/test_recipes.py`](skills/heylook-provider/tests/test_recipes.py) + `v2.0.261` fixture coverage in [`tests/test_probe.py`](skills/heylook-provider/tests/test_probe.py): fixed URL percent-encoding in `image_plan` and `Model switch`, factored `apply_preset_to_request` with explicit override-box tests, and added recipes for multi-turn `ThinkingBlock` replay, Anthropic SDK usage (`extra_headers` per call + `extra_body`), and `plan_embedding_batches`.

## [0.35.1] - 2026-11-11

### Changed

- **`heylook-provider` (`v0.23.3` $\rightarrow$ `v0.23.4`, verified against `heylookitsanllm 2.0.244`)**:
  - Updated [`embeddings.md`](skills/heylook-provider/skills/heylook-provider/references/embeddings.md) and [`older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md): flipped `windows.sampling` default on `/v1/embeddings` video blocks from `"content"` to `"fps"` (`v2.0.243`, matching `engine.embedding.video_windows.default_sampling`), noted duration-scaled frame budgets for `"content"` sampling, clarified that `windows.seconds > video_windows.max_seconds` and chat models sent to `/v1/embeddings` answer `400` (while unknown model IDs answer `404`), and recorded the `2.0.233`–`2.0.242` version boundary.
  - Updated [`wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md): documented MLX `"built-in MTP head"` speculative drafters alongside sibling drafter folders, and noted `null` `thinking`/`decoding`/`speculative` slots on embedding `/v1/models` rows.

## [0.35.0] - 2026-11-09

### Changed

- **`swift-lsp` (`v0.1.2` $\rightarrow$ `v0.2.0` — macOS 27.x "Golden Gate", Swift 6.4.2, Macro-Safe Sandboxed Diagnostics & Bundled Xcode 27 Agent Skills Search)**:
  - **Engine Upgrades ([`scripts/sourcekit_mcp.py`](skills/swift-lsp/skills/swift-lsp/scripts/sourcekit_mcp.py))**:
    1. **Sandboxed Swift 6.4 Macro Expansion (`-disable-sandbox`)**: Added `-disable-sandbox` to `xcrun swiftc -typecheck` and `-dump-ast` so `swift-plugin-server` expands `@State`, `@Observable`, `@Generable`, `@Model`, and `#Preview` macros cleanly inside outer Seatbelt sandboxes without failing on nested `sandbox_apply`.
    2. **Per-Target `Package.swift` Flag Inference (`extract_package_swift_flags`)**: Parses `.target(...)` / `.executableTarget(...)` / `.testTarget(...)` blocks in `Package.swift` so UI targets with `.defaultIsolation(MainActor.self)` receive `-default-isolation MainActor`, while nonisolated compute/server targets in the same package receive only their own `swiftSettings` (`-swift-version 6`, `-strict-memory-safety`, `-enable-upcoming-feature <Name>`).
    3. **Swift 6.4 `.swiftinterface` Parser & SubFrameworks / Developer Frameworks Discovery**: Added support for Swift 6.4 module selector syntax (`::`, e.g., `@_Concurrency::MainActor`, `SwiftUI::View`), `@safe nonisolated(nonsending)`, `public init(...)` / `subscript(...)`, inherited `@available(anyAppleOS 27.0, *)` from enclosing `extension` blocks, witness noise filtering (`_propertyStorageSize`, `Body = Swift::Never`), `System/Library/SubFrameworks/` (`CoreAIRuntime`, `CoreAIDelegates`, `CoreAIAsset`, `CoreAICache`, `CoreAICompiler`, `CoreAICommon`), `FoundationModelsCore`, `_DataDetection_SwiftUI`, `Developer/Library/Frameworks/` (`Testing`, `_Testing_AppKit`, `_Testing_UIKit`, `_Testing_CoreGraphics`, `_Testing_CoreImage`, `_Testing_CoreTransferable`, `Evaluations`, `SiriEvaluations`, `AppIntentsTesting`, `XCUIAutomation`), and `PackageDescription`.
    4. **Headless Xcode 27.2 / 27.3 Agent Skills, `audit-xcode` CLI & `full_content` Guide Search**: Prioritizes `xcode-select -p` in `resolve_developer_dir` so side-by-side Xcode 27.3 Beta (`/Applications/Xcode-27.3.0-Beta.app`) and Xcode 27.2 (`/Applications/Xcode.app`) resolve cleanly; added `apple_intelligence_and_docs` discovery (`xcrun agent`, `xcrun mcpbridge`, `xcrun mcp-server`, `xcrun lldb-mcp`, `xcrun sirimetadataanalyzer`, `/usr/bin/fm`, and all 170 bundled skill/task files across `IDEIntelligenceChat.framework`, `IDETestPlanEditor.framework`, and `IDEXCStringsSupport.framework`), `full_content: true` (`--full-content`, auto-enabled when `max_results <= 3`) + `section_headings` outline in `swift_sdk_interface`, and the `audit-xcode` CLI subcommand (`--compare`, `--available`) to diff new Xcode Betas automatically.
  - **Reference Playbook Upgrades ([`SKILL.md`](skills/swift-lsp/skills/swift-lsp/SKILL.md) & `references/`)**:
    - Updated [`dual-sdk-macos-ios-27.md`](skills/swift-lsp/skills/swift-lsp/references/dual-sdk-macos-ios-27.md) with compiler-verified (`rc=0` on `MacOSX27.2.sdk` and `MacOSX27.3.sdk`) sections covering the Golden Gate 4-layer Liquid Glass hierarchy (`GlassEffectContainer`, `.glassEffect`, `.backgroundExtensionEffect`), `@State` macro rules & `@ContentBuilder` (`TupleContent`/`EmptyContent`), SwiftUI view invalidation (`@Observable` pointer identity vs. closure props, `deprecated: 100000.0` soft deprecations), the overhauled asynchronous `@Observable` `Document` protocol (`Subprogress.start(totalCount:)`, `DocumentCreationContext.creationSource`, mandatory `UndoManager` registration for autosave), AppKit 27.0/27.3 interop (`NSHostingSceneRepresentation`, `NSHostingMenu`, Xcode 27.3 `macos-touch-gestures` 16pt forgiveness radius / 24pt `NSControl` growth / `.transient` `NSPopover`, 13 SDK-27 runtime behavior changes including `NSMenuItem.preferredImageVisibility = .visible`), `FoundationModels` / `CoreAI` / `SwiftData` 27.0 patterns, and Xcode 27.3 `SiriEvaluations` / `@AppIntent(.tool)` / `_Testing_AppKit` visual attachments.
    - Updated [`swift6-concurrency-diagnostics.md`](skills/swift-lsp/skills/swift-lsp/references/swift6-concurrency-diagnostics.md) for Swift 6.4.2 Approachable Concurrency (`SE-0461`, `SE-0466`, `SE-0470`), `~Sendable` (`SE-0518`), `await` inside `defer` (`SE-0493`) + `await withTaskCancellationShield` (`SE-0504`), move-only `Continuation`, `Observation` 27.0 (`withContinuousObservation`), and `InlineArray` / `Span` / `UniqueArray`.
    - Updated [`sourcekit-lsp-and-indexing.md`](skills/swift-lsp/skills/swift-lsp/references/sourcekit-lsp-and-indexing.md) for `swift-tools-version: 6.4`, Xcode 27 linker rules (`ld-27106.1` `-Wl,-ld64` removal, unique Clang module names, avoiding `27.1` macOS deployment target), and companion `xcrun mcp-server` / `xcrun lldb-mcp` / `xcrun mcpbridge` / `xcrun agent skills` workflows.

## [0.34.1] - 2026-11-07

### Changed

- **`swift-lsp` (`v0.1.1` $\rightarrow$ `v0.1.2` — Eager MCP Tool Registration & Cross-Workspace Relative Path Resolution)**:
  - Updated [`mcp_config.json`](skills/swift-lsp/mcp_config.json): marked all 7 `swift-lsp-sourcekit` tools (`swift_toolchain_probe`, `swift_diagnostics`, `swift_hover`, `swift_definition`, `swift_references`, `swift_symbols`, `swift_sdk_interface`) as `"eager": true` so Antigravity mounts them as direct native tools rather than lazy schema-loaded tools, and added `.claude/plugins/**/skills/swift-lsp/scripts/sourcekit_mcp.py` to the entrypoint discovery list.
  - Updated [`sourcekit_mcp.py`](skills/swift-lsp/skills/swift-lsp/scripts/sourcekit_mcp.py): added `resolve_file_path` and active-workspace tracking (`LspSessionPool.last_workspace`) so relative `file` / `files` arguments and `swift_toolchain_probe` calls resolve against the active Swift project workspace even when the MCP server process is spawned with `cwd` set to `~/.gemini/config/plugins/swift-lsp`.

## [0.34.0] - 2026-11-06

### Added

- **`swift-lsp` (`v0.1.1` — SourceKit-LSP MCP Bridge & Xcode macOS 27.2+ / iOS 27.2+ `.swiftinterface` SDK Inspector)**:
  - Added [`skills/swift-lsp/`](skills/swift-lsp/) for **Google Antigravity** (`agy` CLI and Antigravity App), **Claude Code**, **Gemini CLI**, and **Gemini Spark**, targeting **Swift 6**, **macOS 27.2+**, and **iOS 27.2+** development.
  - **7 MCP Tools (`mcp_config.json` $\rightarrow$ `swift-lsp-sourcekit`) & Stdlib CLI (`scripts/sourcekit_mcp.py`)**:
    1. `swift_toolchain_probe` (`probe`): Inspects active Xcode toolchain, `xcrun sourcekit-lsp`, `Package.swift` vs. `buildServer.json` (`xcode-build-server`) layout, `IndexStoreDB` readiness, and installed `macosx` / `iphonesimulator` SDK versions.
    2. `swift_diagnostics` (`diagnostics`): Runs sandbox-free incremental diagnostics via warm `sourcekit-lsp` (`textDocument/diagnostic` & `publishDiagnostics`) and dual-platform `xcrun swiftc -typecheck` across `macos` (`arm64-apple-macosx27.2`), `ios` (`arm64-apple-ios27.2-simulator`), or `both` (verifying both `#if os(macOS)` and `#if os(iOS)` branches).
    3. `swift_hover` (`hover`): Symbol-name-anchored `textDocument/hover` (auto-resolving exact UTF-16 column offsets on `line ± 3`, including across surrogate-pair Unicode/emoji literals and leading-dot member syntax) for compiler-inferred types and `@MainActor` / `Sendable` isolation.
    4. `swift_definition` (`definition`): Symbol-name-anchored `textDocument/definition`, `typeDefinition`, and `implementation` navigation with inline target source snippets.
    5. `swift_references` (`references`): Symbol-name-anchored `textDocument/references` across the workspace `IndexStoreDB` with 1-line call-site previews and cold-index warnings.
    6. `swift_symbols` (`symbols`): Hierarchical file outlines (`textDocument/documentSymbol`) and workspace symbol search (`workspace/symbol`).
    7. `swift_sdk_interface` (`sdk`): Direct search and extraction of public declarations and `@available(macOS 27..., iOS 27..., *)` attributes from installed Xcode `.swiftinterface` files (`SwiftUI` + `SwiftUICore`, `AppKit`, `UIKit`, `Observation`, `Foundation` + `FoundationEssentials`, `FoundationModels`, `Metal`, `SwiftData`), filtering out Mac Catalyst (`macabi`) headers on macOS and ranking exact primary type declarations at `#1`.
  - **Two-Tier Execution Engine (`SourceKitLspSession` + `swiftc -dump-ast` Sandbox Fallback)**: Runs persistent `xcrun sourcekit-lsp` (`--scratch-path /tmp/swift-lsp-scratch -Xswiftc -module-cache-path -Xswiftc /tmp/swift-lsp-module-cache`) in Tier 1, detects `SOURCEKITD FATAL ERROR: Service is invalid` on `stderr` in `<5ms` inside Mach-restricted sandboxes, and automatically falls back to multi-file `xcrun swiftc -dump-ast` / `-typecheck` in Tier 2.
  - **Progressive-Disclosure Reference Suite (`references/`) & Unit Tests (`tests/`)**: Ships [`sourcekit-lsp-and-indexing.md`](skills/swift-lsp/skills/swift-lsp/references/sourcekit-lsp-and-indexing.md), [`dual-sdk-macos-ios-27.md`](skills/swift-lsp/skills/swift-lsp/references/dual-sdk-macos-ios-27.md), [`swift6-concurrency-diagnostics.md`](skills/swift-lsp/skills/swift-lsp/references/swift6-concurrency-diagnostics.md), `--self-test` (17 assertions including a mock `sourcekit-lsp` JSON-RPC + MCP stdio round-trip), and `tests/test_sourcekit_mcp.py` (7 unit + live Swift 6.4.2 / SDK 27.2 integration tests).

## [0.33.0] - 2026-11-05

### Added

- **`omni-flash-prompting` (`v0.1.0` — Structured Prompting, Storyboard Choreography & Deterministic Linter/Compiler for Gemini Omni 1.2 Flash)**:
  - Added [`skills/omni-flash-prompting/`](skills/omni-flash-prompting/) for **Google Antigravity**, **Claude Code**, **Gemini CLI**, and **Gemini Spark**, targeting **Google Gemini Omni 1.2 Flash (`gemini-omni-1.2-flash`)** on the Gemini Interactions API.
  - **5 Operational Modes (`SKILL.md`)**:
    1. `generate`: Assembles the **6-Layer Cinematic Spec** for native `3s–15s` video generation (`1s` increments, +50% ceiling over 1.1)—covering single-shot continuity locks vs. multi-shot rhythms, subject/costume/packaging micro-detail, `[0-5s] / [5-10s] / [10-15s]` timecode beat choreography, continuous FPV/orbital camera trajectories, `"quoted"` on-screen typography, and inline audio/negative guardrails.
    2. `edit`: Enforces the **Minimal Delta + Anchor Rule** (`[Imperative Target Modification] + "Keep everything else the same."`) to eliminate over-description drift, paired with the **Audio Stream Gate** (preserving existing audio vs. mandatory `ffmpeg -an` audio stripping to force full soundtrack regeneration).
    3. `extend`: Crafts `3s–10s` per-turn horizon extensions (up to `30s–40s` total using the final `10s` as context) with the **Prompt-Only Extension Unlock** (omitting `task="extend"` so `<IMAGE_REF_0..5>` and `<VIDEO_REF_0..2>` can inject new characters and motion into extended timelines) and relative `0s` timecode alignment.
    4. `multiturn`: Choreographs the **720p Stateful Draft (\$0.07/s, -30% vs. 1.1) $\rightarrow$ Conversational `previous_interaction_id` Refine $\rightarrow$ 1080p/4K `URI` Upscale Loop**, including multi-turn voice/dialogue extension rules.
    5. `lint`: Audits draft prompts and configs against 12 Gemini Omni 1.2 Flash failure modes (`R01`–`R12`).
  - **Progressive-Disclosure Reference Suite (`references/`)**: Ships [`prompt-architecture-and-tags.md`](skills/omni-flash-prompting/skills/omni-flash-prompting/references/prompt-architecture-and-tags.md), [`editing-extension-and-multiturn.md`](skills/omni-flash-prompting/skills/omni-flash-prompting/references/editing-extension-and-multiturn.md), and [`domain-prompt-playbooks.md`](skills/omni-flash-prompting/skills/omni-flash-prompting/references/domain-prompt-playbooks.md) (8 production playbooks).
  - **Zero-Dependency Stdlib CLI (`scripts/omni_prompt.py`)**: Provides `compile` (role-tagged prompt + `google-genai` Interactions API Python snippet), `lint` (12-rule validator), `cost` (draft-to-upscale budget & 30% savings calculator), and `--self-test`.

## [0.32.2] - 2026-11-05

### Changed

- **`heylook-provider` (`v0.23.2` $\rightarrow$ `v0.23.3`, verified against `heylookitsanllm 2.0.242`)**:
  - Updated [`embeddings.md`](skills/heylook-provider/skills/heylook-provider/references/embeddings.md): documented `engine.embedding.video_windows` (`{max_seconds, sampling, default_sampling}`) and `engine.embedding.limits` (`{items, blocks_per_item, text_chars, media_bytes: {image, audio, video}, request_media_bytes}`), MLX windowed video embeddings (`windows: {seconds?, sampling?: "content"|"fps"}` on a video block and `data[].windows: [{start, end, frame_times, embedding}]`), and the `256 MiB` video block and total request media limits.
  - Updated [`wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md): updated `sampler_defaults` on `/v1/models` to the flat map shape (`enable_thinking` matching `thinking_default`), set `engine.image` to `null` in the discovery example, and noted that interleaved `text` and `image` blocks in a user message preserve their order on both engines.
  - Updated [`older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md) and [`routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md): added version boundaries for `2.0.33` (`sampler_defaults` flattening), `2.0.207` (interleaved MLX user-turn images), and `2.0.233`/`2.0.236`/`2.0.238` (windowed video embeddings, `256 MiB` video cap, and `engine.embedding.limits`), plus `POST /v1/admin/models/{id}/reload[?warm=true]` load-setting body notes.
- **Antigravity Marketplace & CLI/App Installation Docs (`README.md`, `GEMINI.md`, and `skills/*/README.md`)**:
  - Updated installation and plugin management instructions across [`README.md`](README.md), [`GEMINI.md`](GEMINI.md), and all plugin `README.md` files to match the latest [Google Antigravity Marketplace documentation](https://antigravity.google/docs/marketplace/), covering shell `agy plugin` commands (`install`, `list [--json]`, `enable`, `disable`, `uninstall`, `validate --strict`, and `@antigravity-plugins-official`), interactive TUI `/plugin` (alias `/plugins`) **Installed** / **Discover** tabs and inline `/plugin` slash commands, and Antigravity App **Customizations $\rightarrow$ Marketplace / Installed** workflows with automatic cross-surface synchronization.

## [0.32.1] - 2026-11-04

### Changed

- **`heylook-provider` (`v0.23.1` $\rightarrow$ `v0.23.2`, verified against `heylookitsanllm 2.0.224`)**:
  - Updated [`routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md): `POST /v1/conversations/{id}/generate/reasoning-end` now answers `{"signalled": 1, "conversation_id"}`, matching the request route's shape.
  - Updated [`wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md): clarified that the streamed "omitted, never null" rule covers `performance`'s own top-level keys only, while nested `cache` and `speculative` carry `null` in both modes for fields that do not apply.
- **`README.md` & `GEMINI.md`**: Condensed the repository catalog, installation commands, and validation instructions; removed duplicate version copies in `skills/heylook-provider/README.md` and `GEMINI.md` so `plugin.json` and `SKILL.md` (`metadata.verified_against`) remain the single sources of truth.
- **Cross-Vendor `SKILL.md` & Manifest Schema Alignment**: Trimmed `SKILL.md` frontmatter `description` fields in `epistemic-fork` and `hypothetical-diff` under the 1,024-character Agent Skills spec cap, removed angle brackets and added explicit `Use when...` triggers in `video-understanding`, and trimmed `plugin.json` descriptions in `epistemic-fork` and `hypothetical-diff` under the 500-character limit so all 7 skills pass `skill-maintain validate --all --strict --verbose` with zero errors and zero warnings.

## [0.32.0] - 2026-11-04

### Added

- **`heylook-provider` (`v0.23.1` — Local Apple Silicon Multimodal LLM Server Integration & Capability Probe, verified against `heylookitsanllm 2.0.223`)**:
  - Ported [`skills/heylook-provider/`](skills/heylook-provider/) from `fb-claude-skills` for **Google Antigravity**, **Gemini CLI**, **Gemini Spark**, and **Claude Code**.
  - **Core `/v1/messages` & Single-User Local Server Contract (`SKILL.md`)**: Covers runtime model discovery against install-local model IDs (`/v1/models` and `/v1/capabilities`), capability and `engine` fact gating (`context.length`, `thinking.depth.values`, `decoding.request_fields`), handling late streaming refusals (`event: error` with `invalid_request_error`), client-side image downscaling and `/v1/models/{id}/image-plan`, optional `max_tokens` cascade semantics, `503` + `Retry-After` queue backpressure, pre-warming via `POST /v1/models/{id}/load`, per-request `X-Request-ID` cancellation (`DELETE /v1/requests/{id}`) and early thinking termination (`POST /v1/requests/{id}/reasoning-end`), and `generation_duration_ms` throughput telemetry.
  - **Progressive-Disclosure Reference Suite (`references/`)**: Ships [`wire_reference.md`](skills/heylook-provider/skills/heylook-provider/references/wire_reference.md), [`older_servers.md`](skills/heylook-provider/skills/heylook-provider/references/older_servers.md), [`openai_wire.md`](skills/heylook-provider/skills/heylook-provider/references/openai_wire.md), [`embeddings.md`](skills/heylook-provider/skills/heylook-provider/references/embeddings.md) (`POST /v1/embeddings`), [`routes.md`](skills/heylook-provider/skills/heylook-provider/references/routes.md) (including the `/v1/conversations` store and `/v1/presets`), [`gemini_migration.md`](skills/heylook-provider/skills/heylook-provider/references/gemini_migration.md) (field-by-field mapping and 5 provider-abstraction seams alongside Gemini `generateContent`), and [`client_recipes.md`](skills/heylook-provider/skills/heylook-provider/references/client_recipes.md) (verified Python/TypeScript streaming clients and Pillow/sharp resize recipes).
  - **Zero-Dependency Capability Probe CLI (`scripts/probe.py`) & Test Suite (`tests/`)**: Resolves served models, providers, context lengths, thinking-depth vocabularies, and capabilities from a live server (`--base`, `--need`, `--json`, `--api-key`), backed by 43 unit tests in `tests/test_probe.py` and `tests/test_image_recipe.py`.

## [0.31.0] - 2026-10-28

### Added

- **`epistemic-fork` (`v0.1.0` — Specification & Judgment Matrix Engine based on Herdağdelen, Joren, & Tamkin 2026)**:
  - Added [`skills/epistemic-fork/`](skills/epistemic-fork/) for **Google Antigravity**, **Claude Code**, and **Gemini Spark**, operationalizing the empirical findings of *"Who's Aligned to Whom? How AI Agents Shape Experts' Research Judgment Calls"* across ML/video pipelines, software architecture, empirical data science, and strategy—with **zero hidden background automation**.
  - **4 Explicit User-Controlled Modes**:
    1. `matrix`: Partitions tasks into **Layer 1 (Verifiable Hygiene)** vs. **Layer 2 (Underdetermined Judgment Axes $d_1 \dots d_k$)** and renders the **6-Column Contrastive Judgment & Sensitivity Matrix** supporting $N$-way, continuous, and hybrid options alongside **Level-2 structural worldviews**, **failure modes**, **discriminating observable diagnostics**, and **marginal leverage ($\Delta$)**.
    2. `sweep`: Parameterizes upstream forks and decomposes **Marginal Fork Leverage ($\Delta_j$)**, single-factor variance share ($R^2_j$), and decision-band crossings (`ABOVE_BAND`, `BELOW_BAND`, `INSIDE_BAND`, `STRADDLES_BAND`).
    3. `lock`: Enforces a **Zero-Advocacy Execution Lock** when the user declares a specification—preserving the agent's 55%-to-6% objective procedural bug reduction while blocking unsolicited prior pushback, "sensitivity check" demotions, and competing baseline anchoring.
    4. `audit`: Runs a strict **Two-Pass Audit** separating **Pass 1 (`[HYGIENE AUDIT]`)** objective bugs from **Pass 2 (`[ANTIPODAL & PROVENANCE AUDIT]`)** silent defaults (`AI_SILENT_DEFAULT`), the steelmanned **Antipodal Configuration ($\overline{L}$)**, and an in-chat **Decision Provenance Map**.
  - **Bundled Zero-Dependency CLI (`scripts/spec_matrix.py`)**: Includes `sweep` (Cartesian/fractional grid generator and marginal leverage / $R^2$ decomposition), `scan-defaults` (AST + regex scanner for hardcoded thresholds, weights, filters, estimators, and signature defaults), `lint-neutrality` (detector for asymmetric first-person advocacy or sensitivity-check demotion), and `--self-test`.

## [0.30.0] - 2026-10-28

### Added

- **`video-understanding` (`v0.1.0` — Progressive-Disclosure Video, Image & Audio Understanding Router + CLI Toolkit)**:
  - Added [`skills/video-understanding/`](skills/video-understanding/) for **Google Antigravity**, **Claude Code**, and **Gemini Spark** with a strict **Rule 0 Native-First Gate** (`$0` API spend via `read_file` on `.1fps` frame-held companions, `<100 MB` clips, and local image crops first; escalating to `gemini-api` only for capabilities the harness cannot perform natively).
  - **Self-Contained CLI Helper (`scripts/gemini_media.py`)**:
    1. `encode-1fps`: Encodes any video (or `[--first..--last]` frame span) into `<80 MB` `<stem>.1fps.<first:05d>-<last:05d>.mp4` companions (`-r 1`, muted, optional `--burn-frame-numbers`) for deterministic `1:1` frame alignment in `read_file` at `$0` API spend.
    2. `crop`: Crops pixel (`--box x1,y1,x2,y2`) or normalized `0..1000` (`--box-1000 ymin,xmin,ymax,xmax`) image regions to a local PNG for `$0` native `read_file` inspection.
    3. `boxes`: Runs `0..1000` `box_2d` (`[ymin, xmin, ymax, xmax]`) and polygon `mask` (`[[x, y], ...]`) grounding, descaling to exact pixel coordinates (`box_xyxy_px` and `box_ltwh_px`) on the image's canvas and optionally matching against local `.json` or bit-packed `.npz` detections (`--match-boxes`, `IoU >= 0.50`).
    4. `slice`: Runs server-side `[first..last]` frame-span slicing (`start_offset` / `end_offset` in seconds) at native FPS (auto-probed via `ffprobe` or `--fps`) in high-resolution static mode.
    5. `agentic-video`: Runs opt-in `"processing": "agentic"` timeline navigation on `>100 MB` single-canvas videos or mixed `agentic` + `static` (`--compare-clip`) continuity queries while mechanically refusing multi-panel (`*_STACKED*` / `.1fps.`) strips.
    6. `zoom`: Runs Agentic Vision (`tools: [{"type": "code_execution"}]` + `"resolution": "ultra_high"`) on dense contact sheets and diagnostic grids.
    7. `transcribe-spans`: Runs audio or multimodal (`--visual-speakers`) speaker transcription and converts `MM:SS.mmm` timestamps into inclusive `[start_frame, end_frame]` spans.
    8. `--self-test`: Deterministic offline unit and `--dry-run` payload validation suite.

## [0.29.0] - 2026-10-28

### Changed

- **`sparring-partner` (`v0.1.2`) and `council-of-rivals` (`v0.1.2`)**: Removed remaining cross-vocabulary and residual phrasing from `hypothetical-diff` across `SKILL.md`, `references/`, and plugin `README.md` files (replacing `Instant Replay Diff` / `diff` blocks in `sparring-partner` with native `Pivotal Turn Replay (What You Said -> The Unlock Line)`, replacing `conserved trade-off` / `L3`/`L0` zoom-ladder terminology with native negotiation terms, and tightening the opening and closing sections of `council-of-rivals`). Synced version strings in `README.md` and `GEMINI.md`.

## [0.28.0] - 2026-10-19

### Changed

- **`council-of-rivals` (`v0.1.1`) and `sparring-partner` (`v0.1.1`)**: Decoupled skills from each other. Removed all cross-skill links, handoff controls, "suite loop" sections, and comparison tables from `SKILL.md`, references, and plugin READMEs; each skill is now fully standalone and can be chained by the user via progressive disclosure. `hypothetical-diff` (`v0.3.0`) required no changes.
- **`GEMINI.md` / `AGENTS.md`**: Added a "Skill Independence" rule forbidding direct cross-skill entanglement unless the user explicitly requests it.
- **`README.md`**: Reframed the "Simulation & Decision Suite" section as independent plugins.

## [0.27.0] - 2026-10-18

### Added

- **`council-of-rivals` (`v0.1.0` — Adversarial Multi-Persona Collision Arena & Double-Crux Extractor)**:
  - Added [`skills/council-of-rivals/`](skills/council-of-rivals/) for **Google Antigravity** and **Gemini Spark** as the third orthogonal pillar of the simulation & reasoning suite alongside `hypothetical-diff` (3rd-person state-transition blueprint) and `sparring-partner` (1st-person 1-on-1 flight simulator).
  - **Incompatible-Incentive Casting & Direct Cross-Examination**: Casts 3–5 conflicting minds with mutually exclusive objective functions and zero-tolerance boundaries in any user-set tone, forbids lukewarm consensus, and forces rivals to quote and attack each other's load-bearing premises in Round 2.
  - **Double-Crux Extraction ($\mathcal{C}$) & Subagent Fan-Out**: Distills every collision into an **Uncontested Bedrock**, explicit **"If/Then Flip Conditions"** (separating Empirical Cruxes from Value Cruxes), and a **24-Hour Decisive Test**; supports parallel isolated subagent fan-out (`invoke_subagent`) in Antigravity and ships with [`references/rival-panels-and-archetypes.md`](skills/council-of-rivals/skills/council-of-rivals/references/rival-panels-and-archetypes.md) (12 domain panels) and [`references/crux-extraction-and-protocols.md`](skills/council-of-rivals/skills/council-of-rivals/references/crux-extraction-and-protocols.md).

## [0.26.0] - 2026-10-18

### Added

- **`sparring-partner` (`v0.1.0` — Live In-Character Roleplay & Flight Simulator)**:
  - Added [`skills/sparring-partner/`](skills/sparring-partner/) as an orthogonal companion to `hypothetical-diff` for **Google Antigravity** and **Gemini Spark**: whereas `hypothetical-diff` previews a 3rd-person Before/After delta upfront, `sparring-partner` runs a **1st-person, turn-by-turn live simulation under Fog of War**.
  - **The Sealed Envelope (Zero-Spoiler Hidden State)**: At Turn 0, silently locks the counterparty's secret walk-away/BATNA, unspoken political or personal fear, Red-Button Triggers (`Trust -2`), Green-Key Unlocks (`Trust +2`), and live `Trust (5/10)` / `Patience (5/5)` meters—preventing sycophantic AI cave-ins and holding all hidden cards until the debrief.
  - **5 Difficulty Levels (`L1 Warm-Up` $\leftrightarrow$ `L5 Kobayashi Maru`) & Live Ring Controls**: Supports any user-set tone or persona with mid-round controls (`"Time-out / Coach"`, `"Rewind Turn X"`, `"Swap Seats"`, `"Dial up to L4"`, `"Debrief"`).
  - **Flight-Recorder Debrief & References**: Unseals the Hidden Counterparty Card, prints a turn-by-turn `Trust`/`Patience` flight recorder, highlights what was left on the table, and renders an **Instant Replay Diff** (`--- What You Said` vs. `+++ The Unlock Line`). Ships with [`references/counterparty-archetypes.md`](skills/sparring-partner/skills/sparring-partner/references/counterparty-archetypes.md) (12 blueprints) and [`references/hidden-state-and-debrief.md`](skills/sparring-partner/skills/sparring-partner/references/hidden-state-and-debrief.md).

## [0.25.0] - 2026-10-18

### Added

- **`hypothetical-diff` (`v0.3.0` — Multi-Granularity Simulation Engine)**:
  - Added the **4-Axis Granularity Space ($\mathcal{G} = \langle \text{Scale}, \text{Time}, \text{Fidelity}, \text{Lens} \rangle$)** and the **5-Level Structural Zoom Ladder (`L0` Atomic/Sub-second $\leftrightarrow$ `L4` Macro/Era)** so any scenario, dialogue, habit, policy, strategy, or system can be simulated and zoomed continuously across resolutions.
  - Added [`references/simulation-engine.md`](skills/hypothetical-diff/skills/hypothetical-diff/references/simulation-engine.md) with four multi-granularity simulation archetypes:
    1. **Telescoping Zoom Diff (`L3 Macro` $\rightarrow$ `L2 Meso` $\rightarrow$ `L0 Micro`)**: Links 1-to-5-year goals directly down to Tuesday 07:15 AM micro-cues and enforces the **Cross-Scale Conservation Law** (detecting *"Macro Ambition / Micro Starvation"* mismatches).
    2. **Turn-by-Turn Rally State Machines (`Turn 1` $\rightarrow$ `Turn 2` $\rightarrow$ `Turn 3`)**: Simulates multi-turn negotiations, sales objections, interviews, and difficult conversations comparing the *Default Derailment Path (`-`)* vs. *Calibrated Steering Path (`+`)* with spoken lines, subtext, and emotional temperature deltas ($\Delta \text{Temp}$).
    3. **Multi-Horizon Temporal Compounding & Inversion Diffs (`+10m | +2wk | +6mo | +3yr`)**: Exposes sign flips between short-term relief traps and long-term compounding choices.
    4. **Monte Carlo Branching Envelopes & Curveball Perturbations (`Base Case 60% | Upside 20% | Murphy's Law Tail-Risk 20% + Pre-Emptive Hedge`)**: Replaces single-line projections with probability envelopes and minimum-cost pre-emptive hedges.
  - Added **Multi-Perspective Simultaneous Lens Diffing** (*Proposer*, *Skeptical Counterparty*, *Silent Bystander*, *Future-You*) and the **Interactive Simulation Controller** (`Zoom In`, `Zoom Out`, `Step +1 Turn/Yr`, `Curveball`, `Shift Tone/Lens`, `Mix & Match Hunks`).

## [0.24.0] - 2026-10-18

### Changed

- **`path-privacy` (`v0.22.0`, wrapper template `t5`)**:
  - **Unified Dual-Manifest Plugin Tree**: Added `.claude-plugin/plugin.json` (`v0.22.0`) and `hooks/hooks.json` alongside Antigravity's root `plugin.json` and `hooks.json` so the entire `skills/path-privacy/` directory is 100% byte-for-byte identical across `fb-gemini-plugins` and Claude Code plugin repositories.
  - **Cross-Harness Version Resolution in Git Hooks (`t5`)**: Updated `install-git-hooks.sh` (`WRAPPER_TEMPLATE_VERSION=5`) so generated `.git/hooks/pre-commit` and `.git/hooks/commit-msg` wrappers score all readable candidate scripts across both Antigravity (`~/.gemini/config/plugins/...`, `~/.gemini/antigravity-cli/plugins/...`) and Claude Code (`~/.claude/plugins/cache/...`) by `(wrapper_template_version, plugin_semver, is_frozen)` and execute the newest installed copy on the machine.
  - **Cross-Harness Drift Diagnostics (`--doctor` & `SessionStart`)**: `install-git-hooks.sh --doctor` now checks dual-manifest version parity and compares installed Antigravity and Claude Code plugin copies on disk, flagging lagging caches with the exact sync command; `path-privacy-session-start.sh` now names the lagging harness when hooks are ahead of the running plugin.
  - **Peer & Cache Synchronizer (`scripts/sync-peer.sh`)**: Added `sync-peer.sh` (`--check`, `--apply --peer <dir>`, `--install`) to verify and synchronize peer repository checkouts and local `~/.gemini` / `~/.claude` installed plugin caches in a single step.

## [0.23.0] - 2026-10-17

### Changed

- **`hypothetical-diff` (`v0.2.0`)**:
  - Added **`simulate` mode** (6 operational modes total: `search`, `align`, `decide`, `diagnose`, `ensemble`, `simulate`) and the **Universal Tone, Voice & Persona Engine**, allowing any scenario, rewrite, dialogue, or counterfactual to be simulated in any user-specified tone (e.g., warm therapist, brutal VC partner, calm senior peer, Socratic tutor, Hemingway minimalist, deadpan roast) while preserving `--- Before` / `+++ After` structural rigor and conservation laws.
  - Expanded everyday **non-coding domains and playbooks** (`references/domain-playbooks.md` and `SKILL.md` to 12 playbooks):
    - **Difficult Conversations, Negotiation & Relationships**: Spoken/written script + unspoken subtext + simulated counterparty reaction diffs.
    - **Learning, Research & Unlearning**: Intuitive Misconception $\rightarrow$ Expert Mental Model diffs with real-world **Prediction Flips**.
    - **Creative Writing, Storytelling & Speeches**: Show-Don't-Tell sensory diffs, narrative beat diffs, and Multi-Tone Dial ensembles.
    - **Habits, Personal Life, Health & Travel Itineraries**: Environment friction diffs, Low-Energy Tuesday fallbacks, and strict Time/Budget/Physical Energy conservation.
    - **Policy, Economics, History & Society**: 1st-, 2nd- (Goodhart/Loophole adaptation), and 3rd-Order Equilibrium Ripple Diffs ($\hat{\Delta}^{(1)} \rightarrow \hat{\Delta}^{(2)} \rightarrow \hat{\Delta}^{(3)}$).
  - Added **Interactive Hunk Staging ("Mix-and-Match Menu")**: Pairs numbered semantic hunks (`[Hunk 1]`, `[Hunk 2]`, ...) with `ask_question` (`is_multi_select: true`) in Antigravity and 1-line Mix-and-Match Ballots (`A1 + B2`) in Gemini Spark.
  - Expanded `references/hyde-theory-and-patterns.md` with formal sections on Higher-Order Ripple Diffs, Orthogonal Tone & Persona Projection ($\hat{\Delta}_{\text{tone}}$), and Interactive Hunk Algebra.

## [0.22.0] - 2026-10-17

### Changed

- **Antigravity App, CLI & Marketplace Alignment**:
  - Removed duplicate `.agents/skills/` symlinks so `.agents/plugins.json` serves as the single workspace discovery source without registering skills twice in the system prompt.
  - Added 128x128 square SVG icons (`assets/logo.svg` + `"logo": "assets/logo.svg"` in `plugin.json`) for both `hypothetical-diff` (`v0.1.1`) and `path-privacy` (`v0.21.0`) for Antigravity App and Marketplace cards.
  - Expanded `GEMINI.md` with complete, live-verified specifications for Antigravity plugins (`plugin.json`), lifecycle hooks (`hooks.json`), skills (`SKILL.md`), MCP servers and connectors (`mcp_config.json` with `serverUrl`, ADC/OAuth, and eager tools), rules (`rules/AGENTS.md` and `rules/*.md` frontmatter triggers), custom subagents (`agents/<name>.md`), and managed sidecars (`sidecars/<name>/sidecar.json`).
- **`path-privacy` (`v0.21.0`, wrapper template `t4`)**:
  - Updated `install-git-hooks.sh` (`WRAPPER_TEMPLATE_VERSION=4`) so generated `.git/hooks/` wrappers also resolve fallback scripts from `~/.gemini/antigravity-cli/plugins/` and Marketplace hash-named plugin directories (`~/.gemini/config/plugins/*/`).
  - Added `GIT_CONFIG_GLOBAL=/dev/null` fallback across `path-privacy` scripts and hooks when `git` commands run inside the Antigravity Terminal Sandbox and encounter an unreadable `[include]` file in `~/.gitconfig` (such as `~/.gitconfig.local`).
  - Updated `_name_guard.sh` (`pp_name_regex`) to check repo, global, and `--no-includes ~/.gitconfig` `user.name` values so setting a one-word handle in `.git/config` does not disable full-name protection when `~/.gitconfig` holds a multi-word full name.

## [0.21.0] - 2026-10-17

### Added

- **`hypothetical-diff` (`v0.1.0`)**:
  - Added universal **Hypothetical Diff (HyDiff)** plugin and skill (`skills/hypothetical-diff/`) inspired by **HyDE** (*Hypothetical Document Embeddings*, Gao et al., ACL 2023), generalized from static documents ($\hat{d}$) to state transitions ($\hat{\Delta} = \text{After} - \text{Before}$) across any domain (writing, contracts/policy, strategy, calendars/operations, spreadsheets/finance, research/debugging, and code).
  - Designed for dual-platform compatibility across **Google Antigravity** (`agy` CLI & App via `plugin.json` and progressive disclosure) and **Gemini Spark** (self-contained `SKILL.md` with line-1 YAML frontmatter for single-file upload/paste in `Customize > Skills`, Canvas, or ZIP bundle upload).
  - Defined five operational modes (`search`, `align`, `decide`, `diagnose`, `ensemble`), universal domain diff notations, the **Conservation Law of Finite Systems** ($\sum \Delta = 0$), and reference playbooks (`references/domain-playbooks.md` and `references/hyde-theory-and-patterns.md`).

## [0.20.0] - 2026-10-17

### Added

- **Repository Initialization (`fb-gemini-plugins`)**:
  - Configured repository structure for Google Antigravity CLI (`v1.4.0+`) and Antigravity App (`v2.24.0+`).
  - Added `GEMINI.md` (and `AGENTS.md` symlink) with Antigravity plugin conventions and path-privacy rules.
- **`path-privacy` (`v0.20.0`)**:
  - Ported and adapted `path-privacy` (`v0.19.0` from `fb-claude-skills`) as a native Antigravity plugin (`skills/path-privacy/plugin.json` + root `skills/path-privacy/hooks.json`).
  - **Dual-harness `PreToolUse` hook (`hooks/path-privacy-pre-tool-use.sh`)**:
    - Supports Antigravity tools (`write_to_file`, `replace_file_content`, `multi_replace_file_content`, `run_command`) alongside Claude Code tools (`Write`, `Edit`, `Bash`).
    - Auto-rewrites in-repo absolute paths to repo-relative paths across `CodeContent`, `ReplacementContent`, and `ReplacementChunks` via Antigravity's `overwrite` response field.
    - Explicitly exempts Antigravity conversation artifact and scratch files (`artifactDirectoryPath` and `/.gemini/antigravity*/brain/`).
    - Hard-blocks (`{"decision": "deny"}`) external paths (`/Users/<user>/...`, `/home/<user>/...`, `~/...`) and the git `user.name` full name.
  - **Dual-harness `SessionStart` hook (`hooks/path-privacy-session-start.sh`)**:
    - Auto-detects Antigravity `workspacePaths`/`conversationId` input, stays silent (`{}`) when git hooks are current, automatically refreshes stale git hook wrappers, and emits `injectSteps` system notices when hooks are missing, refreshed, stale, or ahead.
  - **Git hook installer (`scripts/install-git-hooks.sh`)**:
    - Bumped `WRAPPER_TEMPLATE_VERSION=3` to resolve scripts from `~/.gemini/config/plugins/path-privacy`, local `fb-gemini-plugins` or `fb-claude-skills` checkouts, or `~/.claude/plugins/cache`.
  - Validated with `agy plugin validate skills/path-privacy --strict --json` (0 findings, 1 skill, 1 hook).
