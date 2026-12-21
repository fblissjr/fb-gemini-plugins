# Adding heylook beside a Gemini integration

For an app whose provider layer already speaks the Gemini
`generateContent` / `streamGenerateContent` API and is gaining heylook as a
second backend.

## Field mapping

| Gemini | heylook `/v1/messages` |
|---|---|
| `x-goog-api-key` | `x-api-key` or `Authorization: Bearer` (required when the server's access gate is on; ignored when unset) |
| `systemInstruction.parts[].text` (and inline reference images) | `system` (top-level string, or `[TextBlock \| ImageBlock]` list on models with `"system_media"`) |
| `contents[]` | `messages[]` |
| `contents[].role: "user"` | `role: "user"` |
| `contents[].role: "model"` | `role: "assistant"` |
| `parts[].text` | `{ "type": "text", "text": ... }` |
| `parts[].inlineData { mimeType, data }` | `{ "type": "image", "source": { "type": "base64", "media_type": ..., "data": ... } }` (or `type: "video"` on `"video"` MLX models) |
| `parts[].fileData { fileUri }` | `{ "type": "image", "source": { "type": "url", "url": ... } }` (or `type: "video"` with `frames` / `base64` / `url`) |
| `generationConfig.maxOutputTokens` | `max_tokens` |
| `generationConfig.temperature` | `temperature` |
| `generationConfig.topP` / `topK` | `top_p` / `top_k` |
| `generationConfig.seed` | `seed` |
| `generationConfig.stopSequences` | `stop_sequences` (matched on reply text only, not thinking) |
| `generationConfig.responseMimeType` + `responseSchema` | **`response_format` is removed (`422`)** — we do not use grammar-constrained decoding; specify the format in `system` (or a text `addon` preset) or use `tools`, and validate client-side |
| `generationConfig.thinkingConfig` | `thinking` (bool, or `{"type", "budget_tokens", "prefix"}` on capable models; `prefix` <= 4096 chars pre-injects thought onset) plus `reasoning_effort` in the model's own vocabulary and optional `preserve_thinking` |
| `generationConfig.candidateCount` (shared prefix) | `POST /v1/messages/branches` (`2..8` lockstep MLX arms on `"shared_prefix_batch"` models, single `B=1` prefill, multiplexed `branch_index` SSE + `branches_stop`) |
| *(no direct Gemini equivalent)* | `top_n_sigma`, `xtc_probability`/`xtc_threshold` (MLX deterministic reply-only `SS_XTC`, lossless under drafting; GGUF coin-flip), `cache_prompt: false` bypass (`2.0.498+`) |
| `candidates[].content.parts[].text` | a `text` output block |
| `candidates[].finishReason` | `stop_reason` (`end_turn` / `max_tokens` / `stop_sequence` / `tool_use`) |
| `usageMetadata.promptTokenCount` | `usage.input_tokens + usage.cache_read_input_tokens` (`input_tokens` alone is only what this request processed) |
| `usageMetadata.cachedContentTokenCount` | `usage.cache_read_input_tokens` |
| `usageMetadata.candidatesTokenCount` | `usage.output_tokens` |
| streaming chunk `candidates[].content.parts[].text` | `content_block_delta` → `delta.text` |

Both `inlineData.data` and heylook's `data` are **raw base64 without a
`data:` prefix**, so that field ports across unchanged. The surrounding block
shape does not.

## Structural mismatches worth planning around

**Model ids are install-local.** Gemini ids are global constants you can
ship in a config file. heylook's registry is override-only — a model under a
scanned folder is served with derived defaults — so its roster reflects
whatever the operator has downloaded. Resolve from `/v1/models` at runtime
and select by capability. A provider abstraction that treats "model name" as
a static enum needs a discovery seam before heylook fits it.

**Capabilities are per-model, not per-provider.** With Gemini you can assume
vision. With heylook, one served model does vision, another is text-only,
and only gguf models take audio. Read `capabilities` on each `/v1/models`
row and gate the features you expose — then handle the refusal anyway. Gating
is not sufficient: gguf models carry no capability guard, and an operator can
override a model's `capabilities` outright (`references/auth_and_discovery.md`,
discovery endpoints). Gemini has no equivalent of a model that advertises a
modality and then declines it.

**Message roles are validated by the model's own chat template, not by the
server.** Gemini enforces strict `user`/`model` alternation itself. heylook
passes messages through to whichever template the checkpoint ships, and
templates disagree: some reject a system message appearing mid-conversation,
some reject two leading system messages, and a raised jinja exception on the
gguf path surfaces as a 500. Keep to one leading system prompt via the
top-level `system` field, then strict alternation. Do not assume a shape
works because it worked on another model.

**Reasoning is a separate block, not concatenated parts.** Gemini returns
one candidate whose parts you join. heylook returns typed blocks where
`thinking` and `text` are distinct. Joining everything puts the model's
reasoning into your product's output.

**Do not port Gemini's `responseSchema` to `response_format`.** Grammar-constrained `response_format` was removed from `/v1/messages` in `2.0.469` and returns **422** (we do not use grammar/outlines constrained decoding). Ask for the format in `system` (or a composable text `addon` preset) or use Anthropic `tools`, and parse/validate defensively in your client. There are no `logprobs` (removed, 422).

**Latency has a different first-request shape.** Gemini is a warm hosted
endpoint. heylook loads nothing at startup and keeps one model resident by
default, so the first request to a model pays its load, and alternating
between two models can reload on every call. Worse than slow: the load runs
before the response begins, so a cold load puts nothing on the connection and
a non-streaming client cannot tell it from a hang. Pre-warm with `POST
/v1/models/{id}/load`, add `?warm=true` only for startup or a model switch
(it takes the generation gate), and batch work by model. Switching between an
MLX and a gguf model also evicts the other family.

**Backpressure is real and normal.** Gemini answers 429 under quota.
heylook answers 503 with `Retry-After` because it serialises generation for
a single user. Treat it as a queue, not a quota — retry rather than degrade.

**Prefix caching is automatic, with an optional warm route.** Gemini offers an
explicit `cachedContents` resource that you create and reference by name.
heylook caches KV prefixes automatically in memory across requests (`b1_runner`
prefix-scoped CoW prefix cache + per-image/video `VisionFeatureCache` on MLX;
slot cache + `-cram` on gguf). Keep shared instructions and pinned reference
images in top-level `system` (on `"system_media"` models), place static context
before variable queries in `user_only` prompts, replay prior assistant
`thinking` blocks in `messages`, and optionally pre-warm prefixes off the
critical path with `POST /v1/cache/warm` (`messages: []` or
`open_final_user_turn: true`). Adding or swapping a later user image/video
reuses earlier prefixes and cached ViT features on `b1_runner` (models with
uncacheable custom cache topologies report `reuse_mode: "uncached"`).

## Provider-abstraction seams this implies

If the app's provider interface was shaped around Gemini, five seams usually
need to exist before heylook fits cleanly:

1. **Model discovery** — a call that lists models and their capabilities,
   rather than a static enum.
2. **Capability gating** — feature flags derived per model, not per provider.
3. **Reasoning channel** — somewhere for `thinking` content to go that is not
   the answer.
4. **Retry on backpressure** — a 503-with-`Retry-After` path distinct from a
   hard failure.
5. **Cancellation** — a client-chosen request id carried on every call and a
   path that `DELETE`s it. Against a hosted provider an abandoned request is
   somebody else's capacity problem; against a single-user local server it
   holds the GPU and blocks the queue, and heylook does not poll for
   disconnects on the non-streaming path.

All five are things heylook makes visible rather than things it invents;
they exist against hosted providers too, just less often.

## Keeping images working across both

Gemini accepts large `inlineData` and does its own downscaling.
`/v1/messages` does not resize at all, so a payload that was fine for Gemini
arrives at a local vision tower at full resolution and is paid for in vision
tokens and prefill. Resize in the shared path before the provider split (and
when `engine.vision.patch_align_px` is available, snap dimensions to the patch
grid to hit MLX's zero-resample fast path). `/v1/models/{id}/image-plan`
reports what a size costs the model (exact when loaded, or static checkpoint
estimates with `estimated: true` when unloaded on `2.0.528+`), the size its
engine resizes to, and (with optional `max_tokens`) patch-aligned `recommended`
dimensions. `docs/api_integration/*.md` (modularized from `docs/api_integration.md` in `2.0.554+`) and `client_recipes.md`.
