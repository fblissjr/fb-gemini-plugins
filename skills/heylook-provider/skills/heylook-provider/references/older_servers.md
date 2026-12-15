# Older heylook servers

SKILL.md and `wire_reference.md` state current behaviour, as of the version in
SKILL.md's frontmatter. This file holds every version boundary they no longer
carry. Read `server_version` from `/v1/capabilities`, then read only the
entries above that version: each one names what a server below it does
differently. A client that must support a range of servers handles every arm
the range spans.

## Payload conformance

- **Before 1.79.39** the image block was flat (`source_type` on the block,
  nested `source` a 422), the thinking field was `text` only, and
  `stop_reason` was `"stop"` / `"length"`. The flat image spelling is still
  accepted, and thinking blocks still carry `text` alongside `thinking`.
- **Through 1.79.40** the unreachable `error` stop reason was still declared.
  Nothing could emit it, so no client needs a branch for it.
- **Through 1.79.40** the nested `source` was validator-only, so that
  version's `/openapi.json` rejects the spelling SKILL.md recommends even
  though the server accepts it.
- **Through 1.79.40** a nested `source` sent alongside explicit `null` flat
  fields (what a generated or `model_dump()`-based client emits) was a 422
  saying `source_type` is required. Serialize with `exclude_none` against
  those builds.
- **At or below 1.79.41** a media block with `source_type` but no `data` and
  no `url` passed validation and was dropped during conversion: the request
  succeeded, the text survived, and the model never saw the image. 1.79.42
  makes it a 422 naming the missing field. On 1.79.41 a set flat field also
  suppressed the whole nested object. Against older servers no status code
  reveals a dropped image, so if a vision answer describes nothing, check the
  block's payload.
- **Before 2.0.40** the output block union also declared `hidden_states`, and
  hidden-states and embeddings routes existed.
- **Before 2.0.121** an image that could not be decoded was silently replaced
  rather than refused. **Before 2.0.128** MLX accepted a local file path as an
  image source. **Before 2.0.207** the MLX vision adapter hoisted every image
  block in a user turn ahead of the concatenated text rather than preserving
  interleaved text and image order.

## Request fields

- **1.79.49** removed `include_performance`; it never controlled anything.
- **1.79.74** removed `logprobs`, `top_logprobs` and the `heylook_logprobs`
  SSE event. The 422 naming the removal is reachable only **from 1.79.79**;
  on 1.79.74-1.79.78 the key is dropped in silence and the request answers
  200.
- **Before 2.0.23** gguf had no vendor rung in the sampler cascade: a request
  omitting `top_k` resolved to the server floor, not to the GGUF header's
  `general.sampling.*` value. Same client code, different output.
- **Before 2.0.30** a `sampler` field named a bundle from
  `/v1/capabilities` → `samplers.available`, and models had a
  `default_sampler`. From 2.0.30 `sampler` and `preset` are a 422 and the
  `samplers` key is gone.
- **Before 2.0.38** `show_special_tokens: true` returned declared special
  tokens instead of stripping them. From 2.0.38 it is a 422.
- **Before 2.0.45** the server floor for `max_tokens` was 4096; it is now
  16384.
- **Before 2.0.50** `enable_thinking`, `max_new_tokens` and `system_prompt`
  were dropped silently (a 200 with the cascade default). **Before 2.0.86**
  the same held for `chat_template_kwargs`. Now each is a 422 naming the
  field to send.
- **Before 2.0.64** `vision_tokens` capped the visual token budget per image.
  On 2.0.64 through 2.0.177 it is accepted and ignored, so a client still
  sending it gets no cap and no error. From 2.0.178 it is a 422.
- **Before 2.0.91** `thinking` was a bool only; the object form and
  `budget_tokens` arrived in 2.0.91.
- **Before 2.0.95** `reasoning_effort` was validated against the union of
  every served model's values, so a value wrong for the chosen model reached
  the chat template and could come back as a 500. From 2.0.95 it is the
  template's own vocabulary, and an unoffered value is a 400 before any
  stream opens. `engine.thinking.depth.off` arrived in 2.0.159.
- **Before 2.0.148** `stream_options` was declared; it has always been read by
  nothing and is now ignored.
- **Before 2.0.150** a request with no `model` fell back to a loaded or
  default model. It is now a 400 listing the ids.
- **Before 2.0.151** `stop_sequences` was ignored with no error, so generation
  ran past it and `stop_reason: "stop_sequence"` could not occur. `tools` and
  `tool_choice` were dropped silently before `2.0.151`, refused with `422` on
  `2.0.151` through `2.0.282`, and supported engine-neutrally (MLX + GGUF,
  gated on the `"tools"` capability) from **2.0.283**.
- **Before 2.0.316** combining `thinking: false` with a non-off
  `reasoning_effort` on strict templates (e.g. Qwen4) returned `200` and failed
  mid-stream with a Jinja `TemplateError` instead of answering `400` pre-stream.
- **Before 2.0.155** there was no `response_format`: prompt for the shape and
  parse defensively. **Before 2.0.181** gguf passed the schema to
  llama-server as its top-level `json_schema`, which clashed with some
  templates' reasoning grammar and answered 400 "Failed to initialize
  samplers" where the same schema now works.
- **Before 2.0.181** the documented rule was that `budget_tokens` without the
  `thinking_budget` capability is a 400; the server never did that outside MLX
  harmony models.

## Usage and telemetry

- **Before 1.79.54** the two rates inside `performance` were declared required
  while the stream never sent them, and `kv_cache_bytes`, `queue_wait_ms` and
  `draft_acceptance` were sent on the stream while the schema declared none of
  them, so a generated client dropped them silently. 1.79.55 filtered emitted
  keys to the declared set.
- **Through 1.79.57** the two modes disagreed per field:
  - `total_duration_ms` included queue wait and load non-streaming and
    excluded both streaming. From 1.79.58 it is replaced by
    `request_duration_ms` (includes) and `generation_duration_ms` (excludes).
    Against an older server, read it as `request_duration_ms` non-streaming
    and `generation_duration_ms` streaming.
  - Non-streaming `prompt_tps` was `0.0` when unmeasured; never read it as a
    measured zero.
  - Non-streaming `generation_tps` was synthesized from tokens over elapsed
    time when the engine reported none.
  - The stream also carried `draft_tokens` and `draft_accepted`.
- **Before 1.79.50** non-streaming `performance` on MLX lacked
  `peak_memory_gb`.
- **On 1.79.58** `generation_duration_ms` still contained the queue wait; net
  it out with `queue_wait_ms`. That release also emitted `queue_wait_ms: 0.0`
  unconditionally, which meant nothing on gguf and meant "produced nothing" on
  MLX. From 1.79.59 absent means not measured.
- **Before 2.0.78** `usage.input_tokens` was the whole prompt, and there was
  no `cache_read_input_tokens`, `performance.cache` or `performance.speculative`
  (`draft_acceptance` stood in for the latter until then). From 2.0.78 the
  whole prompt is `input_tokens + cache_read_input_tokens`. **Before 2.0.81**
  `performance` also carried `kv_cache_bytes`.
- **Before 2.0.64** `thinking_duration_ms` and `content_duration_ms` were
  streaming-only.
- **Before 2.0.183** a non-streaming run with no tokens answered
  `performance: null`, while the stream carried its two durations.
- **Before 2.0.91** non-streaming `usage.thinking_tokens` and
  `content_tokens` were not filled.

## Streaming

- **Before 2.0.13** a gguf decode failure was an empty success: the run ended
  `end_turn` with empty `content` and no error. Treat a zero-token `end_turn`
  on gguf as a possible failure on those builds. From 2.0.13 it is a 500
  non-streaming and an in-band `api_error` streaming.
- **Before 2.0.55** image requests reported no prefill progress, and before
  2.0.59 they could not be cancelled mid-prefill.

## Capability gating and discovery

- **Before 1.79.43** MLX's `vision` capability came from the checkpoint's own
  `config.json` while the refusal came from the model as loaded, so a
  hand-made variant could advertise `vision` and then refuse it. Since 1.79.43
  one resolver answers both.
- `thinking_default` arrived in **1.79.63**, a top-level `context_length` in
  **1.79.65**, and `sampler_defaults` in **2.0.21** (gguf values corrected in
  2.0.25; nested `{"off": {...}, "on": {...}}` until **2.0.33**, when removing
  the thinking anti-loop overlay collapsed it to one flat object).
- **Before 2.0.18** a vision-capable MLX model accepted an image on a
  non-user turn and mlx-vlm silently moved it to the last user turn.
- **Before 2.0.73** a row carried top-level `context_length`,
  `context_running` and `effective_loader`, and `provider` could be
  `mlx_embedding`. From 2.0.73 they are `engine.context.length`,
  `engine.context.running` and `engine.runtime`, each a fact read at `.value`.
- **Before 2.0.91** there was no `thinking_budget` capability. **Before
  2.0.95** gguf's `thinking` capability did not come from the template in
  force.
- **Before 2.0.101** there was no `image-plan` route.
- **Before 2.0.147** a gguf model advertised `vision` from a declared modality
  without a projector, which llama-server cannot serve.
- **Before 2.0.163** rows had no `sampler_sources`.
- `engine.thinking.depth.off` arrived in 2.0.159; the schema's own
  description of `engine.thinking` omitted it until 2.0.179.
- **Before 2.0.204** there were no embedding models and no `embedding`
  capability or `engine.embedding` slot. The route came back in a commit that
  did not bump the version past 2.0.204, so treat 2.0.205 as the first build
  that is sure to have it, or probe for `engine.embedding`.
- **Before 2.0.216** `engine.template` had no `caps`.
- **Before 2.0.233** `/v1/embeddings` had no windowed video embeddings
  (`windows` on a video block and `engine.embedding.video_windows`). **Before
  2.0.236** video blocks were capped at 32 MiB (64 MiB request media total)
  instead of 256 MiB. **Before 2.0.238** `engine.embedding` carried no
  `limits` object. **On 2.0.233 through 2.0.242** `windows.sampling` defaulted
  to `"content"` (4 fps candidate decode) instead of `"fps"`, and `"content"`
  did not scale its frame budget down on windows shorter than `max_frames / fps`.
- **Before 2.0.254** `GET/PUT/DELETE /v1/admin/models/{id}/chat-template` had
  no `engine_gaps` report for unsupported `llama-server` Jinja methods.
- **Before 2.0.252** MLX's prefix cache used mlx-vlm's fixed `min(8 GiB, 10%)`
  cap instead of `APC_MEMORY_SHARE` of the Metal working set. **Before
  2.0.255** MLX vision requests silently dropped system-prompt prefix
  caching, `user_only` prompts had no coarse interior checkpoints, and
  `APC_CHECKPOINT_ENTRIES` was smaller than `32`.
- **Before 2.0.258** (`2.0.261` for full `engine.decoding.runner` /
  `cow_prefix` reporting) MLX ran solely on `BatchGenerator` + upstream APC,
  without heylook's thin `B=1` CoW prefix cache or `image_reuse: true` on
  plain-KV vision models.

## Access

- **Before 2.0.123** the server sent CORS headers, so a browser page on
  another origin could call it.
- **Before 2.0.127** `HEYLOOK_API_KEY` (`Authorization: Bearer`) gated some
  inference routes, plus `/v1/models/{id}/load` and `DELETE /v1/requests/{id}`;
  loopback was exempt unless `HEYLOOK_API_KEY_ENFORCE_LOOPBACK=true`.
  Discovery was never gated.
- **Before 2.0.137** there was no Host check, so no 403 for a DNS name.
- **On 2.0.127 through 2.0.262** there was no server-wide API key gate, no
  `/health` route, and no `/login` session cookie: only `HEYLOOK_ADMIN_TOKEN`
  existed on admin routes. **2.0.263** added the single ASGI
  `AccessGateMiddleware` (`HEYLOOK_API_KEY` or mode-`0600`
  `<HOME>/.heylook/api_key`, accepting `x-api-key`, `Authorization: Bearer`, or
  `heylook_session` with zero IP exemptions).
- **Before 2.0.264** state-changing `Origin` / `Sec-Fetch-Site` checks ran only
  on cookie-authenticated requests (so an open local server on loopback could
  receive cross-tab browser `POST`s without a CORS preflight), and responses did
  not carry `Content-Security-Policy: frame-ancestors 'self'`. From **2.0.264**
  both run unconditionally regardless of whether an API key is configured.

## Removed routes

- **1.79.66** removed `/v1/chat/completions` and
  `/v1/batch/chat/completions` (see `openai_wire.md`).
- **2.0.40** removed `/v1/hidden_states*` and the old mean-pooling
  `/v1/embeddings`; the current `/v1/embeddings` (`embeddings.md`) is a
  different operation that arrived with 2.0.204 (see Capability gating).
- **2.0.364** removed `/v1/notebooks` (and `#/notebook`) and narrowed
  `POST /v1/data/clear` to return `{conversations_deleted}` only.

## Cancellation and request ids

- **Before 1.79.44** there is no `DELETE /v1/requests/{request_id}`, and
  `/v1/messages` ignored `X-Request-ID` and generated its own.
- **On 1.79.44 and 1.79.45** the non-streaming response did not echo
  `X-Request-ID`, so a client could not tell its id had been rejected.
- **Through 1.79.51** a malformed id on DELETE answered 404, not 422.
- **Before 2.0.182** a request was registered for cancelling only after its
  model loaded, so a DELETE during a cold load answered 404 as if the run had
  already finished, and the run went ahead. Against those servers, load the
  model first (`/load`) or repeat the DELETE until the call returns.
- **Before 2.0.181** a conversation message write or delete during a
  generation answered 409 with a bare `detail`; only a second `generate` had
  the `generation_in_progress` envelope.
- **Before 2.0.138** the busy 503 and 4xx responses carried no
  `X-Request-ID` echo (2.0.141 completed the rest).
- **Before 2.0.215** there was no way to end thinking early: neither
  `POST /v1/requests/{id}/reasoning-end` nor the conversation route existed
  (absent from those servers' `/openapi.json`). Cap thinking up front with
  `thinking.budget_tokens` instead.
- **Before 2.0.216** there was no `GET /v1/admin/config/logs`.

## Model load and residency

- **Before 1.79.48** the load route was `/v1/admin/models/{id}/load` behind
  the admin token. It moved to `/v1/models/{id}/load`; the admin URL answers
  405 on newer servers.
- **Through 1.79.52** busy on the load route came back as a **500** carrying
  the `MODEL_BUSY` token in `detail`; key on that token against those builds.
  From 1.79.53 busy is a 503 with `Retry-After`.
- **Before 2.0.178** a load that failed with a bare `ValueError` answered 400
  on the load route (500 on `/v1/messages`), so a 400 there did not always
  mean an unknown id.
- **Before 2.0.49** MLX and gguf models could be resident together; from
  2.0.49 loading one engine family evicts the other.
- **Before 2.0.189** a gguf load failure said only that llama-server exited,
  with its output not captured, so there was no cause to show.

## Stored params and speculative decoding

- **Before 2.0.184** `params` on a conversation, notebook or preset accepted
  any JSON object, so `top_p: "high"` was stored and then failed every
  generation on that document. Validate client-side against those servers.
- **Before 2.0.187** MLX had no drafter: `engine.speculative` held no drafter
  there and `performance.speculative` came from gguf only.
- **Before 2.0.223** an MLX request with a thinking budget ran undrafted;
  from 2.0.223 it drafts and the budget still holds.
- **Before 2.0.246** there was no per-model `draft_max_context` cutoff for
  MLX speculative decoding.
- **Before 2.0.249** non-greedy MLX MTP requests did not use lossless
  Leviathan rejection sampling.
- **Before 2.0.250** `presence_penalty` and `repetition_penalty` ran undrafted
  on MLX `mtp` drafters; from `2.0.250` they draft on `mtp` (still undrafted
  on non-MTP drafters such as `dflash`).
- **On 2.0.258 through 2.0.261** MLX `b1_runner` passed its standby
  `end_thinking_criteria` (`thinking_budget=0`) to `MTPBatch.step` whenever
  `thinking_budget_tokens` was unset, immediately closing the thinking block on
  MTP-drafted requests without an upfront budget (fixed in **2.0.262**, along
  with full forced-closer draining on non-drafting `end_reasoning`).
- **On 2.0.258 through 2.0.266** disconnecting mid-stream on MLX could falsely
  quarantine a healthy worker thread under an AnyIO cancel scope or leave lazy
  cache slice views bound to a dead thread-local Metal stream
  (`There is no Stream(gpu, N) in current thread`), and non-streaming
  `/v1/messages` ran on `asyncio.to_thread` rather than the pinned worker
  (fixed in **2.0.267**, with unified `detach_for_cache` and physical CoW
  backing-buffer byte deduplication in **2.0.268**).
- **Before 2.0.269** `b1_runner` ran MLX MTP through `MTPBatch`: post-EOS
  tokens could pollute hybrid recurrent `ArraysCache` and drop `[prompt + gen]`
  prefix caching on mid-round EOS stops, stateful 1-layer drafters (such as
  Qwen 3.8 MTP) did not persist warm KV across turns, and MLX drafter discovery
  did not scan nested `<model>/mtp/` or quantized `*-MTP-<quant>` folders. From
  **2.0.269**, owned `SpeculativeSession` + `StatefulDrafterPrefiller` clamp
  before commit, persist drafter KV, and add Gemma 4 maskless SWA drafting
  (followed by heylook's owned Qwen 3.5 / 3.8 runtime and warm text-only suffix
  embeddings in **2.0.271**).
- **Before 2.0.283** the server-side conversation/preset/notebook store was
  backed by DuckDB rather than SQLite (WAL).
- **Before 2.0.286** HuggingFace training-only `{%- generation %}` /
  `{%- endgeneration %}` Jinja tags caused template detection to return
  `engine.thinking: null` until stripped in `chat_template.heylook.jinja`.
- **Before 2.0.312** there were no native `/v1/audio/transcriptions` or
  `/v1/audio/speech` routes (`endpoints.audio_*` absent from `/v1/capabilities`).
- **Before 2.0.317** `/v1/audio/speech` did not support `instruct` or the
  `tts_instruct` capability.
- **Before 2.0.318** there was no `/v1/audio/voices` named voice registry, no
  bounded TTS sampling knobs (`language`, `temperature`, `top_p`,
  `repetition_penalty`, `streaming_interval`), and no `warm_vision=true` query
  parameter on `POST /v1/models/{id}/load`.
- **Before 2.0.319** remote `http(s)` image URLs on `/v1/messages` had no SSRF
  private-IP / 25 MiB cap, `POST /login` had no per-peer `429` rate limit, and
  responses did not include `X-Content-Type-Options: nosniff`,
  `Referrer-Policy: same-origin`, or `X-Accel-Buffering: no`. Safe `?next=`
  login redirect preservation arrived in **2.0.333**.
- **Before 2.0.321** `nemotron_asr` STT checkpoints were not recognized.
- **Before 2.0.322** (`2.0.324` for in-flight cancel and eager `warm=false`
  preload) there was no `coreai-ane` (`heylook-coreai-worker`) Apple Neural
  Engine STT backend.
- **Before 2.0.336** `mlx-audio` required the optional `[audio]` extra
  (`uv sync --extra audio`); from **2.0.336** it is a direct macOS dependency.
- **Before 2.0.337** MLX `cohere_asr` / `cohere_asr_v2` STT checkpoints were
  not recognized; **2.0.338** added `.mlmodelc` CoreML ANE speech bundle
  recognition (`coreai_cohere_asr_v2`).
- **Before 2.0.340** `performance.decoding` (`DecodingInfo`: `layer_contrast`,
  `layer_contrast_ref_layer`, `loop_contrast`, `cot_thermostat_scale`,
  `draft_blocked`) did not exist.
- **Before 2.0.341** Qwen3-TTS `CustomVoice` and `VoiceDesign` had no
  `TalkerPrefixCache` (capacity raised from `32` to `96` in **2.0.342**), no
  compiled 15-step code predictor, and no eager 1-frame chunk-1 streaming.
- **Before 2.0.343** there was no `heylook presets sync` CLI.
- **Before 2.0.344** uvicorn used a 5 s HTTP keep-alive timeout (raised to 65 s
  in **2.0.344** and `130` s in **2.0.345** to outlast Caddy's 120 s proxy
  keep-alive).
- **Before 2.0.346** MLX `b1_runner` keyed KV prefixes and vision features by
  the whole-request image list, so adding or swapping an image in a later turn
  always triggered a full `new_image_set` miss and re-encoded every image; from
  **2.0.346**, prefix-scoped APC media hashing (`PrefixMediaSalt`),
  image-bearing suffix restore, per-image `VisionFeatureCache`, and
  `performance.cache.{vision_cached_images, vision_total_images}` ship on
  Qwen3.5, Qwen4, and Gemma 4.
- **Before 2.0.347** top-level `system` accepted strings only (no
  `"system_media"` capability or `TextBlock | ImageBlock` list), there was no
  `POST /v1/cache/warm` (`messages: []` or `open_final_user_turn: true`), no
  `engine.vision` geometry object on `/v1/models`, and no SQLite `system_media`
  on conversations/notebooks/presets or `/system-media/{media_id}` routes.
- **Before 2.0.348** MLX always ran PIL resize passes even on patch-aligned
  frames, `POST /v1/models/{id}/image-plan` did not accept `max_tokens` (nor
  return `recommended` / `recommended_tokens`), and JSON/ZIP preset
  export/import did not carry portable base64 `system_media`.
- **Before 2.0.349** `/v1/messages` and `/v1/cache/warm` did not accept
  user-turn `type: "video"` blocks (`frames` zero-MP4 bursts or `base64`/`url`
  clips), `/v1/models` had no `"video"` capability or
  `engine.vision.supports_video`, and `/v1/conversations/{id}/media/{media_id}`
  did not support HTTP `Range` (`206 Partial Content`).
- **Before 2.0.350** all `/v1/embeddings` models ran on GPU (`mlx` or `gguf`)
  and shared the LLM LRU and FIFO gate; from **2.0.350**, standalone CoreML ANE
  `EmbeddingGemma 2` bundles (`engine.runtime.value == "coreai-ane"`,
  `engine.embedding.compute == "ane"`) run through isolated non-evicting
  `CoreAIRouter` alongside CoreAI ANE STT.
- **Before 2.0.351** `Qwen3-TTS` `CustomVoice` checkpoints did not support
  `voice_cloning` / `/v1/audio/voices` alongside `tts_instruct` (requiring a
  separate `Base` model reload for cloned voices), `engine.audio` did not split
  `builtin_voices` vs `registered_voices`, and non-streaming ICL WAV cloning on
  `Base` had a `ref_codes` frame-layout transpose bug.
- **Before 2.0.353** `/v1/audio/speech` did not accept `prosody` (`dict[str,
  float]`) and `/v1/models` had no `"tts_prosody"` capability or
  `engine.audio.{supports_prosody, prosody_axes, prosody_source}`.
- **Before 2.0.354** MLX had no bounded post-activity `MetalKeepAlive`
  (`engine.settings.metal_keep_alive`, `HEYLOOK_MLX_METAL_KEEP_ALIVE_S`), so
  multi-second idle pauses between turns could hit Apple Silicon Metal
  residency ramp-down; **2.0.354** also added Qwen4 `T <= 256` PLE fast path,
  media-prefix pure-text suffix embedding (`qwen_media_suffix_only`), and
  `QSAKVCache` indexer-key restoration.
- **Before 2.0.356** `layer_contrast` (DoLa) also contrasted inside open
  `<think>...</think>` reasoning spans rather than passing through until
  visible answer tokens.
- **Before 2.0.357** `heylook presets sync|import --bundled` (13 bundled
  settings-only starter presets) did not exist.
- **Before 2.0.358** `POST /v1/audio/speech` did not emit the
  `X-Audio-Voice-Cache` response header (`prefix_hit | prefix_miss | hit | miss
  | na`) and did not accept `prosody_end` for intra-clause prosody trajectories.
- **Before 2.0.362** `heylook presets sync` did not forward `system_media`
  through the CLI store or differentiate `--sync-params` (preserving stored
  params on raw `.md` prompt files) from `--reset-params`.
- **Before 2.0.363** `POST /v1/audio/transcriptions` did not return the
  stateless `acoustics` object (`rms_db`, `peak_db`, `voiced_s`,
  `voiced_ratio`, `pause_ratio`, `f0_median_hz`, `f0_iqr_st`, `hf_lf_db`,
  `words_per_sec`), and `POST /v1/embeddings` `VideoWindows` did not accept
  overlapping `stride` or advertise `supports_stride` / `max_windows` (`256`)
  across MLX and CoreAI ANE.
- **Before 2.0.368** `GET /v1/models` did not advertise `"steering"` or
  `engine.steering` (`{source, pack, axes, min_weight, max_weight, layers,
  apply_in_thinking}`), `/v1/messages` and stored `SamplerParams` did not
  accept per-request multi-axis `steering: dict[str, float]` (`[-2.0, 2.0]`),
  and `performance.decoding` did not echo `steering`.
- **Before 2.0.372** CoreML ANE `EmbeddingGemma 2` text towers used a single
  fixed sequence bucket (e.g. `512` tokens / `3.0` s `video_windows.max_seconds`)
  rather than multi-function `seq_128..seq_2048` routing (`max_input_tokens:
  2048`, `video_windows.max_seconds: 13.0`).
- **Before 2.0.373** `POST /v1/audio/speech` with `prosody` applied a `0.25`
  prefill delta on `tts_eos` with `frames_per_text_token = 3.2` and no
  text-scaled `max_tokens` safety cap (which could stretch short clauses under
  stacked `amused` + `warm` / `energetic` on sensitive voices like `ryan`).
- **Before 2.0.375** unsteered `CustomVoice` / `VoiceDesign` TTS runs did not
  share the text-scaled `max_tokens` EOS guardrail added for prosody-steered
  runs in `2.0.373`.
- **Before 2.0.376** `heylook_steering_axes_v1` only supported `post_layer`
  injection (no `pre_gr_write_attn` write site for Qwen4 EGV packs), and
  `DecodingInfo` still carried the retired `weight_patch_scale` field.
- **Before 2.0.377** the 10 bundled creative presets pinned a positive `top_k`
  instead of `top_k: 0`.
- **Before 2.0.378** `GET /v1/ui/applets` did not exist, `/login` exempted four
  static assets instead of six (before `/css/tokens.css` and
  `/css/primitives.css`), and browser `Accept: text/html` requests to `/api/*`
  could receive an HTML login redirect instead of JSON `401`.
- **Before 2.0.380** `/loom` and `/loom.html` served a standalone HTML page
  rather than returning `307` -> `/#/loom`, and `/api/applets/anatomy/runs*`
  did not exist on the main server.
- **Before 2.0.383** `/api/applets/anatomy/status` and
  `POST /api/applets/anatomy/capture` (resident-model live anatomy capture) did
  not exist.
- **Before 2.0.384** `DELETE /api/applets/anatomy/runs/{run_id}` did not exist.
- **Before 2.0.386** `b1_runner` only skipped full-prompt `get_input_embeddings`
  on pure-text suffixes after cached media on `get_rope_index` VLMs
  (`qwen_media_suffix_only`), not non-`get_rope_index` VLMs such as Gemma 4
  (`non_rope_media_suffix_only`), and stochastic Leviathan MTP runs sorted/scattered
  full-vocab tensors even when `top_k > 0`.
- **Before 2.0.387** MLX `thinking.budget_tokens` always hard-closed on the exact
  budget token rather than closing gracefully on a sentence/paragraph boundary
  within the final 15% of budgets `>= 32` (`GracefulThinkingBudgetCriteria`).
- **Before 2.0.388** undrafted `T=1` Gemma 4 MoE decode (e.g. `layer_contrast`
  or `response_format` turns) ran upstream `gather_qmm` rather than the fused
  two-launch Metal `Experts` kernel, and `build_egv_steering_pack.py` only
  targeted 4-stream `pre_gr_write_attn` models rather than single-stream
  `post_layer` checkpoints.
- **Before 2.0.390** `GET /v1/capabilities` returned an `optimizations` key
  reporting `orjson` availability (removed when `orjson` was dropped for stdlib
  `json`).
- **Before 2.0.391–2.0.393** `seed` was unbounded (`0..4294967294` since
  `2.0.391`), embedding media and TTS `ref_audio` URLs bypassed the SSRF guard,
  Tailscale `100.64.0.0/10` CGNAT targets were allowed (refused since `2.0.392`,
  with a `120` s total download deadline since `2.0.393`), and mid-stream TTS
  worker errors could terminate the chunked HTTP response cleanly instead of
  aborting it.
- **Before 2.0.400** docs and OpenAPI descriptions stated MLX
  `thinking.budget_tokens` was never exceeded; hard closes follow
  `budget_tokens + 1` thinking tokens (matching `mlx-vlm`).
- **2.0.368 to 2.0.402** MLX checkpoints with a `steering_axes/` pack
  advertised `"steering"` and `engine.steering`, and `cot_thermostat_path`
  existed on `MLXModelConfig`. Both were removed in `2.0.403`; `steering` on
  `/v1/messages` is now a `422` retired field (TTS `prosody` on `/v1/audio/speech`
  is unaffected).
- **Before 2.0.410** the CoreAI ANE proxy path in `POST /v1/embeddings` did not
  run `validate_embedding_result` to reject non-finite (`NaN`/`Inf`), zero-norm,
  or wrong-width worker vectors with HTTP `500`.
- **Before 2.0.411–2.0.412** loaded `Qwen3-TTS` models could still advertise
  static sidecar `voice_cloning`/`tts_prosody` capabilities on `/v1/models` and
  silently drop `prosody` (or answer `422`) if the runtime overlay,
  `speaker_encoder` graft, or prosody pack failed to bind at load; `2.0.411+`
  reflects actual bound capabilities on loaded `/v1/models` rows and answers
  `503` when an unbound feature is requested, and `2.0.412` guards every
  upstream attribute the overlay calls (`QWEN3_TTS_REQUIRED_ATTRS`).
- **Before 2.0.413** `POST /v1/embeddings` did not accept top-level
  `vision_tokens` (or advertise `engine.embedding.vision_tokens`), did not
  support sliding `audio_windows` (`windows` on audio blocks and
  `engine.embedding.audio_windows`), and did not convert transient Metal/ANE OOM
  errors into retryable HTTP `503` with `Retry-After` (in `2.0.415`, MLX OOM
  cache cleanup runs on the pinned worker thread under `_gen_gate` and ANE OOMs
  leave MLX untouched).
- **Before 2.0.418** `coreai-ane` `EmbeddingGemma 2` AudioANE Conformer causal
  masking had a 13-key off-by-one (`<= 12` instead of `< 12` past keys) and
  zero-frame video decodes in `/v1/embeddings` were unguarded.
- **Before 2.0.419** per-model `model.heylook.toml` defaults did not accept
  `thinking_budget_tokens` or `repetition_context_size`, `thinking.budget_tokens:
  0` returned `422` (`ge=1`) rather than acting as the explicit uncap sentinel,
  and `preset_id` on `/v1/messages` was silently ignored rather than refused
  with `422`. On `/v1/presets`, presets had no `external_key`, `seeded_sha256`,
  `prompt_sha256`, or `prompt_mode` fields, and `GET /v1/presets/{id_or_key}`,
  `POST /v1/presets/sync`, `POST /v1/presets/resolve`, and
  `GET /v1/presets/{id_or_key}/resolve` did not exist (requiring clients to
  list `GET /v1/presets` and expand presets client-side); bundled creative
  presets also pinned `top_p: 0.95` and omitted thinking budgets on
  `creative-brainstorm`, `creative-storyteller-fast`, and
  `creative-plotted-noir`.
- **Before 2.0.420** `coreai-ane` `EmbeddingGemma 2` Vision used 6 static aspect
  buckets (`4:3`/`3:2`, `1:1`, `3:4`/`2:3`) rather than 10 buckets covering
  exact 16:9 (`384x720`, `576x1056`) and 9:16 (`720x384`, `1056x576`) inputs.
- **Before 2.0.421** MLX `b1_runner` did not run `DFlash` / `DFlash2` drafters
  with `PrefixCacheStore` persistence and penalties, non-greedy verification
  used single-step Leviathan rather than Sun et al. lossless block verification,
  Qwen4 MoE lacked pure-JIT fused kernels and QSA short-context skip, and Qwen4
  thinking / streaming XML `<tool_call>` parsers lacked `allow_open` /
  `strip_leading_open` guards and line-anchored XML scanning.
- **Before 2.0.422** MLX `seed` mutated global `mx.random.seed` rather than
  using stateless per-request `mx.random.key`, wide-vocab `top_k`/`top_p`/`min_p`
  lacked 2-stage Metal `top_k` + top-512 sparse `top_p` + zero-sort `min_p`,
  mid-prefill aborts discarded completed prefill chunks instead of retaining
  them in `PrefixCacheStore`, hybrid recurrent models lacked automatic
  next-turn/agent-step prefix checkpoints (`common_prefix - 1`), and
  `GET`/`HEAD /health` always returned `200 {"status": "ok"}` without `503
  {"status": "stalled"}` active-worker stall detection
  (`HEYLOOK_WORKER_STALL_SECONDS`).
- **Before 2.0.424** `POST /v1/audio/speech` did not accept `seed` (strict
  `extra="forbid"` returned `422`); omit `seed` when targeting earlier servers.
- **Before 2.0.425** `POST /v1/audio/speech` did not accept `top_k`,
  `subtalker_temperature`, `subtalker_top_k`, or `subtalker_top_p` (strict
  `extra="forbid"` returned `422`); the 15-step Code Predictor always inherited
  Talker `temperature` / `top_k` / `top_p`.
- **Before 2.0.426** `CustomVoice` `x_vector_only` cloning passed raw
  `load_audio` waveforms straight into ECAPA-TDNN in a single pass without
  server-side edge-silence trimming, active-speech RMS normalization, or
  multi-segment averaging on clips `> 8 s`; clients targeting earlier builds
  should pre-trim and RMS-normalize reference WAVs to `-18..-16 dBFS` themselves.
- **Before 2.0.428** `Base` ICL cloning still passed raw `ref_audio` straight
  into ECAPA-TDNN for `speaker_embed` (without the pre-ECAPA-TDNN silence trim,
  `-18 dBFS` active-speech RMS normalization, and `> 8 s` multi-segment
  averaging introduced for `CustomVoice` in `2.0.426`); `2.0.428+` shares that
  conditioning with `Base` ICL's `speaker_embed` branch while keeping `ref_codes`
  and vocoder priming on the unmodified waveform.
- **Before 2.0.429** (`2.0.432` for `orphan_min_age_seconds` and `413` store
  quotas) named TTS voices were stored per-model inside `<model_dir>/voices/`
  rather than the model-agnostic content-addressed `data/voices/` + SQLite
  `voices` registry, `GET /v1/audio/voices` and global `DELETE
  /v1/audio/voices/{name}` did not exist, `POST /v1/audio/voices` had no
  `owner_app` or upload `acoustics`, and `GET /v1/admin/storage` / `POST
  /v1/admin/storage/prune` did not exist.
- **Before 2.0.433** (`2.0.437` for `/` namespace delimiters alongside `:`)
  presets had no `composition` recipes or server-derived `kind`/`namespace`
  fields, `GET /v1/presets` had no `?kind=`/`?namespace=` filters,
  `/v1/presets/resolve` did not return `resolved_system_prompt`,
  `resolved_system_media`, or `resolved_params` (nor accept `inline_media`),
  and conversations had no `applied_preset_ids` stack.
- **Before 2.0.438** `/v1/presets/resolve` and `/v1/conversations/{id}/generate`
  dropped `system_media` on vision models lacking native `"system_media"`
  template support (such as Gemma 4 or GGUF VLMs) rather than reporting
  `system_media_placement: "first_user"` and hoisting images onto Turn 1 with
  MLX APC prefix checkpointing.
- **Before 2.0.448** `GET /v1/presets/schema` did not exist, `POST
  /v1/presets/resolve` required `model` and did not return resolution trace
  fields (`system_segments`, `param_sources`, `shadowed`, `resolved_tags`),
  and presets had no `tags`, `channels`, `?tag=` filter, or `"media"` kind.
- **Before 2.0.456** composable add-on presets reported `kind: "lens"` (and
  `?kind=lens`) rather than `kind: "addon"`.
- **Before 2.0.458** `performance.sampling` (`{values, sources, dropped?}`
  effective-settings receipt on `/v1/messages` and `message_stop.performance`)
  was not emitted.
- **Before 2.0.460** server-side `GET /v1/presets/export` and
  `POST /v1/presets/import` did not exist (clients serialized/parsed preset
  JSON/Markdown/ZIP files locally or called `POST /v1/presets/sync`).
