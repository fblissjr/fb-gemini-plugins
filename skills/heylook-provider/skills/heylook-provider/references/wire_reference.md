# `/v1/messages` wire reference

HTTP errors, Access gate & browser guards, request IDs/cancelling, and discovery endpoints (`/v1/models`, `/v1/capabilities`, `image-plan`) live in `references/auth_and_discovery.md`.

Field, block, event and error reference for heylook's Messages endpoint, read
out of `src/heylook_llm/schema/messages.py`, `schema/responses.py`,
`content_blocks.py`, `messages_api.py`, `stop_sequences.py`,
`perf_collector.py` and `providers/contract.py`. The heylookitsanllm version it
states is in SKILL.md's frontmatter, one home for that number.

The live `/openapi.json` outranks this file: it is generated from the same
Pydantic models at boot. Use this for the shape and the reasoning; use the
schema to confirm a bound.

## Request body

```jsonc
{
  "model": "id from /v1/models",   // required in practice: absent is a 400 listing the ids
  "system": "top-level string",     // or [{type: "text"|"image", ...}] on models with "system_media"
  "messages": [ { "role": "user" | "assistant", "content": string | Block[] } ],

  // sampling: every one optional, absent = server cascade decides
  "max_tokens":              1024,  // > 0
  "temperature":             0.7,   // 0.0 .. 2.0
  "top_p":                   0.95,  // 0.0 .. 1.0
  "top_k":                   40,    // >= 0
  "min_p":                   0.05,  // 0.0 .. 1.0
  "top_n_sigma":             0.0,   // -1.0 .. 10.0 (0.0 off; -1.0 sentinel; pre-temp logit cutoff, lossless under drafting)
  "xtc_probability":         0.0,   // 0.0 .. 1.0 (MLX deterministic reply-only SS_XTC; GGUF coin-flip XTC)
  "xtc_threshold":           0.10,  // 0.0 .. 1.0 (> 0.5 disables exclusion)
  "repetition_penalty":      1.05,  // 0.1 .. 2.0
  "repetition_context_size": 64,    // >= 1
  "presence_penalty":        0.0,   // 0.0 .. 2.0
  "layer_contrast":          0.0,   // 0.0 .. 2.0 (4 native MLX families; passthrough inside <think>, disables speculative drafting while active)
  "seed":                    12345, // 0 .. 4294967294 (0xFFFFFFFE; 422 outside; stateless per-request mx.random.key on MLX 2.0.422+)

  // ending
  "stop_sequences":          ["\n\nUser:"],  // up to 16 strings, 1..256 chars each

  // thinking
  "thinking":                true,  // or {"type": "enabled"|"disabled", "budget_tokens": N, "prefix": "..."} (0 = uncap; prefix <= 4096 chars)
  "preserve_thinking":       true,  // optional tri-state bool controlling historical reasoning block replay
  "reasoning_effort":        "<a word from engine.thinking.depth.values>",
  "thinking_loop_guard":     "standard", // "off" | "standard" | "strict" (MLX models with "thinking_loop_guard" capability, incl. Muse 2.0.553+)

  // function tools (Anthropic's shape, gated on "tools" capability)
  "tools":                   [{ "name": "get_weather", "description": "...", "input_schema": { "type": "object", "properties": {} } }],
  "tool_choice":             { "type": "auto" },  // "auto" | "any" | "none" | {"type": "tool", "name": "..."}

  "cache_prompt":            true,        // false forces a cold prefill; leaves cached entries alone on MLX only (2.0.498+)
  "stream":                  true,
  "metadata":                {"k": "v"}   // string->string, passed through to the response
}
```

**Absent means the server cascade decides**, in four layers (later wins per field):

1. **Global floor**: `temperature: 1.0`, `top_p: 0.95`, `max_tokens: 16384`, and explicit off-switches (`top_k: 0`, `min_p: 0.0`, `repetition_penalty: 1.0`, `presence_penalty: 0.0`) so engine-specific defaults (like llama.cpp's `top_k = 40`) do not diverge on silent requests.
2. **Vendor metadata**: the model's own recommended `temperature`, `top_p`, and `top_k` (`generation_config.json` on MLX, the GGUF header's `general.sampling.*` block on gguf).
3. **Model config**: overrides stored in `heylook.toml` or `model.heylook.toml`, including per-model `thinking_budget_tokens` (`>= 1`) and `repetition_context_size` (`>= 1`) across both MLX and GGUF (per-request effect; `seed` and `system_prompt` are forbidden on model configs). Stored `thinking_budget_tokens` is silently dropped when thinking is off or unsupported.
4. **Request fields**: explicit non-null parameters sent in the `/v1/messages` body (passing `thinking.budget_tokens: 0` explicitly uncaps any inherited model default).

"Send what you have an opinion about, omit the rest" therefore means *use the
publisher's value*, not *use a generic default*. `max_tokens` is optional here,
unlike Anthropic's required field: a hard client-side default overrides the
model's configured floor on every request that had no opinion. Each `/v1/models`
row reports what a silent request resolves to (`sampler_defaults`) and which
layer each value came from (`sampler_sources`: `model | vendor | default`).

A cascade field is **nullable with no default** in the generated schema
(`anyOf` with `null`); a field with `"default": false` and no null member is a
plain flag whose absence means `false`. `stream` is such a flag. For per-family
thinking-budget, sampler, TTS prosody, and caching guidance (Gemma 4 MoE/Dense,
Qwen4 MoE, Muse-Glimmer, looped transformers, and audio/embedding placement),
see `references/model_guidance.md`.

### Cross-engine penalty asymmetry

`presence_penalty` and `repetition_penalty` do not count the same token history
across engines, and no request parameter equalizes them:

- **MLX (`v2.0.60+`)**: counts only tokens **generated in the current reply**
  (never the system prompt, user turns, or earlier history), matching what
  vendor-documented values usually assume. From `2.0.566+`, `presence_penalty`
  also honors `repetition_context_size` (default `64` tokens, matching
  llama.cpp's default window).
- **gguf (`llama-server`)**: feeds prompt tokens into the sampler's recent
  history window alongside generated tokens, so a long final user turn sits
  inside the penalty window. A penalty tuned on MLX can suppress prompt words on
  gguf.

### Stop sequences

Honoured on both engines, the same way. The reply is matched on its **text
only**, never on thinking; when a sequence appears, the reply is cut before
it, generation aborts, `stop_reason` is `"stop_sequence"`, and `stop_sequence`
names the match on the non-streaming body and on `message_delta.delta`.

### Thinking

`thinking` is the template's thinking switch. A bool and Anthropic's object
mean the same switch; the object may also carry `budget_tokens`, a ceiling
the engine enforces on models with the `thinking_budget` capability. Omitting
`budget_tokens` inherits any per-model `thinking_budget_tokens` default from
`model.heylook.toml` (silently dropped when thinking is off or the model lacks
`thinking_budget`), or runs uncapped when none is configured. Passing
**`budget_tokens: 0` is the explicit uncap sentinel**: it overrides any
model-level `thinking_budget_tokens` default and runs uncapped on both MLX and
GGUF. For positive budgets on MLX
(`2.0.387+`) with `budget_tokens >= 32`, once reasoning enters the final 15% of
the budget, `GracefulThinkingBudgetCriteria` closes cleanly on the next natural
line/paragraph break or sentence boundary (guarding decimals, numbered lists,
ellipses, inline backticks, abbreviations, and dotted code receivers) and falls
back to a hard close once the count passes `budget_tokens` (the crossing token
is still emitted, so a hard close follows `budget_tokens + 1` thinking tokens)
while keeping MTP drafting active (including MLX Muse recipient-channel models via multi-token channel-hop close `<|eom|><|start|>assistant to=user<|message|>` from `2.0.553+`); budgets `< 32` and live `reasoning-end`
remain immediate. `thinking.prefix` (`2.0.551+`, optional string up to `4096` chars)
pre-injects text inside the model's opening thought delimiter (`<|channel>thought\n`,
` to=self<|message|>`, `<think>\n`) so generation begins mid-thought; omitting `type`
implicitly enables thinking, `type: "disabled"` + `prefix` returns `422`, and
non-thinking models, trailing assistant continuations, `/v1/cache/warm` with
`open_final_user_turn: true` or without a trailing `user` message (so also
`messages: []`), or a `reasoning_effort` that turns the model's thinking off (`2.0.565+`; both engines run one shared check) return `400`.
The stream does not repeat the prefix: the first `thinking_delta` is the model's
continuation of it. To warm the cache for a request that carries a prefix, send
the same `thinking.prefix` to `/v1/cache/warm` with those `messages`; leave it off
a system-only warm. Presets and conversations store it as `thinking_prefix` (`2.0.564+`; see `routes.md`).
`preserve_thinking` (optional bool)
controls whether prior turns' reasoning blocks are replayed into the rendered
prompt; `preserve_thinking: true` reuses the full prior turn's cache when the
template replays thinking verbatim (check `replay_stable` on
`/v1/admin/models/{id}/chat-template`, `2.0.573+`). MLX models advertising
`"thinking_loop_guard"` also accept `thinking_loop_guard`
(`"off" | "standard" | "strict"`) to detect and break degenerate thinking-block
repetition loops cleanly (from `2.0.566+`/`2.0.572+`, `standard` checks
intervening cycle spans so iterated code drafts do not false-trip; break offset
is reported in `performance.decoding.thinking_loop_broken_at`). Gate on
that capability: its absence is not refused, the budget just is not
guaranteed to cap (thinking off, a template with no thinking format, a gguf
model where llama-server cannot find the template's thinking end tag). The
one refusal is an MLX harmony model, whose thinking channel the engine cannot
close: a 400. Both object fields are optional: an absent `type` keeps the model's
default, so a budget can be set without deciding the switch. Absent
`thinking` is the model's default, which the row reports as
`thinking_default`.

`reasoning_effort` is separate from `thinking` on purpose: harmony (gpt-oss)
models read reasoning depth and have no thinking switch at all. The schema
accepts any word matching `^[A-Za-z0-9_-]+$` up to 32 characters. What a model
accepts is its template's own vocabulary, published per model at
`engine.thinking.depth` on `/v1/models`. A value the model does not offer is a
**400 naming the valid values**, returned before any stream opens or model
loads, and so is any value sent to a model whose template has no depth
control. The exception is `depth.unknown: "verbatim"` (gpt-oss, for one): the
template pastes any word in, so every value is accepted. The value reaches the
template under the template's own variable name (`depth.variable`), whether or
not thinking is on. Show the template's own words and never translate between models:
there is no shared low/medium/high scale. Omitted `reasoning_effort` applies the in-force template's `depth.default`
(including operator `chat_template.heylook.jinja` overrides, so read
`engine.thinking.depth.default` from `/v1/models` rather than assuming a
publisher default). Combining `thinking: false` (or `{"type": "disabled"}`)
with a non-off `reasoning_effort` on a template where `off_rejects_depth` is
true answers **400 before the stream opens**. From `2.0.590+`, omitting
`thinking` while passing an off-value `reasoning_effort` (a word in
`engine.thinking.depth.off`) resolves `enable_thinking: false`
(`performance.sampling.sources.enable_thinking = "request"`) and drops
thinking-only model defaults (`thinking_budget_tokens`, etc.). Note that HuggingFace
training-only `{%- generation %}` / `{%- endgeneration %}` Jinja tags are
supported by heylook's engine-mirroring Jinja environment (`2.0.286+`), though
older builds returned `engine.thinking: null` until cleaned in
`chat_template.heylook.jinja`.

| `depth` key | Meaning |
|---|---|
| `variable` | The template variable the value is sent as |
| `values`, `aliases`, `default` | The words to offer, other spellings the template accepts, and what applies when you send none |
| `off` | Values that render identically to thinking switched off. Present them as "thinking off", not as a level |
| `changes_prefix` | Switching depth changes the rendered prompt prefix, so it costs prompt-cache reuse |
| `unknown` | What the template does with a value it does not recognise: `raises`, `ignored`, `verbatim` or `fallback`. Under `verbatim` any word is accepted, so offer a text box with `values` as suggestions |

### Structured output (`response_format` removed)

`/v1/messages` rejects `response_format` with **422** (removed in `2.0.469`): heylook does not use grammar/outlines constrained decoding (GBNF/`llguidance` logit masking). When an app needs structured output, describe the desired format in `system` or a composable text `addon` preset (with optional `tags`), or use Anthropic `tools`, and validate client-side in your parser. *(Unrelated: `response_format: "pcm" | "wav"` on `POST /v1/audio/speech` selects audio encoding.)*

### Tools

Anthropic function tools are supported across both MLX (native `tool_parsers/`, covering 17 wire formats) and
GGUF (`llama-server` `--jinja`) on models carrying the `"tools"` capability
(sending `tools` to a model without `"tools"` answers 400):

- `tools`: list of `{name, description?, input_schema}` (JSON Schema object).
- `tool_choice`: `{"type": "auto" | "any" | "none"}` or
  `{"type": "tool", "name": "..."}` (optional `disable_parallel_tool_use`).
- Assistant responses emit `{"type": "tool_use", "id": "toolu_...", "name": "...", "input": {...}}` blocks (streamed via `content_block_start` + `input_json_delta`) with `stop_reason: "tool_use"`. On MLX (`2.0.475+`), literal special tokens inside user text are protected from premature tokenization and unclosed-`<think>` tool-call outputs are recovered cleanly.
- Return tool outputs in the next user message as `{"type": "tool_result", "tool_use_id": "toolu_...", "content": "..."}` blocks. Built-in Anthropic server tools (web search, bash, computer use) are not implemented.

### Continuation

A trailing assistant message is **continued**, not answered, and a trailing
assistant message holding only a `thinking` block resumes inside that thought.
There is no flag to force the other reading.

Continuing a trailing assistant message that carries media is a 400 on
templates that drop that turn's media marker when it is the one being
continued; the error says so. heylook asks the template rather than assuming,
so the same request works on templates that keep the marker. Remove the
attachment or regenerate instead. Media on an assistant turn that is not the
last one is unaffected (MLX still refuses media on any non-user turn).

### Fields refused, and fields ignored

The request model does not forbid unknown fields, by design (a blanket forbid
would 422 an Anthropic SDK sending fields heylook does not implement). So an
unknown field is **dropped silently**, and a typo in an optional field is a
no-op that answers 200. The exceptions are the fields a client plausibly
sends, which are refused with a 422 that names the fix:

| Sent | Answer |
|---|---|
| `logprobs`, `top_logprobs` | 422: removed |
| `vision_tokens` | 422: removed; use `max_tokens` on the `image` block (`2.0.586+`) or cap pixels client-side |
| `sampler`, `preset`, `preset_id` | 422: named sampler bundles were removed and `/v1/messages` is stateless; send sampler fields directly or resolve stored `/v1/presets` via `POST /v1/presets/resolve` |
| `steering` | 422: LLM activation steering was removed (`2.0.403`); TTS `prosody` on `/v1/audio/speech` is unaffected |
| `response_format` | 422: grammar-constrained decoding was removed (`2.0.469`); specify structure in `system` / text `addon` presets or use `tools` (`/v1/audio/speech` `response_format` is unaffected) |
| `show_special_tokens: true` | 422; `false` is what the server does anyway |
| `enable_thinking` | 422: send `thinking` |
| `max_new_tokens` | 422: send `max_tokens` |
| `system_prompt` | 422: send `system` |
| `loop_contrast` | 422: retired (`2.0.551`); use `layer_contrast` (DoLa) on supported MLX models instead |
| `chat_template_kwargs` | 422: send `thinking` and `reasoning_effort` |
| `stream_options`, `include_performance` | ignored: removed, and nothing reads them |

## Input content blocks

`content` is either a plain string or a list of blocks.

### Text

```json
{ "type": "text", "text": "..." }
```

### Image

Anthropic's nested `source`, which is what an Anthropic SDK sends:

```json
{ "type": "image", "source": { "type": "base64",
  "media_type": "image/jpeg", "data": "<raw base64>" } }
```

```json
{ "type": "image", "source": { "type": "url", "url": "https://..." } }
```

heylook's original flat spelling is also accepted and normalizes to the same
block:

```json
{ "type": "image", "source_type": "base64",
  "media_type": "image/jpeg", "data": "<raw base64>" }
```

| Field (flat form) | Notes |
|---|---|
| `source_type` | `"base64"` or `"url"`; from `source.type` in the nested form |
| `media_type` | required for base64, e.g. `image/jpeg` |
| `data` | base64 with **no** `data:` URI prefix |
| `url` | `http(s)` only; MLX refuses a local file path with a 400 |
| `max_tokens` | optional (`2.0.586+`), either form: this image's own vision-token budget, `16..16384` (else 422) |

`max_tokens` on the block is unrelated to the request's `max_tokens` (the reply limit):

```json
{ "type": "image", "max_tokens": 1120, "source": { "type": "base64",
  "media_type": "image/jpeg", "data": "<raw base64>" } }
```

- Gemma 4 uses the largest of `engine.vision.supported_soft_tokens`
  (`[70, 140, 280, 560, 1120]`) at or below it, and resizes the picture up or down to
  fill that step (`70`/`140` fast/multi-image, `280` default general VQA, `560`
  detailed scenes/moderate text, `1120` dense OCR/small print/charts/fine UI).
  Shrinking the picture client-side does not lower the cost there.
- Other MLX models shrink an image that would cost more; a smaller one is left alone.
- gguf ignores it. A server before `2.0.586` also ignores it with a 200, so check
  `server_version` from `GET /v1/capabilities` before offering the choice.
- Omitted: the model's Auto default, `engine.vision.max_soft_tokens` where reported
  (checkpoint default `280` on Gemma 4, or set per model by `image_max_tokens`).
  `max_soft_tokens` is only the Auto default, **never** a ceiling on per-image
  `max_tokens` — read `engine.vision.supported_soft_tokens` for the full selectable
  range up to `1120`.
- Repeat the same value for an image on later turns: a new value is a new picture to
  the prefix cache, and the prompt is read again from that point.

Prefer the nested form: heylook's `/v1/conversations` store accepts only that
shape. Explicit `null` flat fields beside a nested `source` (what a generated
or `model_dump()`-based client emits) are treated as absent. A flat field that
is set wins over the nested object; the nested object is ignored wholesale only
when the two spellings disagree about the kind of source. Interleaved `text`
and `image` blocks inside a user turn preserve their exact order in the
rendered prompt on both engines.

A block with a source type but no `data` and no `url` is a 422 naming the
missing field. An image that cannot be decoded is a 400, or an in-band
`invalid_request_error` on a stream.

### System-prompt images (`system_media`)

On models advertising `"system_media"` in `capabilities` (and
`engine.vision.supports_system_media: true`), top-level `system` accepts either
a string or an ordered list of `TextBlock` and `ImageBlock` items (e.g. a
pinned character portrait or reference sheet ahead of system instructions):

```json
"system": [
  { "type": "text", "text": "Your appearance:" },
  { "type": "image", "source": { "type": "base64", "media_type": "image/jpeg", "data": "<raw base64>" } },
  { "type": "text", "text": "You are concise and warm." }
]
```

Put stable images ahead of mutable system text so prefix-scoped APC keeps the
system image cached even if trailing system instructions change. Sending image
blocks inside `system` to a model whose template does not render system media
answers **400** on both MLX and GGUF.

### Video (user-turn MLX only)

On MLX models advertising `"video"` in `capabilities` (and
`engine.vision.supports_video: true`), user turns accept `{"type": "video", ...}`
in three source forms:

- **Zero-MP4 frame burst (`source.type == "frames"`, 1..64 frames)**: skips
  temp files and `ffmpeg`, ideal for live webcam bursts (pad to an even frame
  count such as 2, 4, or 6 when `engine.vision.temporal_patch_size == 2`):
  ```json
  { "type": "video", "source": {
      "type": "frames",
      "fps": 2.0,
      "frames": [
        { "media_type": "image/jpeg", "data": "<raw base64>" },
        { "media_type": "image/jpeg", "data": "<raw base64>" }
      ]
  } }
  ```
- **Encoded clip (`source.type == "base64"` or `"url"`)**: mp4/webm/mov clip up
  to 64 MiB (remote `http(s)` URLs enforce the same SSRF public-IP guard as
  images).

Video blocks on GGUF, non-video MLX models, or non-user roles answer **400**.

### Audio: gguf only

```json
{ "type": "audio", "source": { "type": "base64",
  "media_type": "audio/wav", "data": "<raw base64>" } }
```

Both spellings, exactly as for images. `media_type` is advisory; codecs are
sniffed. MLX models answer 400 for any audio part, because audio towers are
stripped at load.

### Thinking (assistant history replay)

```json
{ "type": "thinking", "thinking": "..." }
```

`ThinkingBlock` is part of `InputContentBlock` (`schema/content_blocks.py`) so
clients can replay assistant `thinking` blocks in multi-turn `messages` history
(also accepts `text` and mirrors both). Send prior assistant reasoning back
rather than stripping it: on models whose chat templates consume
`reasoning_content` across turns (such as Qwen3.8 on both engines), keeping
`thinking` blocks preserves prompt-cache alignment, while heylook adapts or
drops them cleanly per template (`reasoning_content`, `<think>` tags, or omit)
without leaking markers into templates that do not support them.

## Multi-turn history, prompt caching, and `POST /v1/cache/warm`

Both engines reuse KV prefixes automatically (MLX via `b1_runner`'s zero-copy
CoW `PrefixCacheStore` + per-image/video `VisionFeatureCache`; gguf via
`llama-server` slot prefixes, `-cram` host-RAM prompt cache, and
`--ctx-checkpoints`). Bounded post-activity MLX
`MetalKeepAlive` (`engine.settings.metal_keep_alive`, default `120` s via
`HEYLOOK_MLX_METAL_KEEP_ALIVE_S`, `0` disables) prevents Apple Silicon idle
Metal residency/clock drops across multi-second conversational pauses. Client
structuring governs cache hit rates:

- **System prompt boundary (text + `system_media`)**: keep shared instructions
  and pinned reference images in top-level `system`. MLX snapshots the exact
  rendered system prefix boundary (including system images) so new threads
  sharing a system prompt skip re-prefilling and re-encoding it.
- **`user_only` static preambles**: when omitting `system` (e.g. single-turn
  batching or RAG), place fixed instructions/context *before* the varying query
  so coarse interior checkpoints (`v2.0.255`) hit on request 2+.
- **Thinking replay & depth stability**: replay prior assistant `thinking`
  blocks in `messages`, and keep `reasoning_effort` unchanged mid-thread when
  `engine.thinking.depth.changes_prefix` is `true` (changing it alters the
  rendered prefix and forces full re-prefill).
- **Prefix-scoped multimodal caching (`b1_runner`, `v2.0.346`–`v2.0.354`)**:
  on MLX `b1_runner` (Qwen3.5/3.8, Qwen4, Gemma 4, Mistral 5, Muse-Glimmer 1.5), every prefix length `m` is
  keyed only by the cumulative hash of the image/video spans ending `<= m`
  (`PrefixMediaSalt`), and per-item `VisionFeatureCache` caches projected ViT
  features independently per image/video. Adding or swapping a later user image
  or video burst restores the prior text + pinned system/earlier-turn prefix
  and skips the vision tower on already-cached media (`vision_cached_images` /
  `vision_total_images`, split into `vision_feature_hits` and `vision_prefix_skipped` in `performance.cache`), while pure-text follow-ups
  after a cached media prefix skip `get_input_embeddings` completely. Models
  whose custom cache topology cannot be snapshotted run `b1_runner` in
  `reuse_mode: "uncached"` (no prefix snapshots).
- **Per-request cache bypass (`cache_prompt: false`, `v2.0.498+`)**:
  passing `"cache_prompt": false` forces a cold prefill, emitting
  `performance.cache` with `outcome: "ineligible"`,
  `cause: "cache_prompt_false"`. On MLX it skips prompt/prefix and
  vision-feature cache lookup and store and **leaves cached entries alone**, so
  it suits evals, benchmarks, and one-off side calls. On gguf the request still
  takes the single slot, replaces the live prompt, and can discard a saved one:
  it does **not** protect a live conversation's cache from a side call.
- **Explicit prefill warming (`POST /v1/cache/warm`, `v2.0.347+`)**: prefills a
  prefix off the critical path without generating tokens. Request fields:
  `model`, optional `system` (string or blocks), `messages` (may be `[]` with
  `system` to warm `[system + system_media]` once before Turn 1), `thinking`
  (incl. `thinking.prefix` on `2.0.551+`; `400` with
  `open_final_user_turn: true` or unless `messages` ends with a `user` turn, so
  leave it off when `messages` is `[]`), `reasoning_effort`, `preserve_thinking`, `tools`,
  `tool_choice`, and `open_final_user_turn` (bool, default `false`). Setting
  `open_final_user_turn: true` on a trailing user message carrying pending media
  (image or video burst) omits the turn closer and generation prompt so
  recurrent/DeltaNet caches checkpoint right after `<|vision_end|>` — letting a
  real-time app overlap visual prefill on Metal with concurrent ANE STT, then
  append the transcript on `/v1/messages` as a tiny pure-text suffix restore.
  Returns `{status: "warmed"|"aborted", model, request_id, prompt_tokens,
  cached_tokens, processed_tokens, outcome, vision_cached_images,
  vision_total_images, elapsed_ms, open_final_user_turn}`. Exact cached prefixes
  return immediately with `processed_tokens: 0`; send a fresh `X-Request-ID`
  and cancel via `DELETE /v1/requests/{id}`.
- **Shared-prefix multi-branch generation (`POST /v1/messages/branches`, `2.0.556+`–`2.0.557+`)**:
  takes all `/v1/messages` fields plus `branches: [BranchArmParams, ...]` (`2..8`
  arms) on MLX models advertising `"shared_prefix_batch"` (`400` on GGUF or
  `layer_contrast > 0`; `422` outside `2..8` arms or forbidden per-arm fields).
  `BranchArmParams` (`extra="forbid"`) overrides post-prefill sampler controls
  only: `max_tokens`, `temperature`, `top_p`, `top_k`, `min_p`, `top_n_sigma`,
  `xtc_probability`, `xtc_threshold`, `repetition_penalty`,
  `repetition_context_size`, `presence_penalty`, `seed`, `stop_sequences`.
  Prefills the shared prompt once at `B=1` (reusing `PrefixCacheStore` and
  `VisionFeatureCache`), forks state via `fork_cache(..., consume_donor=True)`
  (`ForkedPrefixKVCache` + zero-copy 2-kernel Metal cascade when
  `(B - 1) * P_eff >= SHARED_PREFIX_MIN_SAVED_KV_TOKENS`, default `4096`;
  disable via `HEYLOOK_SHARED_PREFIX_SDPA=0`), and decodes lockstep
  `(B_active, 1)` steps with active-row compaction on early EOS. Non-streaming
  returns `{id, type: "message_branches", model, branches: [...], usage,
  performance}`; streaming (`stream: true`) multiplexes Anthropic SSE frames
  tagged with `branch_index: 0..B-1` and ends with `event: branches_stop`
  carrying aggregate `usage` and `performance`. Cancel all arms via
  `DELETE /v1/requests/{request_id}`.
- **Next-turn/agent-step checkpoints & mid-prefill abort retention (`v2.0.422+`)**:
  on hybrid recurrent models (Qwen3.5, Qwen4), MLX probes one synthetic next
  user turn (and next agent step on tool tails) to snapshot automatic
  `common_prefix - 1` boundary checkpoints before `<think>` stripping or
  generation-header rewrites. Cancelling mid-prefill (`DELETE /v1/requests/{id}`
  or stream disconnect) retains already-completed prefill chunks (plus
  MTP/DFlash drafter prefiller state) in `PrefixCacheStore` so an immediate
  retry with an edited tail reuses already-prefilled KV.
- **Template stability & diagnostics**: read `engine.template.prefix_stable`
  beforehand, and inspect `usage.cache_read_input_tokens` +
  `performance.cache` (`outcome`, `cause`, `cached_tokens`,
  `vision_cached_images`, `vision_total_images`, `vision_feature_hits`,
  `vision_prefix_skipped`). Known `cause` values:
  `memory`, `cold`, `new_image_set`, `cache_prompt_false`, `layout_unsupported` (MLX); `cold`, `no_common_prefix`, `cache_prompt_false`,
  `probable_template_diverged`, `probable_budget_skipped`, `probable_evicted`
  (gguf, inferred by heylook's cache witness).

## Non-streaming response

```json
{
  "id": "msg_...",
  "type": "message",
  "role": "assistant",
  "model": "...",
  "content": [
    { "type": "thinking", "thinking": "...", "text": "..." },
    { "type": "text", "text": "..." },
    { "type": "tool_use", "id": "toolu_...", "name": "...", "input": {} }
  ],
  "stop_reason": "end_turn" | "max_tokens" | "stop_sequence" | "tool_use",
  "stop_sequence": null,
  "usage": { "input_tokens": 0, "output_tokens": 0,
             "cache_read_input_tokens": null,
             "thinking_tokens": null, "content_tokens": null },
  "performance": { "...": "see Telemetry" }
}
```

Output blocks are `text`, `thinking`, and (when `tools` were passed) `tool_use`. Join `text` blocks for the
answer; a `thinking` block is the model's reasoning, not its response. A
thinking block carries its content under both `thinking` (Anthropic's field)
and `text` (heylook's original); read `thinking`.

`usage.input_tokens` is what this request **processed**; the part of the
prompt reused from a previous request is `cache_read_input_tokens`, so the
whole prompt is their sum. A null `cache_read_input_tokens` means the engine
reported nothing about reuse, not a claimed zero. `output_tokens` is the
engine's own count. `thinking_tokens` and `content_tokens` count emitted text
segments, not engine tokens: an approximate split that **need not sum to
`output_tokens`** (template markers, the end-of-sequence token and
multi-token characters emit no segment of their own). They are null when the
reply had no thinking.

`stop_reason` is Anthropic's vocabulary with no additions. A non-streaming
failure is an HTTP 4xx/5xx with no response body of this shape.

## Streaming

Set `stream: true`. Events in order:

```
event: message_start
data: {"type":"message_start","message":{"id","type","role","model","content":[],"usage":{"input_tokens":0,"output_tokens":0}}}

event: heylook_progress        (zero or more, during prefill)
data: {"type":"heylook_progress","prefill":{"processed":512,"total":2048}}

event: content_block_start
data: {"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}

  (a thinking block instead opens with
   "content_block":{"type":"thinking","thinking":"","text":""})

event: content_block_delta
data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"..."}}

  (inside a thinking block the delta is instead
   {"type":"thinking_delta","thinking":"...","text":"..."};
   inside a tool_use block the delta is
   {"type":"input_json_delta","partial_json":"..."})

event: content_block_stop
data: {"type":"content_block_stop","index":0}

event: message_delta
data: {"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{...}}

event: message_stop
data: {"type":"message_stop","performance":{...}}
```

**`message_stop` terminates the stream. There is no `data: [DONE]`.**

**`event: ping`** (`{"type":"ping"}`, Anthropic's own keepalive) is sent after
every 5 seconds of silence, during prefill and decode. Ignore it, and ignore
any event type you do not recognise. A cold model load still happens before
headers are sent, so no ping covers it.

`message_start.usage.input_tokens` is 0, because it is emitted before the
first chunk; read usage from `message_delta`, which carries the same fields as
the non-streaming `usage`, omitting the ones that would be null. When a stop sequence ended the
reply, `message_delta.delta` also carries `stop_sequence`.

Blocks open and close as the content type switches, so a thinking model emits
a `thinking` block, closes it, then opens a `text` block. Key on `delta.type`
rather than on the block index: index is a running counter across the whole
message, not a stable slot. Image requests report prefill progress too, and
are cancellable mid-prefill.

### In-band errors

```
event: error
data: {"type":"error","error":{"type":"invalid_request_error","message":"..."}}
```

`error.type` is `invalid_request_error` (treat as 400), `overloaded_error`
(transient Metal OOM mid-stream, `2.0.590+`; treat as 503 / retryable memory
pressure), or `api_error` (treat as 500). An error event **ends** the
generation; nothing follows it. The message is diagnostic text, never model
output. Refusals that fire after headers flush arrive this way: an image the
model will not take, an image that cannot be decoded, a prompt longer than the
model's context, a mid-stream Metal OOM (`overloaded_error`), and a gguf decode
failure (`api_error`).

## Telemetry

`performance` rides `message_stop` on every stream and every non-streaming
body. A run that produced no tokens (a cancel during the load, an immediate
stop) carries only `request_duration_ms` and `generation_duration_ms`, in both
modes. The object is still optional, so null-check it and test for presence,
not truthiness. There is no request flag for it. One
builder serves both modes, so the rule is one line:

> Every field, when present, is a real measurement of exactly the thing its
> name says. Absent means this mode or engine could not measure it.

Absent has two spellings: streaming omits the key, non-streaming returns
`null`. Test for `None` if you want one branch for both. That omission covers
`performance`'s own keys: inside `cache` and `speculative` a field that does
not apply is `null` in both modes.

| Field | Meaning |
|---|---|
| `prompt_tps`, `generation_tps` | The engine's own rates. Never synthesized, never `0.0` |
| `request_duration_ms` | Arrival to done, **including** queue wait and model load: user-perceived latency |
| `generation_duration_ms` | Generation only, **excluding** both: the throughput denominator |
| `queue_wait_ms` | Time in the FIFO generation gate. An idle gate reports a tiny nonzero float, so absent means not measured |
| `thinking_duration_ms`, `content_duration_ms` | Time from the first emitted segment of each kind to its end, in both modes. `0` is a real value: under one millisecond, as when a short answer is released in one piece |
| `peak_memory_gb` | MLX only: generation on gguf runs in a subprocess that does not report it |
| `cache` | `{prompt_tokens, cached_tokens, processed_tokens, outcome, cause, reason, vision_cached_images, vision_total_images, vision_feature_hits?, vision_prefix_skipped?}`; `outcome` is `reused`, `miss` or `ineligible`; `vision_feature_hits` and `vision_prefix_skipped` (`v2.0.510+`) split ViT feature-cache hits from prefix-restored vision skips on `b1_runner`; see Multi-turn history and prompt caching for `cause` values |
| `speculative` | When a drafter ran: `{drafted, accepted, emitted, acceptance_rate, draft_share, rounds?, block_size?, tokens_per_round?, rounds_per_second?, hit_cap_rate?}` (round/efficiency fields `v2.0.510+`; running totals preserved on aborted MLX runs `v2.0.495+`); the two rates are different quantities. MLX drafts too (a sibling drafter folder, nested `<model>/mtp/`, quantized `*-MTP-<quant>` folder since `v2.0.269`, built-in MTP head, or opt-in `DFlash` / causal or bidirectional SWA `DFlash2` / `gemma4_dspark` on `b1_runner` since `v2.0.421`): MLX `b1_runner` (`kind == "mtp"` and `kind == "dflash"`) reports full `drafted`, `accepted`, `emitted`, `acceptance_rate`, and `draft_share` (matching gguf). Unsupported drafter architectures fail closed at load rather than falling back silently. On MLX `b1_runner`, both `kind == "mtp"` and `kind == "dflash"` persist stateful drafter KV in `PrefixCacheStore` / `/v1/cache/warm` and support `presence_penalty`, `repetition_penalty`, `thinking.budget_tokens`, and non-greedy sampling via Sun et al. lossless block verification (`v2.0.421+`; `Qwen4-35B-A3B` keeps fused-MoE MTP as default while supporting `DFlash2` opt-in). Logit bias, `layer_contrast`, and prompts exceeding `draft_max_context` (`v2.0.246`) run undrafted and carry no `performance.speculative` |
| `decoding` | When decoding modifiers, loop guard, or draft blockers applied (`v2.0.340+`): `{layer_contrast, layer_contrast_ref_layer, draft_blocked, thinking_loop_guard, thinking_loop_broken_at}` (`draft_blocked`: `"layer_contrast" | "logits_processor" | "max_context"`; `thinking_loop_guard`: `"off" | "standard" | "strict"`; `thinking_loop_broken_at`: token index when the guard broke a thinking loop, else absent/`null`; `loop_contrast` retired `2.0.551`) |
| `sampling` | Effective sampling receipt (`v2.0.458+`): `{values, sources, dropped?}` produced by the shared cascade on both MLX and gguf. `values` holds the decode settings actually used; `sources` maps each key to its winning cascade layer (`"default" | "vendor" | "model" | "request"`); optional `dropped` (`[{key, source, reason}]`) lists non-fatal cascade skips of stored defaults with short enum `reason` (`"thinking_disabled" | "unsupported_depth" | "unsupported_capability"`, `v2.0.459+`; explicit invalid request controls still return HTTP 400) |

Time to first token is not returned in either mode. On a stream, time the
first `content_block_delta` yourself; non-streaming it is unobservable.
Aggregates are at `GET /v1/performance/profile/{1h|6h|24h|7d}`.
