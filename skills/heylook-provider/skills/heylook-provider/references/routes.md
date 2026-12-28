# Every heylook route

All `/v1` operations (plus `/health` and `/login`), grouped by who calls them.
An inference integration needs only the first group; the rest is here so a
client knows what exists. Request and response shapes are in the running
server's `/openapi.json`; heylook's own contract for each group is modularized
under `docs/api_contract.md` -> `docs/api_contract/*.md` (and integration guides
under `docs/api_integration.md` -> `docs/api_integration/*.md`, `2.0.554+`). When the server-wide access
gate is enabled (`HEYLOOK_API_KEY` or mode-`0600` `<HOME>/.heylook/api_key`),
every route except `/health` and `/login` assets requires `x-api-key`,
`Authorization: Bearer`, or a `/login` session cookie (`auth_and_discovery.md`,
Access). "Admin" additionally marks routes behind optional `HEYLOOK_ADMIN_TOKEN`
(`X-Heylook-Admin-Token`, headless callers only — the web UI never sends it).
Every route sits behind the Host check and the always-on `Origin` /
`Sec-Fetch-Site` check on state-changing methods.

Read from heylook's `docs/api_integration.md` §9 and checked against the
generated OpenAPI document at the version in SKILL.md's frontmatter: the
tables below cover every operation it lists.

## Choosing your surface

| Dimension | Direct `POST /v1/messages` | Presets + `/v1/messages` | Conversation Store `/v1/conversations/{id}/generate` |
|---|---|---|---|
| **System prompt** | Top-level `system` string or `TextBlock\|ImageBlock` list (`system_prompt` -> 422) | Preset `system_prompt` (+ `prompt_mode`: `replace\|prepend\|append`, optional `system_media`) composed into `system` (empty/`null` leaves existing prompt alone) | `system_prompt` + `system_media` columns on the conversation |
| **Thinking keys** | `thinking` (bool or `{type, budget_tokens}`; `0` uncaps model default), `reasoning_effort` | Stored as `enable_thinking` + `thinking_budget_tokens`; `POST /v1/presets/resolve` translates to `thinking` (or client renames manually) | Store keys: `enable_thinking`, `thinking_budget_tokens`, `reasoning_effort` |
| **Unknown / bad keys** | Refused list (`preset`/`preset_id`/`sampler` etc.) -> 422; other unknown keys silently ignored | Stored `params` 422-validated on write; `/v1/presets/resolve` statically filters unsupported capabilities/depths and reports `dropped` without loading the model | Stored `params` 422-validated on write; one-shot `overrides` silently drops unknown/unsupported keys |
| **History & media** | Client owns history; `image`/`audio`/`video` (`frames` burst or `base64`/`url`) | Client owns history; `/v1/presets/resolve` inlines blob `system_media` as base64; portable base64 `system_media` in JSON/ZIP export; `POST /v1/presets/sync` for batch sync | Server SQLite (WAL) store; nested `source` only; media relocated to `/media/{media_id}` (HTTP `Range`) & `/system-media/{media_id}` |
| **Cancel / End thinking** | `DELETE /v1/requests/{id}`, `POST /v1/requests/{id}/reasoning-end`; disconnect stops SSE | Same as `/v1/messages` | `DELETE /v1/conversations/{id}/generate`, `POST .../generate/reasoning-end`; run **outlives** disconnect |

## Parallel residency pools & workload placement

heylook separates models into **three independent residency pools** that never
evict one another and execute concurrently across process and accelerator
boundaries (`docs/api_integration.md` §12):

| Pool | `/v1/models` discriminator | Capacity | Concurrency & placement |
|---|---|---|---|
| **Main GPU (`ModelRouter`)** | `chat` LLMs and GPU embeddings (`mlx`, `llama.cpp`) | `max_loaded_models` (default `1`) | Serialized behind one FIFO `GenerationGate`; switching `mlx` <-> `gguf` evicts the other family. Keep background embeddings off this pool during live chat (otherwise a GPU embedding call evicts the resident LLM). |
| **MLX Audio sidecar (`AudioRouter`)** | `engine.runtime.value == "mlx-audio"` (streaming TTS / MLX STT) | Multi-model until unloaded | Separate OS process & Metal queue — streams TTS concurrently with LLM decoding; internal calls serialize behind one worker lock. Unify built-in + cloned voices on one donor-backed `CustomVoice` model (`voice_cloning` + `tts_instruct` + `tts_prosody`). |
| **CoreAI ANE sidecar (`CoreAIRouter`)** | `engine.runtime.value == "coreai-ane"` (`compute == "ane"` STT & embeddings) | `4` co-resident models | Separate **Apple Neural Engine** silicon — zero Metal contention and zero LLM eviction. Prefer ANE STT over MLX STT so transcription + CPU `acoustics` overlap Metal `POST /v1/cache/warm` (`open_final_user_turn: true`) and never contend with TTS; pause/cancel background ANE embeds during active STT. |

## Inference

| Route | Purpose |
|---|---|
| `POST /v1/messages` | The inference wire, incl. `system` image blocks, user-turn `video` blocks, `thinking.prefix`, `preserve_thinking`, `top_n_sigma`, and `xtc_*` (`wire_reference.md`) |
| `POST /v1/messages/branches` | Shared-prefix `2..8`-arm MLX batch inference (single `B=1` prefill, `ForkedPrefixKVCache` + 2-kernel Metal cascade, `BranchArmParams`, `branch_index` SSE multiplexing + `branches_stop`, `2.0.556+`–`2.0.557+`) |
| `POST /v1/cache/warm` | Prefill-only prefix warm (`messages: []` system-only or `open_final_user_turn: true` trailing media warm; supports `thinking.prefix` only when `messages` ends with a `user` turn and `open_final_user_turn: false`, `400` otherwise; `background: true` (`2.0.582+`) runs only on a loaded, idle MLX model, gives way to real requests, else answers `skipped`; cancellable via `DELETE /v1/requests/{id}`) |
| `GET /v1/models` | Served models, capabilities, the `engine` object (incl. `vision`, `embedding`, `audio`) |
| `GET /v1/capabilities` | Server version, features, Metal info, endpoint feature flags (`messages.supports_system_media`/`supports_video`, `cache_warm`, `embeddings.supports_coreai_ane`, `audio_*`) |
| `POST /v1/models/{id}/load[?warm=true&warm_vision=true]` | Pay a model load up front (chat, GPU embedding, and non-evicting audio / `coreai-ane` embedding models) |
| `POST /v1/models/{id}/image-plan` | Tokens, resize target, and optional `max_tokens` patch-aligned `recommended` dimensions; `budgets` (one per size, or null; `2.0.586+`) prices images that carry a block `max_tokens` — exact when resident, static `estimated: true` when unloaded with patch geometry (`2.0.528+`; 409 if static geometry unavailable, 400 text-only) |
| `DELETE /v1/requests/{request_id}` | Cancel by `X-Request-ID` across `/v1/messages`, `/v1/cache/warm`, `/v1/embeddings` (incl. `coreai-ane`), and `/v1/audio/*` |
| `POST /v1/requests/{request_id}/reasoning-end` | Close the open thinking block early, by `X-Request-ID` (`auth_and_discovery.md`) |
| `POST /v1/embeddings` | One vector per input item across MLX, gguf, and non-evicting `coreai-ane` (`embeddings.md`) |
| `POST /v1/audio/transcriptions` | Multipart WAV STT on an isolated MLX or CoreAI/CoreML ANE worker with concurrent stateless `acoustics` (`audio.md`) |
| `POST /v1/audio/speech` | Streaming containerless PCM16 or WAV TTS with optional `instruct` and continuous `prosody` steering (`audio.md`) |
| `GET/POST /v1/audio/voices`, `DELETE /v1/audio/voices/{name}` | List (optional `?owner_app=`), register (with `owner_app`, upload `acoustics`, and quotas), or globally delete model-agnostic named TTS voices with multi-model 3-cache eviction and cross-model built-in name guard (`audio.md`; compat `DELETE /v1/audio/voices/{model}/{name}` retained) |

## Conversation store

A server-side alternative to keeping history in the client: the server stores
messages and media (SQLite WAL) and builds each request from them. heylook's own
chat page uses it.

| Route | Purpose |
|---|---|
| `GET/POST /v1/conversations` | List `{conversations, total}` (each row includes `generating: bool`, not paged); create (201) from `{title, model_id?, system_prompt?, system_media?, params?, applied_preset_id?, applied_preset_ids?}`, answered with the whole conversation (`id`, `messages: []`, ...) |
| `GET/PUT/DELETE /v1/conversations/{id}` | Read with messages (`generating: bool` included); patch metadata (`system_prompt`, `system_media`, `params`, `applied_preset_id`, `applied_preset_ids`, `model_id`, `title` non-empty); delete (media included) |
| `POST /v1/conversations/{id}/clone` | Copy a conversation, media included |
| `POST /v1/conversations/{id}/messages` | Append a message `{role, content, thinking?}` |
| `DELETE /v1/conversations/{id}/messages?after={pos}` | Truncate: delete every message after a position |
| `PUT/DELETE /v1/conversations/{id}/messages/{msg_id}` | Edit or delete one message |
| `POST /v1/conversations/{id}/generate` | Generate into the conversation |
| `DELETE /v1/conversations/{id}/generate` | Stop the active generation; the partial persists. 404 when none is active |
| `POST /v1/conversations/{id}/generate/reasoning-end` | Close the active generation's open thinking block; `{"signalled": 1, "conversation_id"}`, 404 when none is active |
| `POST /v1/conversations/{id}/prompt` | The exact prompt string generate would feed the model; persists nothing |
| `GET /v1/conversations/{id}/media/{media_id}` | A stored image, audio, or video blob (supports HTTP `Range` / `206 Partial Content` / `Accept-Ranges: bytes` for video scrubbing) |
| `GET /v1/conversations/{id}/system-media/{media_id}` | A stored conversation `system_media` image blob (`Cache-Control: immutable`) |

**What differs from `/v1/messages`:**

- **The server builds the request.** `generate` takes
  `{mode: "append"|"regenerate"|"continue", message_id?, user_content?,
  overrides?, stop_sequences?}` (`user_content` is a string or a block list,
  as on `/v1/messages`) and reads the conversation's `system_prompt`,
  `params`, `model_id` and rows. `append` stores `user_content` as a new user
  turn first; `regenerate` replaces everything from the `message_id` anchor;
  `continue` extends the anchor row. `overrides` layers one-shot sampler
  values (and `model`) over the stored `params`.
- **`params` and `overrides` use the store's key names, not the wire's.**
  The keys are exactly `temperature`, `top_p`, `top_k`, `min_p`, `top_n_sigma`,
  `xtc_probability`, `xtc_threshold`, `max_tokens`, `repetition_penalty`,
  `repetition_context_size`, `presence_penalty`, `layer_contrast`,
  `enable_thinking`, `reasoning_effort`, `preserve_thinking`,
  `thinking_loop_guard`, `seed`, `thinking_budget_tokens` and `thinking_prefix`
  (`2.0.564+`, the text that opens the model's thinking; `loop_contrast` retired
  `2.0.551`), plus `model` in `overrides`. Anything else is **dropped silently**, so `{"thinking": false}`
  in `overrides` leaves thinking at the model's default. So is a key the model
  lacks the capability for (`enable_thinking` needs `thinking`,
  `reasoning_effort` needs `reasoning_effort`, `thinking_budget_tokens` needs
  `thinking_budget`, `thinking_loop_guard` needs `thinking_loop_guard`,
  `thinking_prefix` needs `thinking`). A stored `thinking_prefix` is also left
  off on `continue`, on a prompt ending in an assistant turn, and whenever
  thinking resolves off (explicit off, an off depth, the model's default switch,
  or a model default depth that is an off value — `heylook.toml`
  `reasoning_effort`, else the template's default, `2.0.565+`), where the
  engines would refuse it; it stays stored. When it is sent, the conversation
  stream opens the reply's thinking with it and the saved row's `thinking`
  starts with it (`2.0.565+`); `/v1/messages` still does not repeat a prefix.
- **One extra event, always last.** The stream is the `/v1/messages` grammar
  plus `event: heylook_saved`, carrying `end_reason`
  (`complete`, `aborted` or `error`), the stored rows this run wrote in
  `messages` (the new user turn and the reply, not the whole thread),
  `dropped_media` and `timing` (the same object as `message_stop.performance`).
  Merge those rows into client state by `id`, not by counting positions.
- **Stop it with `DELETE /v1/conversations/{id}/generate`.** `DELETE
  /v1/requests/{id}` does not reach a conversation generate, even with the
  `X-Request-ID` it was sent with.
- **An `error` event does not end the saga.** It may precede `heylook_saved`,
  and a partial reply still persists. On `/v1/messages` an error event ends
  the stream.
- **Persistence is server-owned and detached from the HTTP stream.** A
  conversation generation runs in a background task (`_Run`) on the server, so
  client disconnect does **not** abort it: the server completes generation and
  commits the full reply (use `GET /v1/conversations/{id}` and its `generating`
  flag when reconnecting; call `DELETE /v1/conversations/{id}/generate` to
  explicitly abort and persist a partial reply). Errors before any output
  persist nothing; a failed regenerate or continue leaves the thread untouched.
- **`applied_preset_ids` / `applied_preset_id` track explicit preset actions only.** `applied_preset_ids` (`list[str]`, `2.0.433+`) stores the ordered provenance stack and bidirectionally mirrors legacy scalar `applied_preset_id` (first/primary preset id; `null`/`[]` clears; backfilled on read and preserved on clone). Never inferred from matching fields and never placed inside `params`. If a referenced preset is deleted, clients treat a dangling id as no stamp.
- **Universal `system_media` hoisting (`2.0.438+`):** When a conversation carries `system_media` and the target model supports `"vision"` without native `"system_media"` (e.g. Gemma 4 or GGUF VLMs), `generate` dynamically prepends those images onto the first `user` turn at request-build time without mutating stored messages (and MLX `b1_runner` inserts an APC prefix checkpoint right after leading Turn-1 images so multiple chats sharing the same preset + images reuse the visual KV prefix). Text-only models drop `system_media` into `dropped_media`.
- **One generation per conversation.** While one runs, a second `generate`,
  any message write and a conversation delete are each a 409
  `{"error":{"code":"generation_in_progress"}}`. Metadata `PUT`s stay open.
- **Unknown fields are ignored, not refused.** Unlike `/v1/messages`, this
  route has no 422 for retired fields.
- **A stored `params` bag is validated on write, and a bad one is a 422.** This
  covers conversations and presets, create and update, with the same
  key names and ranges as above. An unknown key or a bad value (`top_p: "high"`)
  is a 422 naming it, and a `null` is not stored. It is the opposite of
  `overrides` on `generate`, which drops unknown keys silently.
- **Stored media comes back by reference.** Send base64 as usual; the stored
  block becomes `{"type": "image", "source": {"type": "url", "url":
  "/v1/conversations/{id}/media/{media_id}", "media_type", "media_id"}}`, and
  the bytes are served from that URL with `Cache-Control: immutable`. Media
  the target model cannot take is dropped from the request and counted in
  `dropped_media`.
- **Messages carry both `content` and `content_blocks`**: the flattened text,
  and the full stored block list. `PUT /v1/conversations/{id}` returns the
  conversation **without** its messages.
- **A stored thinking depth the model does not offer is dropped**, and the
  model runs at its default; `/v1/messages` answers 400 instead.
- **`prompt`** takes the same body as `generate` plus `edits`, and returns
  `{prompt, model_id, provider, mode, continuation, dropped_media,
  unrendered_media, char_count, markers}`, rendered by the model's own
  template. 409 when the model is not resident: a preview never loads one.
  On MLX images in history are not rendered into it.

## Presets

| Route | Purpose |
|---|---|
| `GET /v1/presets/schema` | Machine-readable preset & sampler contract (`{channels, kinds, sampler_fields}`) derived from `ChatRequest` bounds & `SAMPLER_FIELD_SPECS`, including structured `help` (`{summary, when_to_use, watch_out, sweet_spot, badges}` from `VALID_HELP_BADGES`, `2.0.555+`) |
| `GET/POST /v1/presets` | List `{presets, total}` (not paged; optional `?kind=`, `?namespace=` empty for personal, and `?tag=` filters); create (201; optional `description` `v9`, `system_media`, `tags`, `external_key`, `seeded_sha256`, `prompt_mode`, `composition`; duplicate `name` or `external_key` 409, blank 400) |
| `GET /v1/presets/{id_or_key}` | Fetch one preset by internal `id` first, falling back to `external_key` (accepts slash-containing keys such as `writing/editor` raw or percent-encoded) |
| `PUT/DELETE /v1/presets/{id}` | Patch top-level fields (`name`, `description`, `system_prompt`, `system_media`, `params`, `tags`, `external_key`, `seeded_sha256`, `prompt_mode`, `composition`; omitting `system_media` preserves images, `[]` clears; `description: null|""` clears; duplicate `name`/`external_key` 409), delete (resolves `id` or `external_key`, including slash-containing keys via `{preset_id:path}` on `2.0.459+`) |
| `GET /v1/presets/{id}/system-media/{media_id}` | A stored preset `system_media` image blob |
| `GET /v1/presets/export[?format=json\|md&id=<id_or_key>]` | Export one preset or all presets as `.json` (inlining stored `system_media` as portable base64), `.md` (with `description` frontmatter), or a safe flat ZIP archive (`Cache-Control: no-store`, `X-Content-Type-Options: nosniff`; `404` when empty/missing; `2.0.460+`) |
| `POST /v1/presets/import[?dry_run=true\|false&overwrite=false\|true]` | Multipart upload of `.json`, `.md`/`.markdown` (supports folded-scalar YAML `description`), or `.zip` preset files parsed server-side via `preset_io.py` and planned/applied through the shared sync engine (`dry_run=true` default; `413` over size cap, `400` on invalid/duplicate input; `2.0.460+`) |
| `POST /v1/presets/sync` | Idempotent batch sync (`mode: "dry_run" \| "apply"`, default `"dry_run"`; flags `overwrite`, `auto_update`, `sync_params`, `reset_params`; preserves/updates `description`, `prompt_mode`, `composition`, & `tags`; `409` on name/`external_key` collision) |
| `POST /v1/presets/resolve` | Chain one or more presets (`presets: [id \| external_key \| exact name]`) left-to-right, optionally fitted to `model` (`model` optional on `2.0.448+`), with optional caller `system`, `system_override`, `params`, and `inline_media` (`true` default; `false` keeps compact blob URL refs), recursively expanding recipe `composition` stacks (`404` missing ref, `400` cycle/depth > 4, max 64 expanded) and returning `{model, messages_payload, resolved_system_prompt, resolved_system_media, system_media_placement, resolved_params, resolved_presets, resolved_tags, system_segments, param_sources, shadowed, dropped}` without loading an unloaded model |
| `GET /v1/presets/{id_or_key}/resolve[?model=<id>]` | Convenience single-preset resolver (`id` first, fallback `external_key`; optional `model`, `system`, `system_override`, and `inline_media` query params) returning the same resolved shape without loading the model |
| `GET /v1/presets/snapshots` | List managed disk prefix snapshots cached for presets (reads safetensors headers only) |
| `POST/DELETE /v1/presets/{id}/snapshot` | Warm and save a preset's text system-prompt prefix snapshot on the loaded MLX model (409 if not loaded or snapshot identity mismatches), or delete its managed snapshot(s) |
| `POST /v1/presets/{id}/snapshot/load` | Preload an existing managed prefix snapshot for `(preset_id, model_id)` into the currently loaded MLX model's prefix cache (409 if not loaded or model/template/weight identity mismatches — fails closed) |

A preset is a named base, add-on, media pack, sampler profile, bundle, or reference-based
recipe combining `system_prompt`, optional `system_media` (portable base64 in
JSON/ZIP preset export/import), sampler `params`, optional `tags`, and sync/composition metadata:

- **`external_key`** (`str | null`, unique when non-null): stable external id
  for rename-safe lookups (`GET /v1/presets/{id_or_key}`) and batch sync.
- **`seeded_sha256`** (`str | null`): SHA-256 hex digest of the upstream
  `system_prompt` when last seeded/synced; enables 3-way `auto_update`.
- **`prompt_sha256`** (`str | null`, read-only): server-computed SHA-256 hex
  digest of `\r\n`/`\r`-normalized `system_prompt`, or `null` when empty.
- **`prompt_mode`** (`"replace" | "prepend" | "append"`, default `"replace"`):
  controls how `system_prompt` composes when presets are chained (`prepend` and
  `append` join with `\n\n`; empty/`null` prompts make no claim under the
  **override-box rule** and leave existing text intact).
- **`composition`** (`list[str] | null`, `2.0.433+`): ordered list of preset
  references (`id`, `external_key`, or exact `name`) expanded recursively
  left-to-right by `/v1/presets/resolve` (fail-loud `404` naming missing ref
  and parent recipe, `400` on cycles or nesting depth `> 4`, max `64` expanded
  presets).
- **`tags`** (`list[str]`, normalized lowercase unique, max 32, `2.0.448+`):
  declared metadata tags unioned into `resolved_tags` on `/v1/presets/resolve`
  (filterable via `?tag=`).
- **`kind`** (`"base" | "addon" | "media" | "sampler" | "bundle" | "recipe"`,
  read-only; `"media"` added `2.0.448`, `"lens"` renamed to `"addon"` in
  `2.0.456`): server-derived semantic role from stored fields (`composition`
  -> `recipe`; `prepend`/`append` text -> `addon`; `system_media` only ->
  `media`; params only OR empty params carrying `"reset"` tag -> `sampler`;
  `replace` content + params -> `bundle`; `replace` content only -> `base`).
- **`channels`** (`list[str]`, read-only, `2.0.448+`): orthogonal channels
  populated on the row among `"text"`, `"media"`, `"params"`, `"tags"`.
- **`namespace`** (`str | null`, read-only, `2.0.433+`, `/` delimiter added in
  `2.0.437+`): client/app namespace derived from the `external_key` prefix
  before the earliest `:` or `/` (`null` for personal presets).

**`/v1/messages` remains strictly stateless** (`preset`, `preset_id`, and
`sampler` all return `422` pointing to `POST /v1/presets/resolve`). Preferred
integration workflow:

1. **Sync app/repo presets via `POST /v1/presets/sync`:** send
   `{presets: [{external_key?, name, system_prompt?, params?, system_media?, prompt_mode?, composition?}], mode: "dry_run"|"apply", overwrite: false, auto_update: false, sync_params: false, reset_params: false}`.
   Matching checks `external_key` first (preserving any user-renamed `name` on
   the server), then falls back to `name` (stamping an unused `external_key`;
   `409` on collision). With `auto_update: true`, changed existing presets
   update **only** when `remote.seeded_sha256` is non-null and equals
   `remote.prompt_sha256` — user-edited or manually created unseeded presets are
   never clobbered and return `action: "skip_existing"` with
   `remote_system_prompt` plus `prompt_diff`/`param_diffs`. `mode: "apply"`
   stamps `seeded_sha256` on creates/updates and invalidates cached prefix
   snapshots when `system_prompt`, `system_media`, thinking params, or
   `composition` change.
2. **Resolve presets for a target model via `POST /v1/presets/resolve`** (or
   `GET /v1/presets/{id_or_key}/resolve?model=<id>`): recursively expands any
   recipe `composition` and chains presets left-to-right (caller `params` win
   last, optional `system` enters first, optional `system_override` replaces
   final prompt text, `inline_media: false` keeps compact blob URL refs),
   translates `enable_thinking`, `thinking_budget_tokens` and `thinking_prefix`
   (`2.0.564+`) into Anthropic's `thinking` object (`type`, `budget_tokens`,
   `prefix`; preserving `budget_tokens: 0` as the explicit uncap sentinel; a
   prefix is dropped with `thinking is disabled` when the switch resolves off,
   and with a depth reason when an off depth — the preset's own, or the model's
   default since `2.0.565` — leaves thinking off),
   and statically filters unsupported capabilities (`thinking`,
   `thinking_budget`, `reasoning_effort` including `off_rejects_depth`,
   MLX-only `layer_contrast`, and non-vision `system_media`)
   **without loading an unloaded model**. Inspect `system_media_placement`
   (`2.0.438+`):
   - `"native"`: `system_media` is already placed in `messages_payload["system"]`.
   - `"first_user"`: the target model has `"vision"` without native
     `"system_media"` (e.g. Gemma 4 or GGUF VLMs); `messages_payload["system"]`
     stays plain text and callers prepend `resolved_system_media` to the first
     `user` message's content blocks (`client_recipes.md`).
   - `"dropped"`: target model lacks `"vision"`; `system_media` is recorded in
     `dropped` and `resolved_system_media` is `[]`.
   - `null`: the resolved stack carried no `system_media`.
   Merge your `messages` array into `response["messages_payload"]` and POST
   directly to `/v1/messages`, or bind `resolved_system_prompt`,
   `resolved_system_media`, and `resolved_params` (1:1 store `SamplerParams`)
   into `/v1/conversations`.

If you expand a preset manually (e.g. offline or against servers older than
`2.0.419`), follow the override-box rule, rename `enable_thinking` and
`thinking_budget_tokens` into `thinking`, and drop unoffered `reasoning_effort`
before posting (`client_recipes.md`, Expanding and resolving presets). A preset
stores only the fields it pins, so absent fields still fall to the server
cascade. `PUT /v1/presets/{id}` patches only the top-level fields you send
(omitting `system_media` preserves stored preset images; passing `[]` clears
them), while a sent `params` object **replaces** the stored `params` map
wholesale (it is not merged). Operators can also declaratively sync presets
(including `external_key`, `prompt_mode`, and `system_media`) from
`.toml`/`.json`/`.md`/`.zip` files (or restore bundled settings-only starter
presets via `--bundled`) with composable `--insert-md` blocks via `heylook
presets sync` (`2.0.343+`; `--bundled` in `2.0.357+`; `system_media` +
`--sync-params` vs `--reset-params` in `2.0.362+`; bundled creative presets pin
`top_k: 0` from `2.0.377+` and `top_p: 1.0` with graceful budgets from
`2.0.419+`).

## Model administration (admin)

| Route | Purpose |
|---|---|
| `GET/POST /v1/admin/models`, `GET/PATCH/DELETE /v1/admin/models/{id}` | Per-model config in the model's `model.heylook.toml` sidecar (or `heylook.toml` entry); PATCH reports `reload_required_fields` (`null` clears a field back to default) |
| `POST /v1/admin/models/validate` | Validate a config without saving |
| `GET /v1/admin/model-options` | Every settable field per provider, and when a change takes effect |
| `GET/PUT /v1/admin/models/scan-config` | The folders models are discovered from |
| `POST /v1/admin/models/{id}/fit` | Whether it fits memory, with optional candidate edits |
| `GET /v1/admin/models/{id}/status` | Loaded state, memory, context use, requests active and queued |
| `POST /v1/admin/models/{id}/prefix-snapshot` | Export the most recently cached prefix from a loaded MLX model to a `heylook_prefix_snapshot_v1` `.safetensors` file (409 if not loaded; loads fail closed with 409 on model/template/weight identity mismatch) |
| `POST /v1/admin/models/{id}/unload` | Unload (409 while it is generating) |
| `POST /v1/admin/models/{id}/reload[?warm=true]` | Unload then load (and optionally warm) as one operation; optional JSON body `{ctx_size, flash_attn}` |
| `GET/PUT/DELETE /v1/admin/models/{id}/chat-template` | Read, override (`chat_template.heylook.jinja`) or reset the chat template in force; gguf reads also report `engine_gaps` (static scan for Python methods `llama-server` lacks); reads also report `replay_stable` and `replay_note` (`2.0.573+`, round-trip thinking replay check for `preserve_thinking: true`) |
| `GET/PUT /v1/admin/config`, `DELETE /v1/admin/config/{key}` | Server operational settings, plus read-only `access: {enabled, source, source_detail, admin_token_enabled, error?}` (never includes the key) |
| `GET /v1/admin/config/logs?stream={events\|metrics}&limit=` | Recent observability JSONL records, newest first (`limit` 1-500) |
| `GET /v1/admin/storage`, `POST /v1/admin/storage/prune` (admin) | Inspect managed disk usage (DB/WAL, voices by `owner_app`, fresh/stale prefix snapshots, logs, research artifacts; zero absolute paths) and dry-run/prune stale snapshots & aged unreferenced voice files (`dry_run: true`, `orphan_min_age_seconds: 60` defaults; `2.0.429+` / `2.0.432+`) |
| `POST /v1/admin/reload` | Re-read config and clear loaded models without a restart |

Admin config writes answer **409** when the server runs with
`HEYLOOK_READONLY_MODEL_CONFIG`, and **422** if a POST/PATCH names a
`file_only` field (`server_binary`, `extra_args`, `chat_template_path`, `rpc`,
`host`, `port` — editable in `heylook.toml` only) or a
filesystem path in `MLXModelConfig.chat_template_source` (HTTP accepts only
the keywords `auto`, `jinja`, `tokenizer_config`, `chat_template_json`; TOML
paths remain valid). `MLXModelConfig` also accepts `image_max_tokens` (`2.0.552+`)
for per-image vision budget defaults and `kv_bits` (`4 | 8`, reload-required,
Qwen 4 `QSAQuantizedKVCache`, `2.0.589+`), and bundled creative chat-template variants
stand at `17` structural variants across 5 families (`2.0.548+`). Both MLX and
GGUF model configs accept per-model `thinking_budget_tokens` (`>= 1`) and
`repetition_context_size` (`>= 1`) defaults (per-request effect, no reload
required); `seed` and `system_prompt` are forbidden on model configs.

## Maintenance, auth, and observability

| Route | Purpose |
|---|---|
| `GET/HEAD /health` | Unauthenticated liveness check returning `200 {"status": "ok"}`, or HTTP `503 {"status": "stalled"}` (`2.0.422+`) if an active generation worker stalls past `HEYLOOK_WORKER_STALL_SECONDS` (`300s` default; idle never stalls; `<= 0` disables; exempt from the access gate with zero extra fields disclosed) |
| `GET/HEAD/POST /login`, `POST /logout` | Browser session sign-in (`heylook_session` cookie; separate per-peer `429` throttles on `POST /login` [`LOGIN_RATE_LIMIT_MAX_FAILURES`] and invalid `x-api-key` / `Authorization: Bearer` headers [`API_KEY_RATE_LIMIT_MAX_FAILURES`], trusting rightmost `X-Forwarded-For` from loopback or top-level `trusted_proxies` — setting it narrows all forwarded-header trust to loopback + listed CIDRs — + safe same-origin `?next=`) and server-side session revocation (`include_in_schema=False`; API clients send `x-api-key` or `Authorization: Bearer` directly instead) |
| `POST /v1/cache/clear` (admin) | Clear prompt and vision caches for one model or all; waits briefly (`CLEAR_CACHE_WAIT_S`) then answers `503` with `error.code: "model_overloaded"` + `Retry-After` while a model is generating or stays busy (`2.0.570+`, retry rather than treating as cleared) |
| `POST /v1/data/clear` (admin) | Delete every conversation and message (`{conversations_deleted}`). Presets survive |
| `GET /v1/system/metrics` | RAM, loaded models, per-model memory, and MLX `prefix_cache_mb`/`vision_cache_mb` occupancy (`2.0.510+`); unknown readings are null |
| `GET /v1/performance/profile/{1h\|6h\|24h\|7d}` | Aggregated timing by phase |
| `POST /v1/telemetry/events` | heylook's own frontend events; not for integrations |
| `GET /v1/ui/applets` | Discover validated frontend applet manifests under `/applets/` (`2.0.378+`); for the bundled web shell, not external integrations (`/loom` and `/loom.html` return `307` -> `/#/loom` from `2.0.380+`) |
| `GET/DELETE /api/applets/anatomy/runs[/{run_id}]`, `GET /api/applets/anatomy/runs/{run_id}/token/{prompt_id}/{idx}` | Steering Anatomy applet capture browser (`GET` `2.0.380+`, `DELETE` `2.0.384+`, `include_in_schema=False`, 0% GPU, gzip + `ETag`/`304`, behind `AccessGateMiddleware` + CSRF checks) |
| `GET /api/applets/anatomy/status`, `POST /api/applets/anatomy/capture` | Opt-in resident-model live `heylook_anatomy_v1` capture (`2.0.383+`, `include_in_schema=False`, behind `AccessGateMiddleware` + CSRF checks): `status` reports loaded generative MLX models (`qwen4_full` \| `mlx_generic`) and `gpu_busy` with 0% GPU; `capture` runs on an already-resident MLX model (`201`) and never cold-loads or preempts (`409` unloaded, `400` non-MLX or ambiguous multi-model without `model_id`, `503` GPU busy, `499` client disconnect) |
