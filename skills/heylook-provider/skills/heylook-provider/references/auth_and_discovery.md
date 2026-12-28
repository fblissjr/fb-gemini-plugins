# HTTP errors, Access, Request IDs & Discovery

Companion to `references/wire_reference.md` (`/v1/messages` request body, blocks, caching, streaming, telemetry).

## HTTP errors

| Code | Condition | Body |
|---|---|---|
| 400 | No `model`, or an unknown or disabled one | reason plus available ids in `detail` |
| 400 | The model refuses the input: generation sent to an embedding model, images to a text-only model, audio to any MLX model, an image on a non-user turn on MLX, an undecodable image, a local file path on MLX, a prompt over the context window, an unoffered `reasoning_effort`, `budget_tokens` on an MLX harmony model, a trailing assistant turn with media the template cannot continue (non-streaming; on a stream, see In-band errors) | message in `detail` |
| 401 | Server-wide access gate is enabled and `x-api-key` / `Authorization: Bearer` / `heylook_session` cookie is missing or wrong (`{"error":{"code":"auth_required"}}`, plus `WWW-Authenticate: Bearer`), or `X-Heylook-Admin-Token` is missing on an admin route | `detail` + `error.code = "auth_required"` (HTML login page when `Accept: text/html` on non-`/v1/` and non-`/api/` GET/HEAD) |
| 403 | Host check (`Host` header is not an IP, `localhost`, one of the machine's own names, or an `allowed_hosts` entry in `heylook.toml`), **or** state-changing `Origin` / `Sec-Fetch-Site` check (`POST`/`PUT`/`PATCH`/`DELETE` or WebSocket with `Sec-Fetch-Site` in `cross-site`/`same-site` or `Origin` not matching `Host` / recognized `X-Forwarded-Host`) | `detail` names `allowed_hosts` fix, or `{"error":{"code":"csrf_rejected"}}` |
| 409 | Conflict or unloaded model: a conversation-store write while that conversation is generating, a preset `name` or `external_key` collision on create/update/`POST /v1/presets/sync`, `/prompt` or `/snapshot` on an unloaded model, or `/image-plan` on an unloaded model lacking static patch geometry | `{"error":{"code":"generation_in_progress"}}` for conversation writes (restore the user's text and retry after the run ends), or `detail` naming the collision / unloaded model |
| 422 | Body failed validation: a refused/retired field (`logprobs`, `top_logprobs`, `preset`, `preset_id`, `sampler`, `vision_tokens`, `steering`, `response_format`, `loop_contrast`, `show_special_tokens: true`, misspellings), an out-of-range value (e.g. `seed` outside `0..4294967294`), a media block with no payload | FastAPI validation detail |
| 500 | Model exists but failed to load, or a gguf decode failed | message in `detail`; a gguf load failure quotes llama-server's own error after `llama-server said:`. Show it, never string-match it |
| 503 | Backpressure (`{"error":{"code":"model_overloaded"}}` with `Retry-After` and `X-RateLimit-*`; `error.message` names the blocking models — show it and retry with backoff), transient non-streaming Metal OOM (`{"detail": "..."}` with no `Retry-After` or `model_overloaded` wrapper, `2.0.590+`), active generation worker stall on `GET`/`HEAD /health` (`{"status": "stalled"}` past `HEYLOOK_WORKER_STALL_SECONDS`, default `300s`, `2.0.422+`), **or** misconfigured key file (`{"error":{"code":"auth_misconfigured"}}`, no `Retry-After` — key file has group/other permissions or is empty; fail fast, do not retry) | `error.code` / body (or `/health` `status: "stalled"`) distinguishes queue backpressure, transient OOM, worker stall, and key misconfiguration |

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
  `supported_soft_tokens`). On Gemma 4, `supported_soft_tokens` lists the 5
  official discrete tiers `[70, 140, 280, 560, 1120]` (`MLXModelConfig.image_max_tokens`
  sets the model's Auto default `max_soft_tokens`, `2.0.552+`, **not** a ceiling
  on per-image `max_tokens` — clients must read `supported_soft_tokens` so `1120`
  stays selectable above Auto `280` or `560`). Snap client-side crops/webcam frames to
  `patch_align_px` and `>= min_pixels` to hit MLX's zero-resample fast path
  (incl. Muse/Mistral zero-resample short-circuits from `2.0.552+`), and pad
  zero-MP4 video frame bursts to multiples of `temporal_patch_size`.
- `engine.settings.metal_keep_alive`: bounded post-activity Metal residency
  keep-alive seconds on both MLX (`HEYLOOK_MLX_METAL_KEEP_ALIVE_S`, default
  `120`) and gguf.
- `engine.settings.kv_bits` (`2.0.589`–`2.0.590`): optional affine KV-cache
  quantization (`4 | 8`, `QSAQuantizedKVCache` on native Qwen 4). When configured
  on an unsupported model family, it truthfully reports `value: null`,
  `provenance: "observed"`, and the skip reason in `source`/`reason`.
- `engine.decoding`: `mode.value` (`"autoregressive"`; text diffusion retired in
  `2.0.527`), `request_fields.value` (the request fields this engine path reads;
  null means every sampler field — hide a control whose field is not listed),
  `continue_final_message`, `min_branch_batch_size` (`2` on
  `"shared_prefix_batch"` MLX models from `2.0.556+`; `not_applicable` on GGUF),
  and on MLX `runner.value` (`"b1_runner"`), `model_backend`, `mlx_build`,
  `sdpa_window_size`, `sdpa_d512`, `kernels` (`2.0.510+`), plus optional
  `prefix_snapshot`.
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
- `engine.health_warnings` (`2.0.502`/`2.0.510+`): lightweight checkpoint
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
vision token budget, and optional `budgets` (`2.0.586+`, one per size or null): the
`max_tokens` each `image` block will carry, so `tokens` and `target` are the cost with
it (MLX only). Returns `{model_id, engine, images: [{size, tokens,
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
