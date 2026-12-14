# Embeddings

`POST /v1/embeddings` is a separate operation from generation: non-streaming,
one pooled vector per input item, served by embedding models across three
runtimes (`mlx`, `gguf`, or isolated non-evicting `coreai-ane` Apple Neural
Engine bundles) with one request schema. Shapes are in the running server's
`/openapi.json`; heylook's own contract is `docs/frontend_v3_spec.md` §4
("Embeddings") and `docs/api_integration.md` §10 in the heylook repo.

## Finding an embedding model

An embedding model's `/v1/models` row carries `engine.embedding` (null on a
chat model), and its `capabilities` list `embedding` plus the input
modalities it takes, with **no `chat`**. So:

- a chat selector filters on `chat`; an embedding selector on `embedding`
  (`probe.py --need embedding`);
- `/v1/messages` to an embedding model is a 400 (`Embedding models accept
  /v1/embeddings, not generation`), after the model loads.

`engine.embedding` holds what to send:

| Field | Use |
|---|---|
| `modalities` | Block types the model embeds (`text`, `image`, `audio`, `video` — derived from compiled `.mlmodelc` towers on `coreai-ane`) |
| `compute` | `"ane"` on non-evicting CoreML Apple Neural Engine bundles (`engine.runtime.value == "coreai-ane"`); absent on GPU MLX/gguf rows |
| `dimensions`, `native_dimensions` | Widths `dimensions` may take; the default width |
| `max_input_tokens` | The expanded item must fit; nothing is truncated (derived from compiled tower buckets on `coreai-ane`) |
| `prompts` | Prompt name to prefix, from the checkpoint's sentence-transformers config |
| `normalization` | `l2` |
| `video_audio` | `separate_audio_block`: a video embeds frames only |
| `video_windows` | MLX and CoreAI ANE video models (`null` on gguf or models without video): `{max_seconds, sampling, default_sampling, supports_stride, max_windows}` for windowed video embeddings (`max_seconds` clamped to compiled text bucket on `coreai-ane`) |
| `audio_windows` | MLX and CoreAI ANE audio models (`null` on gguf or models without audio): `{max_seconds, supports_stride, max_windows}` (`30.0`, `true`, `256`) for sliding windowed audio embeddings |
| `vision_tokens` | Supported per-image soft-token budgets (`[140, 280]` derived from compiled vision tower shapes on `coreai-ane`, `[70, 140, 280, 560, 1120]` on MLX `EmbeddingGemma 2`, `null` on gguf or image-less models) |
| `limits` | `{items, blocks_per_item, text_chars, media_bytes: {image, audio, video}, request_media_bytes}`, built from the schema the server enforces; read caps here rather than copying them |
| `load_profile` | gguf only: the context and batch it loads with |

Pick prompt names, widths, and limits from this object, never from an example.

## Request

```json
{
  "model": "<id whose row has engine.embedding>",
  "dimensions": 256,
  "input": [
    {"prompt_name": "SearchQuery",
     "content": [{"type": "text", "text": "a dog on a beach"}]},
    {"content": [{"type": "image", "source": {"type": "base64",
      "media_type": "image/jpeg", "data": "<base64, no data: prefix>"}}]},
    {"content": [{"type": "video", "windows": {"seconds": 32, "stride": 16, "sampling": "fps"},
      "source": {"type": "url", "media_type": "video/mp4", "url": "https://example.org/clip.mp4"}}]}
  ]
}
```

- `input` is a string, a list of strings, or a list of items. Each item is
  one vector, however many ordered blocks it holds; a list is a batch of
  independent vectors.
- Blocks are `text`, or `image` / `audio` / `video` with a nested `source`
  (`base64` with `data`, or `url` with an http(s) `url`). A video's
  soundtrack needs its own `audio` block.
- **Windowed video embeddings (MLX and CoreAI ANE; check `engine.embedding.video_windows`; gguf answers 400):**
  To search inside a long video, add `"windows": {}` (or
  `{"seconds": N, "stride": S, "sampling": "fps" | "content"}`) to its video
  block. `seconds` omitted defaults to `video_windows.max_seconds` (32 s on MLX
  EmbeddingGemma 2; clamped to the compiled text bucket on CoreAI ANE, e.g.
  13.0 s at 2048 tokens on `2.0.372+` multi-function bundles, 6.0 s at 1024, or
  3.0 s at 512); passing `seconds >
  video_windows.max_seconds` is a `400`. `stride` (`2.0.363+`, strict finite
  number `> 0`, non-boolean; `<= 0` or bool is a `422`) defaults to `seconds`
  (non-overlapping) and advances sliding windows without emitting a redundant
  truncated tail once a window reaches the clip end (`hi >= duration - 1e-6`).
  Exceeding `video_windows.max_windows` (`256`) answers `400`. `sampling`
  defaults to `"fps"` (`video_windows.default_sampling`); pass `"content"` to
  decode 4 fps candidates and keep evenly spaced anchors plus the frames least
  like them within the window's duration-scaled frame budget, catching brief
  moments a fixed 1 fps grid steps over. A windowed item must hold **only**
  that video block (`422` otherwise).
- **Windowed audio embeddings (MLX and CoreAI ANE; check `engine.embedding.audio_windows`; gguf answers 400):**
  Add `"windows": {}` (or `{"seconds": N, "stride": S}`) to an `audio` block to
  embed long clips past the `30.0 s` single-window ceiling. `seconds` defaults
  to `30.0` (max `audio_windows.max_seconds`); `stride` defaults to `seconds`;
  `sampling` is video-only and returns `422` on audio. Each window returns
  `frame_times: []`. Clips `<= 30 s` return the whole-clip vector as primary
  `embedding` (reusing window 0 if one window covers the clip); clips `> 30 s`
  return the L2-normalized mean of all window embeddings as primary `embedding`.
  A windowed item must hold **only** that audio block (`422` otherwise);
  `windows` on `image` or `text` blocks is a `422`. On MLX, `audio.windows`
  tail-pads slices to 640-sample (`40 ms`) SSCP stride multiples (matching
  `coreai-ane`), whereas non-windowed MLX audio runs upstream unpadded
  (`~0.987` cosine on a short ragged `1.3 s` clip; identical on exact 40 ms
  multiples) — avoid mixing windowed and non-windowed MLX vectors for short
  ragged clips inside the same index.
- **Capability-gated `vision_tokens`:** Pass top-level `"vision_tokens": 280`
  (or another value from `engine.embedding.vision_tokens`) to pin the per-image
  soft-token budget across resolutions or runtimes (for example forcing `280` on
  compact images on `coreai-ane` or `140` on MLX for cross-runtime alignment).
  Unsupported values answer `400`; bool/float/`<= 0` answer `422`.
- Omit `prompt_name` for no prefix; a named one is applied once, before the
  leading user block on both MLX and `coreai-ane` (matching
  `chat_template.jinja`, including media-first interleaved items like
  `[image, text]` or `[image, audio]`; `2.0.431+`). On `EmbeddingGemma 2`,
  `task:` prompt names (`SearchQuery`, `Document`, `Classification`,
  `Clustering`, `SentenceSimilarity`, etc.) belong on **text-only** items; omit
  `prompt_name` on single-media and interleaved multimodal items (`[image, audio]`,
  `[image, text]`, `[audio, text]`, `[image, audio, text]`, `[video, text]`) so
  the model sees raw multimodal layout without a text-only task prefix.
- **The body is strict.** Any field beyond `model`, `input`, `dimensions` and
  `vision_tokens` is a 422 (`extra_forbidden`), a sampler knob included. This is
  the reverse of `/v1/messages`, which ignores unknown fields.

## Response

`{model, dimensions, data: [{index, embedding, prompt_name, windows}], input_tokens,
request_id, elapsed_ms}`. Read `data` in `index` order. Vectors are truncated
to `dimensions`, then L2-normalized, so a dot product is a cosine similarity.
When `windows` was requested on a video block, the row keeps its whole-video
`embedding` and adds `windows: [{start, end, frame_times, embedding}]` (null
otherwise), one L2-normalized vector per consecutive window: rank windows
against a query to find the moment and seek to `start`.
Store the model id, engine, prompt name and width beside an index: equal
widths do not make two checkpoints, or the same weights on two engines,
interchangeable. The server stores neither inputs nor vectors.

## Errors

| Code | Condition |
|---|---|
| 401 | Server-wide access gate is enabled and `x-api-key` / `Authorization: Bearer` / session cookie is missing or invalid (`error.code = "auth_required"`) |
| 403 | Unknown `Host` header (`allowed_hosts` fix in `detail`), or cross-origin / `same-site` `POST` (`error.code = "csrf_rejected"`) |
| 404 | Unknown model id (the generation route says 400 for this) |
| 400 | A chat model sent here (`Model does not support embeddings`); a modality, width, `vision_tokens`, prompt name or `windows` (on gguf, `seconds > max_seconds`, or window count exceeding `max_windows` = 256) the model does not offer; literal media placeholder tokens (`<|image|>`, `<|video|>`, `<|audio|>`) in a text block paired with media; undecodable media; input over the context |
| 409 | Cancelled cooperatively |
| 422 | Schema violation, including any extra field, bool/non-positive `vision_tokens`, non-positive/boolean `windows.seconds` or `windows.stride`, `sampling` on audio `windows`, `windows` on an image/text block, or a windowed media item with other blocks |
| 503 | Queue full (`error.code = "model_overloaded"` + `Retry-After`), transient Metal/ANE OOM (MLX clears its cache on the worker; ANE returns `503` without touching MLX; both send `Retry-After`), or key file misconfigured (`error.code = "auth_misconfigured"`, do not retry) |
| 500 | Backend failure |

A failure is atomic: no partial result.

Limits (`engine.embedding.limits`, from `schema/embeddings.py` in the heylook
repo): 16 items, 32 blocks per item, 131072 characters per text block, 32 MiB
decoded per image or audio block, 256 MiB per video block, and 256 MiB of media
in total.

## Operations & Non-Evicting `coreai-ane` Embeddings

- **GPU embeddings (`mlx`, `gguf`)**: share the LLM load/eviction LRU and the
  single FIFO generation queue, so calling an MLX or gguf embedding model can
  evict a resident chat model and waits behind an active generation.
- **CoreML Apple Neural Engine embeddings (`coreai-ane`, `2.0.350+`)**:
  identified on `GET /v1/models` by `engine.runtime.value == "coreai-ane"` and
  `engine.embedding.compute == "ane"` (and advertised via
  `endpoints.embeddings.supports_coreai_ane` on `GET /v1/capabilities`). These
  run inside the isolated `CoreAIRouter` (`heylook-coreai-worker`, coexisting
  with CoreAI ANE STT in one worker without restarting):
  - **Zero LLM eviction or GPU contention**: `POST /v1/embeddings` and
    `POST /v1/models/{id}/load?warm=true` bypass `ModelRouter`'s LRU cache and
    `GenerationGate` completely.
  - **Strict selector for always-on sidecar workloads**: if your app runs
    continuous image/text embedding alongside an active LLM, hard-filter on
    `engine.runtime.value == "coreai-ane"` (and `engine.embedding.compute ==
    "ane"`) so discovery never accidentally picks an MLX/gguf embedding row and
    evicts the resident chat model (see `pick_ane_embedding_model` in
    `client_recipes.md`).
  - **Capabilities & cancellation**: `coreai-ane` `EmbeddingGemma 2` bundles
    embed `text`, `image`, `video` (including sliding `video_windows` with
    `stride` and `max_windows: 256` on `2.0.363+`, clamped to the compiled ANE
    text bucket's `max_seconds` — up to `2048` tokens / `13.0` s on `2.0.372+`
    multi-function `seq_128..seq_2048` bundles), and `audio` depending on
    compiled `.mlmodelc` towers on disk. Read `max_input_tokens` and
    `video_windows.max_seconds` dynamically from `/v1/models` rather than
    hardcoding legacy `512` / `3.0` limits. `DELETE /v1/requests/{id}` forwards
    cancellation to the worker (`499` -> HTTP `409`).
  - **Cross-runtime alignment (`vision_tokens` & aspect buckets):** Leaving
    `vision_tokens` unset lets compact `<= 720px` images (within the 140-token
    pixel budget) run in ANE's `140`-token bucket while MLX/GPU defaults to
    `280` tokens (`~0.977` cosine). Pinning a shared `vision_tokens` budget
    (e.g. `140` or `280`, chosen from the intersection of both hosts'
    `engine.embedding.vision_tokens`) brings FP16 CoreML ANE and BF16 MLX/CUDA
    into the same cosine space across text, audio, and bucket-matched images
    (`0.996–0.9999`). `coreai-ane` Vision compiles 10 static aspect buckets
    (`384x720`, `480x672`, `528x528`, `672x480`, `720x384` for `140`;
    `576x1056`, `672x960`, `768x768`, `960x672`, `1056x576` for `280` —
    covering 16:9 widescreen, 4:3/3:2, 1:1, 3:4/2:3, and 9:16 portrait),
    whereas MLX resizes to arbitrary 48 px-aligned aspect ratios: extreme
    non-bucket aspects (such as ultrawide `21:9` or tall `9:19.5` phone
    screenshots) stretch to the nearest ANE bucket. Pre-crop/aspect-normalize
    extreme ratios if heterogeneous failover must stay interchangeable, or key
    stored vectors by `(model_id, runtime, dimensions, vision_tokens)`.

Send a fresh `X-Request-ID` on every request; `DELETE /v1/requests/{id}`
cancels cooperatively across all runtimes, though a forward already executing
may finish first.

## Client best practices

- **Read limits from `engine.embedding.limits` dynamically.** Never hardcode
  `16` items or `256 MiB`. When planning base64 uploads, budget raw media bytes
  at ~75% of `limits.request_media_bytes` (about `192 MiB` raw for a `256 MiB`
  wire cap) so base64 expansion stays safely below the validator ceiling (see
  `client_recipes.md`, Multimodal embeddings).
- **Group text-only items into batches.** MLX embeds text-only items in a
  request as padded batch chunks up to `max_input_tokens`, whereas media items
  run one forward each (with cancellation checks between items). Sending text
  queries together avoids per-item round trips without hitting media caps.
- **Select `prompt_name` and `dimensions` from `engine.embedding`.** Check
  `engine.embedding.prompts` before passing `prompt_name`, and avoid attaching
  text-query prompt prefixes to pure-media items unless the checkpoint expects
  it (for example, `SearchQuery` on text queries vs `Document` or omitted
  `prompt_name` on media items). Matryoshka `dimensions` can be truncated at
  query time (`128`, `256`, `512`, `768`) without re-indexing stored 768-d
  vectors if your client slices and L2-normalizes locally.
- **Use `"fps"` for bulk indexing and `"content"` for short-event search.**
  `"fps"` is the default and decodes roughly a quarter as many frames; opt into
  `"content"` when searching long recordings for brief (<1 s) visual changes.
- **Embed video soundtracks separately.** Video blocks embed visual frames
  only (`video_audio: "separate_audio_block"`); add a separate `audio` block in
  a non-windowed item if spoken/audio similarity matters.
