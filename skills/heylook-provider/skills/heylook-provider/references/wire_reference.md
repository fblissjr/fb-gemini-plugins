# `/v1/messages` wire reference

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

  "cache_prompt":            true,        // false bypasses prompt/vision cache lookup & store without clearing entries (2.0.498+)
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
  vendor-documented values usually assume.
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
non-thinking models, trailing assistant continuations, or `/v1/cache/warm` with
`open_final_user_turn: true` return `400`. The stream does not repeat the prefix:
the first `thinking_delta` is the model's continuation of it. Presets and
conversations store it as `thinking_prefix` (`2.0.564+`; see `routes.md`).
`preserve_thinking` (optional bool)
controls whether prior turns' reasoning blocks are replayed into the rendered
prompt. MLX models advertising `"thinking_loop_guard"` also accept
`thinking_loop_guard` (`"off" | "standard" | "strict"`) to detect and break
degenerate thinking-block repetition loops cleanly (reporting the break offset
in `performance.decoding.thinking_loop_broken_at`). Gate on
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
true answers **400 before the stream opens**. Note that HuggingFace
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
| `vision_tokens` | 422: removed; cap pixels client-side and ask `image-plan` for the cost |
| `sampler`, `preset`, `preset_id` | 422: named sampler bundles were removed and `/v1/messages` is stateless; send sampler fields directly or resolve stored `/v1/presets` via `POST /v1/presets/resolve` |
| `steering` | 422: LLM activation steering was removed (`2.0.403`); TTS `prosody` on `/v1/audio/speech` is unaffected |
| `response_format` | 422: grammar-constrained decoding was removed (`2.0.469`); specify structure in `system` / text `addon` presets or use `tools` (`/v1/audio/speech` `response_format` is unaffected) |
| `show_special_tokens: true` | 422; `false` is what the server does anyway |
| `enable_thinking` | 422: send `thinking` |
| `max_new_tokens` | 422: send `max_tokens` |
| `system_prompt` | 422: send `system` |

`loop_contrast` (LoopCD, retired `2.0.551`) is no longer on this list: it answered
422 from `2.0.551` through `2.0.562`, and since `2.0.563` it is dropped silently like
any unknown field. Its replacement on supported MLX models is `layer_contrast` (DoLa).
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
  passing `"cache_prompt": false` skips prompt/prefix and vision-feature cache
  lookup and store on both MLX and GGUF **without clearing existing warm
  entries**, emitting `performance.cache` with `outcome: "ineligible"`,
  `cause: "cache_prompt_false"`. Useful for evals, benchmarks, or one-off
  uncached turns without polluting or flushing the live cache.
- **Explicit prefill warming (`POST /v1/cache/warm`, `v2.0.347+`)**: prefills a
  prefix off the critical path without generating tokens. Request fields:
  `model`, optional `system` (string or blocks), `messages` (may be `[]` with
  `system` to warm `[system + system_media]` once before Turn 1), `thinking`
  (incl. `thinking.prefix` on `2.0.551+`; `400` when combined with
  `open_final_user_turn: true`), `reasoning_effort`, `preserve_thinking`, `tools`,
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

`error.type` is `invalid_request_error` (treat as 400) or `api_error` (treat
as 500). An error event **ends** the generation; nothing follows it. The
message is diagnostic text, never model output. Refusals that fire after
headers flush arrive this way: an image the model will not take, an image that
cannot be decoded, a prompt longer than the model's context, and a gguf decode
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
| `speculative` | When a drafter ran: `{drafted, accepted, emitted, acceptance_rate, draft_share, rounds?, block_size?, tokens_per_round?, rounds_per_second?, hit_cap_rate?}` (round/efficiency fields `v2.0.510+`; running totals preserved on aborted MLX runs `v2.0.495+`); the two rates are different quantities. MLX drafts too (a sibling drafter folder, nested `<model>/mtp/`, quantized `*-MTP-<quant>` folder since `v2.0.269`, built-in MTP head, or opt-in `DFlash` / causal or bidirectional SWA `DFlash2` / `gemma4_dspark` on `b1_runner` since `v2.0.421`): MLX `b1_runner` (`kind == "mtp"` and `kind == "dflash"`) reports full `drafted`, `accepted`, `emitted`, `acceptance_rate`, and `draft_share` (matching gguf). Unsupported drafter architectures fail closed at load rather than falling back silently. On MLX `b1_runner`, both `kind == "mtp"` and `kind == "dflash"` persist stateful drafter KV in `PrefixCacheStore` / `/v1/cache/warm` and support `presence_penalty`, `repetition_penalty`, `thinking.budget_tokens`, and non-greedy sampling via Sun et al. lossless block verification (`v2.0.421+`; `Qwen4-35B-A3B` keeps fused-MoE MTP as default while supporting `DFlash2` opt-in). Logit bias, `layer_contrast`/`loop_contrast`, `pipeline_parallel` (`v2.0.497+`), and prompts exceeding `draft_max_context` (`v2.0.246`) run undrafted and carry no `performance.speculative` |
| `decoding` | When decoding modifiers, loop guard, or draft blockers applied (`v2.0.340+`): `{layer_contrast, layer_contrast_ref_layer, draft_blocked, thinking_loop_guard, thinking_loop_broken_at}` (`draft_blocked`: `"layer_contrast" | "logits_processor" | "max_context" | "pipeline_parallel"`; `thinking_loop_guard`: `"off" | "standard" | "strict"`; `thinking_loop_broken_at`: token index when the guard broke a thinking loop, else absent/`null`; `loop_contrast` retired `2.0.551`) |
| `sampling` | Effective sampling receipt (`v2.0.458+`): `{values, sources, dropped?}` produced by the shared cascade on both MLX and gguf. `values` holds the decode settings actually used; `sources` maps each key to its winning cascade layer (`"default" | "vendor" | "model" | "request"`); optional `dropped` (`[{key, source, reason}]`) lists non-fatal cascade skips of stored defaults with short enum `reason` (`"thinking_disabled" | "unsupported_depth" | "unsupported_capability"`, `v2.0.459+`; explicit invalid request controls still return HTTP 400) |

Time to first token is not returned in either mode. On a stream, time the
first `content_block_delta` yourself; non-streaming it is unobservable.
Aggregates are at `GET /v1/performance/profile/{1h|6h|24h|7d}`.

## HTTP errors

| Code | Condition | Body |
|---|---|---|
| 400 | No `model`, or an unknown or disabled one | reason plus available ids in `detail` |
| 400 | The model refuses the input: generation sent to an embedding model, images to a text-only model, audio to any MLX model, an image on a non-user turn on MLX, an undecodable image, a local file path on MLX, a prompt over the context window, an unoffered `reasoning_effort`, `budget_tokens` on an MLX harmony model, a trailing assistant turn with media the template cannot continue (non-streaming; on a stream, see In-band errors) | message in `detail` |
| 401 | Server-wide access gate is enabled and `x-api-key` / `Authorization: Bearer` / `heylook_session` cookie is missing or wrong (`{"error":{"code":"auth_required"}}`, plus `WWW-Authenticate: Bearer`), or `X-Heylook-Admin-Token` is missing on an admin route | `detail` + `error.code = "auth_required"` (HTML login page when `Accept: text/html` on non-`/v1/` and non-`/api/` GET/HEAD) |
| 403 | Host check (`Host` header is not an IP, `localhost`, one of the machine's own names, or an `allowed_hosts` entry in `heylook.toml`), **or** state-changing `Origin` / `Sec-Fetch-Site` check (`POST`/`PUT`/`PATCH`/`DELETE` or WebSocket with `Sec-Fetch-Site` in `cross-site`/`same-site` or `Origin` not matching `Host` / recognized `X-Forwarded-Host`) | `detail` names `allowed_hosts` fix, or `{"error":{"code":"csrf_rejected"}}` |
| 409 | Conflict or unloaded model: a conversation-store write while that conversation is generating, a preset `name` or `external_key` collision on create/update/`POST /v1/presets/sync`, `/prompt` or `/snapshot` on an unloaded model, or `/image-plan` on an unloaded model lacking static patch geometry | `{"error":{"code":"generation_in_progress"}}` for conversation writes (restore the user's text and retry after the run ends), or `detail` naming the collision / unloaded model |
| 422 | Body failed validation: a refused/retired field (`logprobs`, `top_logprobs`, `preset`, `preset_id`, `sampler`, `vision_tokens`, `steering`, `response_format`, `show_special_tokens: true`, misspellings), an out-of-range value (e.g. `seed` outside `0..4294967294`), a media block with no payload | FastAPI validation detail |
| 500 | Model exists but failed to load, or a gguf decode failed | message in `detail`; a gguf load failure quotes llama-server's own error after `llama-server said:`. Show it, never string-match it |
| 503 | Backpressure (`{"error":{"code":"model_overloaded"}}` with `Retry-After` and `X-RateLimit-*`; `error.message` names the blocking models — show it and retry with backoff), active generation worker stall on `GET`/`HEAD /health` (`{"status": "stalled"}` past `HEYLOOK_WORKER_STALL_SECONDS`, default `300s`, `2.0.422+`), **or** misconfigured key file (`{"error":{"code":"auth_misconfigured"}}`, no `Retry-After` — key file has group/other permissions or is empty; fail fast, do not retry) | `error.code` (or `/health` `status: "stalled"`) distinguishes queue backpressure, worker stall, and key misconfiguration |

400 means pick a different model or input; 500 means that model is broken. A
400 is recoverable by falling back to another id, a 500 is not.

## Access

**Opt-in server-wide access gate (`2.0.263+`; `heylookllm key` CLI in `2.0.266+`).**
Off by default. When the operator sets `HEYLOOK_API_KEY` or creates a mode-`0600`
`<HOME>/.heylook/api_key` (`$HEYLOOK_API_KEY_FILE`; never stored in `heylook.toml`,
which `/v1/admin/config` reads and writes), one pure ASGI gate
(`AccessGateMiddleware`) covers **every** route, static frontend asset, and
streaming response with **zero source-IP exemptions** (reverse proxies and
`tailscale serve` forward external clients from LAN IPs and `127.0.0.1`). Only
`GET/HEAD /health` (`200 {"status": "ok"}`, or `503 {"status": "stalled"}` on `2.0.422+` when an active generation worker stalls past `HEYLOOK_WORKER_STALL_SECONDS`, default `300s`; idle never stalls), `GET/HEAD/POST /login`, and `/login`'s
six static assets (`/css/tokens.css`, `/css/primitives.css`, `/css/app.css`,
`/js/login.js`, `/icon.svg`, `/favicon.ico`) are unauthenticated. `/v1/*` and
`/api/*` always return JSON `401` (never an HTML redirect to `/login`). If a key file has group/other permission bits set or is
empty, the gate fails closed with `503` (`error.code = "auth_misconfigured"`).
`heylookllm key [status|create|clear]` manages the plain mode-`0600`
`<HOME>/.heylook/api_key` file directly (`create` refuses to overwrite an
existing file unless `--rotate` is passed; rotating means running
`heylookllm key create --rotate` on the server and re-copying the file over SSH
to any remote client host, such as `/etc/heylook/api_key`).

Any one of three credentials authenticates a request (constant-time UTF-8
`hmac.compare_digest`):

- `x-api-key: <key>` — the Anthropic SDK's default (`api_key="<key>"`).
- `Authorization: Bearer <key>` — OpenAI-style `/v1/models` discovery clients,
  `probe.py`, and the Anthropic SDK's `auth_token`.
- `heylook_session` cookie — minted by `POST /login` (`HttpOnly; SameSite=Strict`,
  `Secure` over HTTPS / `X-Forwarded-Proto: https`, omitted on plain HTTP
  loopback so Safari stores it locally; stores only `sha256(token)` +
  `sha256(key)` in memory, never the raw key; `POST /logout` revokes it).

`HEYLOOK_ADMIN_TOKEN` (header `X-Heylook-Admin-Token`) remains an optional
second factor on `/v1/admin/*`, `/v1/data/clear`, and `/v1/cache/clear` for
headless admin callers only — **heylook's bundled web UI never sends
`X-Heylook-Admin-Token`**, so setting it breaks UI admin pages.

**Always-on browser defenses (`2.0.123` / `2.0.137` / `2.0.264`, independent of any key):**

- **Host check (`HostCheckMiddleware`)**: guards against DNS rebinding. A LAN
  client reaching the server by a DNS or VPN name gets a `403` until that name
  is listed in `allowed_hosts` at the top of `heylook.toml`. Addressing the
  server by IP or `localhost` always passes.
- **State-changing `Origin` & `Sec-Fetch-Site` check (`2.0.264`)**: on every
  `POST`, `PUT`, `PATCH`, `DELETE`, and WebSocket handshake, `AccessGateMiddleware`
  refuses requests with `403` (`error.code = "csrf_rejected"`) before auth or
  routing whenever `Sec-Fetch-Site` is not `same-origin` or `none` (blocking
  both `cross-site` browser tabs hitting loopback and sibling-subdomain
  `same-site` apps) or `Origin` does not match `Host` (or a recognized
  `X-Forwarded-Host` in `own_names` / `allowed_hosts` for proxies like
  `tailscale serve` that rewrite `Host` to `127.0.0.1`). Non-browser HTTP
  clients (`curl`, `httpx`, SDKs) omit both headers and pass; cookie-authenticated
  state changes additionally require at least one of `Origin` or `Sec-Fetch-Site`.
  - **No CORS, security headers, SSRF guard & auth rate limiting**: the server
  sends no CORS headers and attaches a tightened app CSP (`default-src 'self';
  script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:
  blob:; media-src 'self' data: blob:; connect-src 'self' blob: data:;
  object-src 'none'; base-uri 'self'; frame-ancestors 'self'; form-action
  'self'`, one policy across every route including self-hosted `/docs`; `/redoc`
  was removed in `2.0.532`), `X-Frame-Options: SAMEORIGIN`,
  `X-Content-Type-Options: nosniff`, and `Referrer-Policy: same-origin` to
  every HTTP response (plus `X-Accel-Buffering: no` on SSE and streaming PCM
  routes; uvicorn holds idle HTTP/1.1 keep-alive connections for
  `UVICORN_TIMEOUT_KEEP_ALIVE = 130` s, and `ClientWriteStallMiddleware`
  (`v2.0.522+`) treats half-open streaming clients that stop reading TCP for
  `HEYLOOK_CLIENT_WRITE_STALL_SECONDS` — default `60.0` s — as disconnected so
  pinned worker threads release promptly). Rightmost `X-Forwarded-*` /
  `Forwarded` headers are trusted only from top-level `trusted_proxies` in
  `heylook.toml` (NOT under `[settings]`; when empty, scheme/host trust
  loopback + RFC1918 + CGNAT `100.64.0.0/10` + ULA `fc00::/7` while rate-limit
  keying trusts loopback only; once non-empty, ALL forwarded-header trust
  narrows strictly to loopback + listed CIDRs, so list every reverse proxy).
  Repeated failures on `POST /login` (`LOGIN_RATE_LIMIT_MAX_FAILURES`) and
  invalid `x-api-key` / `Authorization: Bearer` credentials
  (`API_KEY_RATE_LIMIT_MAX_FAILURES`; checked only on requests carrying those
  headers, before key verification) are tracked separately per peer (`429` +
  `Retry-After`); `/login` preserves only safe
  same-origin `?next=` return paths. Remote `http(s)` image and audio URLs are SSRF-checked
  and pre-resolved at the Python API boundary (refusing non-public IPs and
  embedded credentials across up to 3 redirects, capped at 25 MiB images /
  64 MiB video plus lazy pre-decode pixel budgets) before reaching
  `llama-server` or CoreAI workers. Browser clients must be same-origin or call
  through a backend proxy.

## Request ids and cancelling

Send `X-Request-ID` on every request, **unique per request**: not per session
or per client. It correlates the server's logs and is the handle you cancel
by, so a reused id is a cancel that stops every in-flight request sharing it.
A usable value is `[A-Za-z0-9._:-]`, 1 to 128 characters, matched whole; a
UUID qualifies. A valid id is echoed on every response, including a busy 503
and 4xx errors; only an unhandled 500 lacks it. A missing or malformed id is
replaced by a server-generated one, which you never learn in time on the
non-streaming path, so **sending the header is the precondition for
cancelling at all**.

```http
DELETE /v1/requests/{request_id}
```

| Response | Meaning |
|---|---|
| `200 {"cancelled": N, "request_id": "..."}` | N in-flight generations were signalled. A **count**, since two requests may share an id |
| `404` | Nothing is running under that id. Usually it already finished; otherwise the original request carried no usable id. Treat it as "too late" |
| `422` | The id is malformed and could never have been tracked. Fix the id generator; retrying cannot help |

**A request is cancellable from the moment it arrives**, including while its
model loads or it waits in the generation queue. A cancel during a cold load
is accepted (`cancelled: 1`); the load itself cannot be interrupted and
finishes, and the run then ends with no tokens, `stop_reason: "max_tokens"`,
and a `performance` carrying only the two durations. A conversation `generate` is not reached by this route by
design: stop it with `DELETE /v1/conversations/{id}/generate`, which also
persists the partial reply (`routes.md`).

**This matters most for non-streaming calls.** A stream is cancelled by
hanging up, since the server notices the dead peer on its next write. A
non-streaming request writes nothing until done and does not poll for
disconnects, so an abandoned run keeps the GPU and blocks the queue. Call
DELETE.

**Cancellation is cooperative**: an abort flag checked between tokens and
between prefill chunks, then a normal unwind. On MLX `b1_runner` (`2.0.422+`),
a mid-prefill abort preserves completed prefill chunks (plus MTP/DFlash drafter
prefiller state) in the prefix cache so an immediate retry with an edited tail
reuses already-prefilled KV. A partial run against a conversation persists what
it produced.

### Ending thinking early

```http
POST /v1/requests/{request_id}/reasoning-end
```

Closes the run's open thinking block at the next token boundary; the run is
not stopped. The stream closes its `thinking` block, opens a `text` block and
ends as it would have. Same id rules as DELETE (every request sharing the id
is signalled):

| Response | Meaning |
|---|---|
| `200 {"signalled": N, "request_id": "..."}` | N in-flight generations were signalled. **Signalled, not closed** |
| `404` | Nothing is running under that id; usually too late |
| `422` | Malformed id |

It works where the engine can close the model's thinking format, which is
what `thinking_budget` advertises: offer the control there and only while a
`thinking` block is open. On a run with thinking off, or once the reply has
started, it is still a 200: MLX ignores it and gguf leaves it to
llama-server. It does not extend `max_tokens`; the answer gets what the
thought left. A conversation generate uses
`POST /v1/conversations/{id}/generate/reasoning-end` (`routes.md`).

**There is no cancellation stop value.** A cancelled run returns what it
generated with `stop_reason: "max_tokens"`, unless the engine had already
reported `stop_sequence`. It is indistinguishable from budget exhaustion:
**track your own cancel, never infer it from the response.**

## Discovery endpoints

`GET /v1/models`:

```jsonc
{ "object": "list", "data": [
  { "id": "...", "object": "model", "owned_by": "user",
    "provider": "mlx" | "gguf",
    "modalities": ["text", "vision"],
    "capabilities": ["chat", "vision", "thinking", "reasoning_effort"],
    "thinking_default": true,
    "sampler_defaults": { "temperature": 1.0, "top_p": 0.95, "top_k": 64, "enable_thinking": true },
    "sampler_sources":  { "...": "model | vendor | default" },
    "engine": {
      "runtime":  { "value": "mlx", "provenance": "...", "source": "..." },
      "context":  { "length": { "value": 262144, "...": "..." }, "running": { "value": 32768 } },
      "template": { "...": "which chat template is in force, incl. prefix_stable" },
      "settings": { "<field>": { "value", "configured", "auto", "reason", "provenance", "effect" } },
      "cache":    { "...": "how this model reuses a prompt" },
      "thinking": { "switch": "...", "depth": { "variable", "values", "aliases", "default",
                                                "unknown", "changes_prefix", "off" },
                    "budget": { "enforced", "reason" }, "template": "..." },
      "vision":   { "supports_system_media": true, "supports_video": true,
                    "patch_align_px": 32, "min_pixels": 65536, "max_pixels": 16777216,
                    "native_grid_px": 768, "temporal_patch_size": 2, "max_soft_tokens": null,
                    "supported_soft_tokens": null },
      "image":    null,
      "speculative": { "drafter", "type", "in_force", "drafter_backend", "block_size" },
      "decoding": { "mode": { "value": "autoregressive" }, "request_fields": { "value": null },
                    "min_branch_batch_size": { "value": 2 } },
      "health_warnings": [],
      "embedding": null,
      "audio": null
    } } ] }
```

`capabilities` is what the server will serve; `modalities` is the checkpoint
author's description. Gate on the former. Chat capabilities are `chat`,
`vision`, `system_media`, `video` (MLX video-capable checkpoints only), `audio`
(gguf only), `tools`, `thinking` (a switch detected in the template in force),
`reasoning_effort` (a detected depth control), `thinking_budget`,
`thinking_loop_guard`, `shared_prefix_batch` (`2.0.556+`, MLX multi-branch
`/v1/messages/branches`), and `layer_contrast` (`2.0.551+`: 4 native MLX
families — `qwen4*`, `qwen3_5*`, `gemma4*`, `muse_glimmer*`; `Muse`
`output_multiplier` fixed; `loop_contrast` retired `2.0.551`).
An embedding model's row lists `embedding` plus its input modalities (`text`,
`image`, `audio`, `video`) and no `chat`; its `engine.embedding` is the object
`embeddings.md` describes (with `engine.runtime.value == "coreai-ane"` and
`engine.embedding.compute == "ane"` on non-evicting Apple Neural Engine
bundles), null on non-embedding rows. An audio model's row lists `stt` or `tts`
(plus `tts_streaming`, `voice_cloning`, `tts_instruct`, `tts_prosody`) and no
`chat`; its `engine.audio` is the object `audio.md` describes (with
`engine.runtime.value == "mlx-audio"` or `"coreai-ane"` and
`engine.audio.compute == "ane"` on Apple Neural Engine speech bundles), null on
non-audio rows. Filter a chat selector on `chat`.

The `engine` object has one shape on every engine and answers for unloaded
models too. `runtime`, `context`, `settings`, `cache`, `decoding` and
`speculative` hold **facts**, `{value, provenance, source}` (`decoding` and
`speculative` are `null` on embedding rows): read `.value`
through one helper rather than at each call site. `thinking`, `vision`,
`embedding`, and `audio` are plain objects (`null` when not applicable), read
directly (`client_recipes.md`, Thinking control, gives the `thinking` shape).
What a client gates on:

- `engine.runtime.value`: `"mlx"` (`2.0.527+`; legacy servers emitted `"mlx-vlm"`), `"llama.cpp"`, `"mlx-audio"`, or `"coreai-ane"`.
- `engine.context.length.value`: the model's window (null where the files do
  not say). Size a prompt against it rather than learning the ceiling from a
  400. `engine.context.running.value` is the context llama-server actually
  allocated for a loaded gguf model; it is null before a load, and on MLX,
  which allocates none up front.
- `engine.thinking.depth.values`: the `reasoning_effort` vocabulary.
- `engine.vision`: derived vision geometry on MLX and GGUF vision models
  (`supports_system_media`, `supports_video`, `patch_align_px`, `min_pixels`,
  `max_pixels`, `native_grid_px`, `temporal_patch_size`, `max_soft_tokens`,
  `supported_soft_tokens`). On Gemma 4, `supported_soft_tokens` lists discrete
  tiers `[70, 140, 280, 560, 1120]` (`MLXModelConfig.image_max_tokens` caps
  per-image budgets; `2.0.552+`). Snap client-side crops/webcam frames to
  `patch_align_px` and `>= min_pixels` to hit MLX's zero-resample fast path
  (incl. Muse/Mistral zero-resample short-circuits from `2.0.552+`), and pad
  zero-MP4 video frame bursts to multiples of `temporal_patch_size`.
- `engine.settings.metal_keep_alive`: bounded post-activity Metal residency
  keep-alive seconds on both MLX (`HEYLOOK_MLX_METAL_KEEP_ALIVE_S`, default
  `120`) and gguf.
- `engine.decoding`: `mode.value` (`"autoregressive"`; text diffusion retired in
  `2.0.527`), `request_fields.value` (the request fields this engine path reads;
  null means every sampler field — hide a control whose field is not listed),
  `continue_final_message`, `min_branch_batch_size` (`2` on
  `"shared_prefix_batch"` MLX models from `2.0.556+`; `not_applicable` on GGUF),
  and on MLX `runner.value` (`"b1_runner"`), `model_backend`, `mlx_build`,
  `sdpa_window_size`, `sdpa_d512`, `kernels` (`2.0.510+`), plus optional
  `prefix_snapshot` and distributed `pipeline`.
- `engine.cache`: prompt-cache profile as Facts. On MLX: `reuse_mode`
  (`"cow_prefix"`, `"cow_prefix_recurrent"`, or `"uncached"` when a custom cache
  topology cannot be snapshotted), `image_reuse` (`true` on cached `b1_runner`
  vision models; `not_applicable` on text-only), `checkpoint_interval`,
  `checkpoint_captures`, `checkpoint_entries` (`64`, raised in `2.0.501`),
  `memory_budget_bytes` (`APC_MEMORY_SHARE` of the Metal working set,
  overridable by server env `APC_MEMORY_MAX_GB`), `vision_cache_budget_bytes`
  (`2.0.510+`), `warm_open_user_turn` (`2.0.526+`), and `disk` (`false`). On
  gguf: `reuse_class` (`"checkpointed"` vs `"truncates anywhere"`), `kv_shift`,
  `ram_budget_mib`, `checkpoints`, and `checkpoint_min_spacing`.
- `engine.health_warnings` (`2.0.502`/`2.0.510+`): metadata-only checkpoint
  warnings (e.g. `high_default_reasoning_effort`, `unquantized_large_checkpoint`,
  4-bit vision tower).
- `engine.template.prefix_stable` and `engine.template.caps`: whether multi-turn
  prompts extend prior prefixes cleanly (`prefix_stable.value`), plus
  llama-server's report of what the template accepts (`chat_template_caps`), a
  fact whose `.value` is a name-to-bool map on a loaded gguf model; `unknown`
  (null) while unloaded, `not_applicable` on MLX.

`thinking_default` is what thinking resolves to when the request says nothing;
label a "model default" control with it. `sampler_defaults` is a flat map of
what every sampler key resolves to for a silent request (its `enable_thinking`
equals `thinking_default`).

MLX's `vision` capability and its refusal come from one resolver, so they
cannot disagree. Three arms stay open, so handle the refusal regardless:

- A vision-capable MLX model refuses an image on a non-user turn (except
  `system` images on models advertising `"system_media"`). gguf accepts it.
- An explicit `capabilities` list in the model's config (`heylook.toml`, or a
  `model.heylook.toml` beside the weights) is an **override** honoured
  verbatim on either provider.
- gguf has no guard of its own. It advertises `vision` only when the model has
  an mmproj projector (a declared modality alone advertises nothing; `audio`
  needs the projector and the modality), then forwards the block to
  `llama-server`. A 400 from llama-server becomes the same refusal (a 400, or
  an in-band `invalid_request_error`); any other llama-server status is a 500
  or `api_error`. The status and error type match MLX, but the message is
  llama-server's own text, so never string-match refusal messages across
  engines. If llama-server accepts the block and ignores it, nothing refuses:
  a 200 describing an image the model never used, decided by the model's
  packaging.

### Image cost

```http
POST /v1/models/{id}/image-plan
{"sizes": [[1920, 1080], [4032, 3024]], "max_tokens": 256}
```

Takes 1 to 16 `[width, height]` pairs, each side 1 to 16384 (the size each
image will be sent at), plus an optional `max_tokens` (`16..16384`) per-image
vision token budget. Returns `{model_id, engine, images: [{size, tokens,
target, recommended?, recommended_tokens?}], max_tokens?, estimated?, source}`
(`engine` is `"mlx"` or `"llama.cpp"`): the prompt tokens each image adds, the
size the engine resizes it to (`target` is null on resident gguf, where
llama.cpp does not say), and — whenever `max_tokens` is provided — patch-aligned
`recommended` `[width, height]` dimensions with `recommended_tokens`. When the
model is resident, counts come directly from the loaded MLX processor or
llama-server token counter. When unloaded (`2.0.528+`/`2.0.530+`), planning
still **never loads weights or spawns a subprocess**: vision models with static
checkpoint / `mmproj` patch geometry return `200` with `estimated: true`;
definitively text-only models return **400**; unloaded vision/unknown models
missing static patch geometry return **409**.

### Loading

`POST /v1/models/{id}/load[?warm=true&warm_vision=true]` loads a model ahead of
the first request. Unknown or disabled id is a 400; busy (every loaded model
generating) is a 503 with `Retry-After`; any real load failure is a 500, the
same split `/v1/messages` makes. `warm=true` also runs a 1-token generation to
pay the Metal kernel JIT, behind the global generation gate (and
`warm_vision=true` additionally warms a VLM's vision tower on a tiny synthetic
image); a failed warm is still a 200 with `warmed: false` and `warm_error`, and
the model is loaded either way. Calling `/load` on an STT, TTS, or `coreai-ane`
embedding model preloads (and with `warm=true`, warms) it inside its isolated
worker (`AudioRouter` or `CoreAIRouter`) without evicting the resident LLM or
touching the LLM gate.

One model is resident by default (LRU eviction), and one engine family at a
time: loading an MLX model evicts resident gguf models and the reverse.

`GET /v1/capabilities` returns `server_version`, Metal device
info, an `endpoints` map and `features` (`optimizations` was removed in `2.0.390` with `orjson`). Remote media URL fetches across images, video, embedding media, and TTS `ref_audio` resolve once at connect time with dual-stack fallback, refuse non-public IPs including Tailscale `100.64.0.0/10` CGNAT (send tailnet media inline/base64), and enforce a `120` s wall-clock download deadline.

`/v1/models` does not say which models are loaded. `GET /v1/system/metrics`
does: its `models` object is keyed by the ids resident now, each with context
use, memory, requests active and queued, and (on MLX, `2.0.510+`)
`prefix_cache_mb` / `prefix_cache_entries` and `vision_cache_mb` /
`vision_cache_entries`.

A model id is the model's directory or file name, and the routes take it as a
path segment. Percent-encode it when building a URL
(`urllib.parse.quote(model_id, safe="")`, `encodeURIComponent`).
