# Client recipes

Working code for the parts that are heylook-specific: SSE framing with no
`[DONE]`, block-typed output, and the client-side resize the Messages wire
requires. Adapt rather than copy wholesale — the parts worth keeping are the
event handling and the block separation.

Every pure-Python transformation recipe in this file has an automated harness
that extracts the code block directly from this markdown file rather than
copying it (`uv run pytest skills/heylook-provider/tests/`):
`test_image_recipe.py` runs `prepare_image` on Pillow across PNG/JPEG sizes
and EXIF orientation, and `test_recipes.py` runs `build_preset_sync_body`,
`build_preset_resolve_body`, `apply_preset_to_request`,
`thinking_options`, `image_detail_options`, `plan_embedding_batches`, `pick_ane_embedding_model`,
`pick_stt_model`, `pick_tts_model`, `build_tts_speech_body`, `warm_cache`,
`build_branches_body`, `stream_branches`, and URL-encoding assertions.
The live-HTTP Python blocks and the TypeScript streaming client match the wire
contract at the version in SKILL.md's frontmatter (schema-checked against
`2.0.557`). The `sharp` recipe was not executed; its settings are
transcribed from heylook's own frontend.

That test extraction split is not bookkeeping. The Pillow recipe once shipped
with a bug: `keep_png` read `.format` after `exif_transpose`, which returns a
new image whose `.format` is `None`, so every PNG was re-encoded to JPEG and
the PNG branch had never run.

## Python: streaming client

```python
import json
import os
import uuid
from dataclasses import dataclass, field

import httpx


def _auth_headers(api_key: str | None = None) -> dict[str, str]:
    key = (api_key or os.environ.get("HEYLOOK_API_KEY") or "").strip()
    return {"x-api-key": key} if key else {}


@dataclass
class Result:
    text: str = ""
    thinking: str = ""
    stop_reason: str | None = None
    stop_sequence: str | None = None
    usage: dict = field(default_factory=dict)
    performance: dict = field(default_factory=dict)


def stream_message(
    base: str,
    model: str,
    messages: list[dict],
    *,
    system: str | list[dict] | None = None,
    api_key: str | None = None,
    on_text=None,
    **sampling,
) -> Result:
    """Stream POST /v1/messages. Omitted sampling keys fall through to the
    server's own cascade, which is the intended way to call it."""
    body = {"model": model, "messages": messages, "stream": True}
    if system:
        body["system"] = system
    body.update({k: v for k, v in sampling.items() if v is not None})

    headers = {
        "Content-Type": "application/json",
        **_auth_headers(api_key),
        # Correlates the server's logs and is the handle
        # DELETE /v1/requests/{id} cancels by. Fresh per request, not per
        # session: cancelling an id cancels every in-flight request sharing
        # it. A UUID satisfies [A-Za-z0-9._:-]{1,128}; an id the server
        # rejects is replaced with a generated one, and the response header
        # X-Request-ID carries whichever was actually tracked -- read it off
        # `r.headers` if a later cancel 404s unexpectedly.
        "X-Request-ID": str(uuid.uuid4()),
    }
    out = Result()
    finished = False
    with httpx.Client(timeout=httpx.Timeout(None, connect=10.0)) as client:
        with client.stream("POST", f"{base}/v1/messages", json=body, headers=headers) as r:
            if r.status_code >= 400:
                r.read()
                raise _http_error(r)

            for event, data in _sse(r.iter_lines()):
                if event == "content_block_delta":
                    # Key on delta.type, not on the block index: index is a
                    # running counter across the message, not a stable slot.
                    # And key on the types you HANDLE -- an else branch that
                    # assumes text_delta breaks on Anthropic's signature_delta
                    # (KeyError here, the literal "undefined" appended in JS).
                    delta = data["delta"]
                    if delta["type"] == "thinking_delta":
                        # `thinking` is Anthropic's field; heylook also sends
                        # `text`. `or`, not .get(key, default): an explicit
                        # JSON null is present-but-None, so a default-on-
                        # absence lookup would return None and blow up on +=.
                        out.thinking += delta.get("thinking") or delta.get("text") or ""
                    elif delta["type"] == "text_delta":
                        chunk = delta.get("text") or ""
                        out.text += chunk
                        if on_text and chunk:
                            on_text(chunk)

                elif event == "message_delta":
                    out.stop_reason = data["delta"].get("stop_reason")
                    out.stop_sequence = data["delta"].get("stop_sequence")
                    out.usage = data.get("usage", {})

                elif event == "message_stop":
                    # Terminates the stream. There is no [DONE] sentinel.
                    out.performance = data.get("performance", {})
                    finished = True
                    break

                elif event == "error":
                    err = data["error"]
                    err_type = err.get("type")
                    err_msg = err.get("message")
                    if err_type == "overloaded_error":
                        raise Overloaded(message=err_msg or "overloaded_error")
                    raise RuntimeError(f"{err_type}: {err_msg}")

                # Anything else -- `ping` every 5s of silence, `heylook_progress`
                # during prefill, an event type added later -- falls through.

    if not finished:
        # The connection closed before message_stop: `out.text` is a
        # fragment, not an answer.
        raise RuntimeError("stream ended without message_stop")
    return out


def _sse(lines):
    """Yield (event, parsed_data) pairs from an SSE line iterator."""
    event = None
    for line in lines:
        if not line:
            event = None
            continue
        if line.startswith("event: "):
            event = line[7:]
        elif line.startswith("data: ") and event:
            yield event, json.loads(line[6:])


class Overloaded(RuntimeError):
    """503 or SSE overloaded_error (queue backpressure or transient Metal OOM)."""

    def __init__(self, retry_after: float | None = None, message: str = "model_overloaded"):
        super().__init__(message)
        self.retry_after = retry_after


def _http_error(r: httpx.Response) -> Exception:
    try:
        payload = r.json()
    except Exception:
        payload = None
    if r.status_code == 503:
        err_obj = (payload.get("error") if isinstance(payload, dict) and isinstance(payload.get("error"), dict) else {})
        err_code = err_obj.get("code")
        if err_code != "auth_misconfigured":
            try:
                retry = float(r.headers.get("Retry-After", ""))
            except ValueError:
                retry = None
            msg = err_obj.get("message") or (payload.get("detail") if isinstance(payload, dict) else None) or "model_overloaded"
            return Overloaded(retry, message=str(msg))
    if not isinstance(payload, dict):
        return RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
    detail = payload.get("detail") or (payload.get("error") or {}).get("message")
    return RuntimeError(f"HTTP {r.status_code}: {detail}")
```

Retry on 503 rather than failing — the server serialises generation for one
user, so a queued request is expected traffic:

```python
import time

def with_backoff(fn, attempts=5):
    for i in range(attempts):
        try:
            return fn()
        except Overloaded as e:
            if i == attempts - 1:
                raise
            # The server sends Retry-After because it knows its own queue
            # depth. Exponential growth is the fallback for when it does not.
            # Floor at 1s: `Retry-After: 0` is legal and would otherwise
            # sleep zero, turning backoff into a hot loop against a server
            # that has just said it is saturated.
            time.sleep(min(max(e.retry_after or 2 ** i, 1), 30))
```

## Python: discovery and capability gating

```python
import os
import httpx

def pick_model(
    base: str,
    *,
    need: set[str] = frozenset({"chat"}),
    api_key: str | None = None,
) -> str:
    """Resolve a model id at runtime. Ids are install-local -- a literal id
    in source is a 400 on someone else's machine."""
    key = (api_key or os.environ.get("HEYLOOK_API_KEY") or "").strip()
    hdrs = {"x-api-key": key} if key else {}
    rows = httpx.get(f"{base}/v1/models", headers=hdrs, timeout=10).json()["data"]
    # `capabilities` is what the server will serve; `modalities` is what the
    # checkpoint declared. They diverge (MLX strips audio towers).
    fit = [r["id"] for r in rows if need <= set(r.get("capabilities") or [])]
    if not fit:
        raise LookupError(f"no served model has {sorted(need)}; have: "
                          f"{[(r['id'], r.get('capabilities')) for r in rows]}")
    # Roster order says nothing about suitability: several rows can qualify.
    # Prefer one that is already resident (no load to pay); otherwise let the
    # user choose.
    resident = httpx.get(f"{base}/v1/system/metrics", headers=hdrs, timeout=10).json().get("models") or {}
    return next((i for i in fit if i in resident), fit[0])

vision_model = pick_model(base, need={"chat", "vision"})
```

## Python: a non-streaming call you can cancel

Continues the streaming client module above (`_http_error`, `Overloaded`).
Hanging up does not stop a non-streaming run, because the server does not poll
for disconnects, so this holds its own request id and DELETEs it.

```python
import threading


class CancellableCall:
    """One non-streaming POST /v1/messages that another thread can stop."""

    def __init__(self, base: str, body: dict, *, api_key: str | None = None):
        self.base = base
        self.body = {**body, "stream": False}
        self.headers = {**_auth_headers(api_key), "X-Request-ID": str(uuid.uuid4())}
        self.request_id = self.headers["X-Request-ID"]  # fresh per request, never reused
        self.cancelled = False                          # the response cannot tell you
        self.result: dict | None = None

    def run(self) -> dict:
        r = httpx.post(f"{self.base}/v1/messages", json=self.body,
                       headers=self.headers,
                       timeout=httpx.Timeout(None, connect=10.0))
        if r.status_code >= 400:
            raise _http_error(r)
        self.result = r.json()
        return self.result

    def cancel(self) -> bool:
        """True when a running generation was signalled. 404 means it had
        already finished: too late, not an error."""
        r = httpx.delete(
            f"{self.base}/v1/requests/{self.request_id}",
            headers=_auth_headers(self.headers.get("x-api-key")),
            timeout=10,
        )
        if r.status_code == 404:
            return False
        r.raise_for_status()  # 422: malformed id, a bug in this class
        self.cancelled = r.json().get("cancelled", 0) > 0
        return self.cancelled
```

```python
call = CancellableCall(base, {"model": model_id, "messages": messages})
worker = threading.Thread(target=call.run)
worker.start()
# ... the user presses Stop:
call.cancel()
worker.join()
# call.result carries what was generated, with stop_reason "max_tokens"
# whether it was cancelled or ran out of budget; call.cancelled tells them apart.
```

## Python: conversation store

Continues the same module (`_sse`, `_http_error`). The server keeps the
history and builds each request from it; see `routes.md` for the routes and how
they differ from `/v1/messages`.

```python
def create_conversation(base: str, model_id: str, **fields) -> dict:
    """fields: title, system_prompt, system_media, params (store key names), applied_preset_id, applied_preset_ids."""
    body = {"title": fields.pop("title", "untitled"), "model_id": model_id, **fields}
    r = httpx.post(f"{base}/v1/conversations", json=body, timeout=10)
    r.raise_for_status()
    return r.json()


def generate(base: str, conv_id: str, user_content, *, on_text=None,
             **overrides) -> tuple[str, dict | None, list[dict]]:
    """Append a user turn and generate the reply. Returns (answer text, the
    heylook_saved payload, in-band errors).

    `overrides` use the STORE's key names: enable_thinking and
    thinking_budget_tokens, not thinking. Any other key is dropped silently."""
    body = {"mode": "append", "user_content": user_content, "overrides": overrides}
    text, saved, errors = "", None, []
    with httpx.Client(timeout=httpx.Timeout(None, connect=10.0)) as client:
        with client.stream("POST", f"{base}/v1/conversations/{conv_id}/generate",
                           json=body, headers={"X-Request-ID": str(uuid.uuid4())}) as r:
            if r.status_code >= 400:
                r.read()
                # 409 generation_in_progress: one run per conversation.
                raise _http_error(r)
            for event, data in _sse(r.iter_lines()):
                if event == "content_block_delta" and data["delta"]["type"] == "text_delta":
                    chunk = data["delta"].get("text") or ""
                    text += chunk
                    if on_text and chunk:
                        on_text(chunk)
                elif event == "error":
                    # NOT terminal here, unlike /v1/messages: heylook_saved
                    # still follows, and a partial reply is persisted.
                    errors.append(data["error"])
                elif event == "heylook_saved":
                    saved = data  # always the last event
                    break
    return text, saved, errors


def stop(base: str, conv_id: str) -> bool:
    """Stop the running generation; the partial persists. False when none runs.
    This is the only handle: DELETE /v1/requests/{id} does not reach a
    conversation generate."""
    r = httpx.delete(f"{base}/v1/conversations/{conv_id}/generate", timeout=10)
    return r.status_code == 200
```

```python
conv = create_conversation(base, model_id, title="notes", system_prompt="Be brief.")
text, saved, errors = generate(base, conv["id"], "Hello", max_tokens=200,
                               enable_thinking=False)
rows = saved["messages"]      # the rows THIS run wrote (the new user turn and
                              # the reply), not the whole thread; merge them into
                              # client state by id, never by counting positions
saved["end_reason"]           # "complete", "aborted" or "error"
httpx.delete(f"{base}/v1/conversations/{conv['id']}", timeout=10)
```

## Python: syncing and resolving presets

`/v1/messages` stays strictly stateless (`preset`, `preset_id`, and `sampler`
all return `422`). On `2.0.419+`, use `POST /v1/presets/sync` for rename-safe
3-way preset syncing (`external_key` + `seeded_sha256 == prompt_sha256` via
`auto_update: true`) and `POST /v1/presets/resolve` (or
`GET /v1/presets/{id_or_key}/resolve?model=<id>`) to chain one or more presets
left-to-right against a target model without loading an unloaded model. The
resolver composes `system_prompt` by `prompt_mode` (`replace` / `prepend` /
`append`), inlines blob-backed `system_media` as base64 when supported,
translates `enable_thinking` and `thinking_budget_tokens` into Anthropic's
`thinking` object (preserving `budget_tokens: 0` as the explicit uncap
sentinel), and statically drops incompatible keys into `dropped`.

```python
import os
from urllib.parse import quote
import httpx


def build_preset_sync_body(
    presets: list[dict],
    *,
    mode: str = "dry_run",
    overwrite: bool = False,
    auto_update: bool = True,
    sync_params: bool = False,
    reset_params: bool = False,
) -> dict:
    """Build a POST /v1/presets/sync request body.

    With auto_update=True, changed existing presets update ONLY when
    remote.seeded_sha256 is set and equals remote.prompt_sha256; user-edited
    or unseeded presets are preserved as skip_existing with remote_system_prompt.
    """
    return {
        "presets": list(presets),
        "mode": mode,
        "overwrite": bool(overwrite),
        "auto_update": bool(auto_update),
        "sync_params": bool(sync_params),
        "reset_params": bool(reset_params),
    }


def build_preset_resolve_body(
    presets: list[str],
    model: str | None = None,
    *,
    system: str | None = None,
    system_override: str | None = None,
    params: dict | None = None,
    inline_media: bool | None = None,
) -> dict:
    """Build a POST /v1/presets/resolve request body.

    `presets` accepts ids, external_keys, or exact names chained left-to-right
    (including recursive recipe `composition` stacks on 2.0.433+).
    `model` is optional on 2.0.448+ (omitting it returns unfitted composition
    and trace fields `system_segments`, `param_sources`, `shadowed`, `resolved_tags`).
    `params` uses store spellings (e.g. thinking_budget_tokens: 0 to uncap)
    and wins last over all chained presets. Set `inline_media=False` to keep
    compact blob URL refs instead of base64 in `resolved_system_media`.
    """
    body: dict = {"presets": list(presets)}
    if model is not None:
        body["model"] = model
    if system is not None:
        body["system"] = system
    if system_override is not None:
        body["system_override"] = system_override
    if params:
        body["params"] = {k: v for k, v in params.items() if v is not None}
    if inline_media is not None:
        body["inline_media"] = bool(inline_media)
    return body


def hoist_system_media_to_first_user(
    messages: list[dict], system_media: list[dict]
) -> list[dict]:
    """Return a shallow-copied messages list with `system_media` prepended to
    the first user turn (for vision models returning system_media_placement='first_user')."""
    if not system_media:
        return [dict(m) for m in messages]
    out = [dict(m) for m in messages]
    for idx, msg in enumerate(out):
        if msg.get("role") != "user":
            continue
        content = msg.get("content")
        if isinstance(content, list):
            new_content = [*system_media, *content]
        elif isinstance(content, str) and content:
            new_content = [*system_media, {"type": "text", "text": content}]
        else:
            new_content = list(system_media)
        out[idx] = {**msg, "content": new_content}
        break
    return out


def sync_presets(
    base: str,
    presets: list[dict],
    *,
    mode: str = "dry_run",
    overwrite: bool = False,
    auto_update: bool = True,
    sync_params: bool = False,
    reset_params: bool = False,
    api_key: str | None = None,
) -> dict:
    """Plan (dry_run) or apply a batch preset sync via POST /v1/presets/sync."""
    key = (api_key or os.environ.get("HEYLOOK_API_KEY") or "").strip()
    hdrs = {"x-api-key": key} if key else {}
    body = build_preset_sync_body(
        presets,
        mode=mode,
        overwrite=overwrite,
        auto_update=auto_update,
        sync_params=sync_params,
        reset_params=reset_params,
    )
    r = httpx.post(f"{base}/v1/presets/sync", json=body, headers=hdrs, timeout=30)
    r.raise_for_status()
    return r.json()


def resolve_presets_to_messages(
    base: str,
    presets: list[str],
    model: str,
    messages: list[dict],
    *,
    system: str | None = None,
    system_override: str | None = None,
    params: dict | None = None,
    api_key: str | None = None,
) -> tuple[dict, list[dict]]:
    """Resolve presets server-side (never loads an unloaded model) and return
    (messages_body, dropped) ready to POST directly to /v1/messages."""
    key = (api_key or os.environ.get("HEYLOOK_API_KEY") or "").strip()
    hdrs = {"x-api-key": key} if key else {}
    body = build_preset_resolve_body(
        presets,
        model,
        system=system,
        system_override=system_override,
        params=params,
    )
    r = httpx.post(f"{base}/v1/presets/resolve", json=body, headers=hdrs, timeout=15)
    r.raise_for_status()
    data = r.json()
    final_messages = messages
    if data.get("system_media_placement") == "first_user" and data.get("resolved_system_media"):
        final_messages = hoist_system_media_to_first_user(messages, data["resolved_system_media"])
    return {**data["messages_payload"], "messages": final_messages}, data.get("dropped") or []


def get_preset(base: str, id_or_key: str, *, api_key: str | None = None) -> dict:
    """Fetch a single preset by internal id or external_key (supports slash keys)."""
    key = (api_key or os.environ.get("HEYLOOK_API_KEY") or "").strip()
    hdrs = {"x-api-key": key} if key else {}
    r = httpx.get(
        f"{base}/v1/presets/{quote(id_or_key, safe='/')}",
        headers=hdrs,
        timeout=10,
    )
    r.raise_for_status()
    return r.json()
```

### Offline / legacy client-side preset expansion

When expanding a preset locally (offline or against servers older than
`2.0.419`), follow heylook's **override-box rule**: a preset with a `null` or
empty (`""`) `system_prompt` makes no claim on the prompt — applying it leaves
any existing `system` prompt untouched rather than blanking it. `model_row` is
the model's row from `/v1/models`.

```python
from urllib.parse import quote


def apply_preset_to_request(preset: dict, model_row: dict, request: dict) -> dict:
    """Build a /v1/messages body: the preset as base, caller fields on top."""
    params = dict(preset.get("params") or {})
    body = {}
    if preset.get("system_prompt"):
        body["system"] = preset["system_prompt"]

    # The two store names that differ from the wire. Both become `thinking`,
    # so they merge into one object when a preset carries both. Like the
    # store and /v1/presets/resolve, drop keys the model lacks (and drop a
    # budget when thinking is explicitly disabled; preserve 0 as uncap sentinel).
    caps = set(model_row.get("capabilities") or [])
    switch = params.pop("enable_thinking", None)
    budget = params.pop("thinking_budget_tokens", None)
    effective_budget = (
        budget
        if budget is not None and "thinking_budget" in caps and switch is not False
        else None
    )
    if effective_budget is not None:
        body["thinking"] = {"budget_tokens": effective_budget}
        if switch is not None and "thinking" in caps:
            body["thinking"]["type"] = "enabled" if switch else "disabled"
    elif switch is not None and "thinking" in caps:
        body["thinking"] = switch

    # The store silently drops a depth the model does not offer;
    # /v1/messages answers 400, so filter it here.
    effort = params.pop("reasoning_effort", None)
    depth = ((model_row.get("engine") or {}).get("thinking") or {}).get("depth") or {}
    if effort is not None and (depth.get("unknown") == "verbatim"
                               or effort in (depth.get("values") or [])
                               or effort in (depth.get("aliases") or {})):
        body["reasoning_effort"] = effort

    # MLX-only thinking loop guard: drop on GGUF / non-capable models or when thinking is off.
    loop_guard = params.pop("thinking_loop_guard", None)
    if loop_guard is not None and "thinking_loop_guard" in caps and switch is not False:
        body["thinking_loop_guard"] = loop_guard

    body.update(params)          # every other key carries over unchanged
    return {**body, **request}   # the caller's own fields win


def expand_preset(base: str, id_or_key: str, model_row: dict, request: dict) -> dict:
    """Fetch a preset by id or external_key and expand it locally onto a /v1/messages body."""
    preset = httpx.get(f"{base}/v1/presets/{quote(id_or_key, safe='/')}", timeout=10).json()
    return apply_preset_to_request(preset, model_row, request)
```

## Python: multi-turn history with preserved thinking blocks

To keep prompt-cache prefixes warm across turns on models whose templates keep
prior reasoning (e.g. Qwen3.8 on MLX and gguf), append the assistant's
`thinking` block ahead of its `text` block instead of stripping reasoning:

```python
assistant_blocks = []
if res.thinking:
    assistant_blocks.append({"type": "thinking", "thinking": res.thinking})
assistant_blocks.append({"type": "text", "text": res.text})

messages.append({"role": "assistant", "content": assistant_blocks})
messages.append({"role": "user", "content": next_user_prompt})
```

heylook adapts or drops historical `thinking` blocks per template cleanly, so
templates that do not keep reasoning never receive stray `<think>` tags.

## Python: Anthropic SDK vs. raw HTTP

Use raw `httpx`/`fetch` when you want heylook's cascade `max_tokens`,
`heylook_progress`, and `message_stop.performance`. If you share an Anthropic
SDK client across providers, point `base_url` at the origin (no `/v1`), pass
extensions in `extra_body`, and send a fresh `X-Request-ID` per call via
`extra_headers` (never `default_headers`, which would reuse one cancel id):

```python
import os
import uuid
from anthropic import Anthropic

client = Anthropic(
    base_url="http://localhost:8000",
    # Sends x-api-key: <key> when the server's access gate is enabled; ignored when off.
    api_key=os.environ.get("HEYLOOK_API_KEY") or "not-needed",
)
req_id = str(uuid.uuid4())
resp = client.messages.create(
    model=model_id,
    max_tokens=1024,  # SDK requires this, so it overrides the server cascade
    system="You are concise.",
    messages=[{"role": "user", "content": "Summarize this."}],
    extra_headers={"X-Request-ID": req_id},
    # Use a word from engine.thinking.depth.values (e.g. "low" on Qwen4; omit on boolean-only models like Gemma 4)
    extra_body={"min_p": 0.05, "top_k": 0, "reasoning_effort": "low"},
)
```

## TypeScript: streaming client

```ts
type Block = { type: "text" | "thinking" };

export interface StreamResult {
  text: string;
  thinking: string;
  stopReason?: string;
  usage?: Record<string, number>;
  performance?: Record<string, number>;
}

export async function streamMessage(
  base: string,
  body: Record<string, unknown>,
  onText?: (chunk: string) => void,
  apiKey?: string,
): Promise<StreamResult> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    // Correlates the server's logs and is the handle
    // DELETE /v1/requests/{id} cancels by. Fresh per request, not per
    // session: cancelling an id cancels every request sharing it.
    // randomUUID() satisfies [A-Za-z0-9._:-]{1,128}; the response's
    // X-Request-ID header carries whichever id was actually tracked.
    "X-Request-ID": crypto.randomUUID(),
  };
  if (apiKey) headers["x-api-key"] = apiKey;

  const res = await fetch(`${base}/v1/messages`, {
    method: "POST",
    headers,
    body: JSON.stringify({ ...body, stream: true }),
  });

  if (!res.ok) {
    const payload = await res.json().catch(() => ({}));
    if (res.status === 503 && payload?.error?.code !== "auth_misconfigured") {
      throw Object.assign(new Error("model_overloaded"), {
        retryAfter: Number(res.headers.get("Retry-After")) || 1,
      });
    }
    throw new Error(`HTTP ${res.status}: ${payload.detail ?? res.statusText}`);
  }

  const out: StreamResult = { text: "", thinking: "" };
  const reader = res.body!.getReader();
  const decoder = new TextDecoder();
  let buf = "";

  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });

      // SSE frames are separated by a blank line.
      const frames = buf.split("\n\n");
      buf = frames.pop() ?? "";

      for (const frame of frames) {
        let event = "";
        let data = "";
        for (const line of frame.split("\n")) {
          if (line.startsWith("event: ")) event = line.slice(7);
          else if (line.startsWith("data: ")) data = line.slice(6);
        }
        if (!event || !data) continue;
        const payload = JSON.parse(data);

        if (event === "content_block_delta") {
          // Key on the delta types you handle. An else branch that assumes
          // text_delta appends the literal "undefined" when Anthropic sends
          // signature_delta on a thinking block.
          const d = payload.delta;
          if (d.type === "thinking_delta") {
            out.thinking += d.thinking ?? d.text ?? "";
          } else if (d.type === "text_delta") {
            const chunk = d.text ?? "";
            out.text += chunk;
            if (chunk) onText?.(chunk);
          }
        } else if (event === "message_delta") {
          out.stopReason = payload.delta?.stop_reason;
          out.usage = payload.usage;
        } else if (event === "message_stop") {
          // Terminal. No [DONE] sentinel follows.
          out.performance = payload.performance;
          return out;
        } else if (event === "error") {
          throw new Error(`${payload.error.type}: ${payload.error.message}`);
        }
        // ping, heylook_progress and unknown event types are ignored.
      }
    }
  } finally {
    // Releases the HTTP connection when the caller aborts mid-stream.
    reader.cancel().catch(() => {});
  }

  // Reached only when the connection closed before message_stop.
  throw new Error("stream ended without message_stop");
}
```

## Building a multimodal request

```ts
const body = {
  model: visionModelId,                 // from /v1/models, never a literal
  system: "You write prompts for a video model.",
  messages: [{
    role: "user",
    content: [
      { type: "text", text: instruction },
      {
        type: "image",
        source: {                       // Anthropic's nested source
          type: "base64",
          media_type: "image/jpeg",
          data: base64,                 // raw, no "data:" prefix
        },
        // This picture's vision tokens (2.0.586+). Leave out for the model's default.
        ...(detailTokens ? { max_tokens: detailTokens } : {}),
      },
    ],
  }],
  // No max_tokens: absent lets the model's own configured floor decide.
};
```

## Image resize — Node, sharp

`/v1/messages` has no server-side resize, so this runs before the request is
built. The numbers match what heylook's own frontend uses.

```ts
import sharp from "sharp";

const MAX_EDGE = 2048;   // above what a fixed-input tower consumes
const QUALITY = 85;      // no visible loss at normal viewing

export async function prepareImage(input: Buffer | string) {
  const img = sharp(input, { failOn: "none" }).rotate(); // rotate() applies EXIF
  const meta = await img.metadata();

  // PNG in, PNG out: a re-encoded screenshot shows JPEG ringing, and flat UI
  // colours are what PNG compresses well. Everything else becomes JPEG.
  const keepPng = meta.format === "png";

  const resized = img.resize({
    width: MAX_EDGE,
    height: MAX_EDGE,
    fit: "inside",
    withoutEnlargement: true,
  });

  const buf = keepPng
    ? await resized.png({ compressionLevel: 9 }).toBuffer()
    : await resized.jpeg({ quality: QUALITY }).toBuffer();

  return {
    data: buf.toString("base64"),                     // raw base64, no prefix
    media_type: keepPng ? "image/png" : "image/jpeg",
  };
}
```

`.rotate()` with no argument applies the EXIF orientation tag and is
load-bearing, not a nicety: phone cameras routinely store a landscape sensor
read plus a rotation flag, and a decode that ignores it hands the model a
sideways image.

## Image resize — Python, Pillow

```python
import base64, io
from PIL import Image, ImageOps

MAX_EDGE = 2048
QUALITY = 85


def prepare_image(path_or_bytes) -> tuple[str, str]:
    """Return (base64 data, media_type). Raw base64, no data: prefix."""
    src = io.BytesIO(path_or_bytes) if isinstance(path_or_bytes, bytes) else path_or_bytes
    img = Image.open(src)

    # Read .format BEFORE transforming. exif_transpose returns a NEW image
    # whose .format is None, so the same check after it is always False and
    # every screenshot silently becomes JPEG.
    keep_png = (img.format or "").upper() == "PNG"

    img = ImageOps.exif_transpose(img)      # apply EXIF orientation
    img.thumbnail((MAX_EDGE, MAX_EDGE), Image.LANCZOS)  # never enlarges
    buf = io.BytesIO()
    if keep_png:
        img.save(buf, format="PNG", optimize=True)
        media_type = "image/png"
    else:
        img.convert("RGB").save(buf, format="JPEG", quality=QUALITY)
        media_type = "image/jpeg"

    return base64.b64encode(buf.getvalue()).decode(), media_type
```

`thumbnail` resizes in place and never enlarges, so a small image passes
through untouched.

The Python standard library cannot decode or resize images, so a Python client
needs Pillow. The server applies no EXIF orientation of its own: a client that
cannot decode an image must send it already upright and within the cap.

`.format` is set by `Image.open` and by nothing else. Every operation that
returns a new image drops it, and `exif_transpose` returns a new image even
when there is no orientation tag to apply, so the read has to happen first.
`sharp` has no equivalent trap: its `metadata()` describes the input.

**How much resolution to send is a model question, not a transport one.**
Dynamic-resolution towers consume whatever they are given and charge for it
in prompt tokens and prefill; fixed-input towers discard the surplus. 2048px
is a default that keeps screenshot text legible while taking a phone photo
down by roughly an order of magnitude. To see what a size actually costs the
model, ask the engine (next section) rather than guessing.

Hold the image **bytes** and base64-encode only when building the request.
heylook's frontend measured three simultaneous base64 copies of every image
when it encoded early.

## Image cost: `/v1/models/{id}/image-plan`

The server does not resize, but it will tell you what an image costs a model
and what size the engine will resize it to (exact from the processor/llama-server
when resident, or static checkpoint geometry estimates with `estimated: true` when
unloaded on `2.0.528+`, never loading weights). heylook's own frontend uses
it this way:

1. Apply the client-side cap above.
2. Ask once for **both** sizes, the staged one and the original, in one call.
3. Show the cost as disclosure next to the image, never as a gate on sending.
4. Offer "fit to model": resize the **original** to the returned `target`, so
   the image is resampled once rather than twice.
5. Drop a result that arrives after the image or the model changed.

```python
from urllib.parse import quote


def image_plan(
    base: str,
    model: str,
    sizes: list[tuple[int, int]],
    *,
    max_tokens: int | None = None,
    budgets: list[int | None] | None = None,
    api_key: str | None = None,
) -> list[dict] | None:
    """Rows of {size, tokens, target, recommended?, recommended_tokens?};
    None when the model is unloaded and lacks static patch geometry (409:
    planning never loads a model) -- treat that as "cost unknown". Unloaded
    models with static geometry return 200 with `estimated: true` (2.0.528+);
    text-only models return 400."""
    body: dict = {"sizes": [list(s) for s in sizes]}
    if max_tokens is not None:
        body["max_tokens"] = max_tokens
    if budgets is not None:             # each image block's own max_tokens (2.0.586+)
        body["budgets"] = budgets
    key = (api_key or os.environ.get("HEYLOOK_API_KEY") or "").strip()
    hdrs = {"x-api-key": key} if key else {}
    r = httpx.post(f"{base}/v1/models/{quote(model, safe='')}/image-plan",
                   json=body, headers=hdrs, timeout=30)
    if r.status_code == 409:
        return None
    r.raise_for_status()
    return r.json()["images"]    # target is null on gguf
```

### Image detail options from `engine.vision`

Derive per-image detail options from `engine.vision.supported_soft_tokens` and
`engine.vision.max_soft_tokens` rather than hardcoding tiers or clamping to
`max_soft_tokens` (which is only the Auto default — on Gemma 4, `1120` stays
selectable even when Auto is `280` or `560`):

```python
def image_detail_options(
    row: dict,
    *,
    pixel_budgets: tuple[int, ...] = (256, 512, 1024),
    min_step: int = 100,
) -> tuple[int | None, list[int]]:
    """Return (auto_tokens, explicit_budgets) for one /v1/models row.

    - Stepped models (Gemma 4): every tier in `supported_soft_tokens` >= min_step
      excluding the model's Auto default (`max_soft_tokens`), so 1120 stays
      offered even when Auto is 280 or 560.
    - Pixel-scaled MLX models: `pixel_budgets` strictly below `max_soft_tokens`
      (if set).
    - GGUF / non-vision models: (None, []) because gguf ignores per-image max_tokens.
    """
    caps = set(row.get("capabilities") or [])
    engine = row.get("engine") or {}
    runtime = (engine.get("runtime") or {}).get("value")
    vision = engine.get("vision")
    if "vision" not in caps or runtime != "mlx" or not isinstance(vision, dict):
        return None, []
    auto = vision.get("max_soft_tokens")
    auto_int = auto if isinstance(auto, int) and not isinstance(auto, bool) and auto > 0 else None
    steps = vision.get("supported_soft_tokens")
    if isinstance(steps, list) and steps:
        norm = sorted({int(t) for t in steps if isinstance(t, int) and not isinstance(t, bool) and t >= min_step})
        return auto_int, [t for t in norm if t != auto_int]
    return auto_int, [b for b in pixel_budgets if auto_int is None or b < auto_int]
```

## Prefix cache warm (`POST /v1/cache/warm`)

Pre-warm a `[system + system_media]` prefix on session connect (`messages=[]`),
or overlap visual prefill on Metal with concurrent ANE STT by sending a
trailing user media turn with `open_final_user_turn=True` (checkpoints
DeltaNet/recurrent state right after `<|vision_end|>` before `<|im_end|>`):

```python
import os
import uuid
import httpx


def warm_cache(
    base: str,
    model: str,
    *,
    system: str | list[dict] | None = None,
    messages: list[dict] | None = None,
    open_final_user_turn: bool = False,
    thinking: bool | dict | None = None,
    reasoning_effort: str | None = None,
    preserve_thinking: bool | None = None,
    background: bool = False,
    request_id: str | None = None,
    api_key: str | None = None,
) -> dict:
    """Prefill-only cache warm. Identical cached prefixes return processed_tokens=0.
    Pass `thinking={"prefix": "..."}` only when `messages` ends with a user turn and
    `open_final_user_turn=False` (`400` otherwise, including a system-only warm).
    `background=True` (2.0.582+) runs only on a loaded, idle MLX model and gives way to
    real requests, answering status "skipped" otherwise: use it when a setting changes or
    a picture is attached, and ignore the answer.
    Pass request_id so callers can cancel via DELETE /v1/requests/{request_id}."""
    body: dict = {
        "model": model,
        "messages": list(messages or []),
        "open_final_user_turn": bool(open_final_user_turn),
    }
    if background:
        body["background"] = True
    if system is not None:
        body["system"] = system
    if thinking is not None:
        body["thinking"] = thinking
    if reasoning_effort is not None:
        body["reasoning_effort"] = reasoning_effort
    if preserve_thinking is not None:
        body["preserve_thinking"] = bool(preserve_thinking)
    key = (api_key or os.environ.get("HEYLOOK_API_KEY") or "").strip()
    hdrs = {"X-Request-ID": request_id or str(uuid.uuid4())}
    if key:
        hdrs["x-api-key"] = key
    r = httpx.post(f"{base}/v1/cache/warm", json=body, headers=hdrs, timeout=60.0)
    r.raise_for_status()
    return r.json()
```

## Thinking control

heylook's frontend shows **one** thinking control per model, built from
`engine.thinking` on the model's `/v1/models` row:

`engine.thinking` is a plain object, not facts: `switch` is the template's
switch variable or null, `depth` is the object below or null, `template` names
the template copy read, and `budget` is `{enforced, reason}` or null.

- **Options**: Default (send neither field); Off and On (`thinking: false` /
  `true`) only when `switch` is non-null; and one level per value in
  `depth.values` that is not in `depth.off`. Values in `off` render the same
  prompt as thinking switched off, so they fold into Off rather than
  appearing as levels.
- **On** is offered only when `depth.default` is null or is itself in `off`;
  otherwise the default level already means on.
- **A level** is sent as `reasoning_effort` with the template's own word, never
  translated, and never gated on thinking being on.
- **`depth.unknown == "verbatim"`** with no switch: a text box, with `values`
  as suggestions, since the template accepts any word.
- **A budget input** (`thinking: {"budget_tokens": N}`) appears only when the
  model has the `thinking_budget` capability (`budget.enforced` is true on
  exactly those models, and `budget.reason` says how), and is hidden while
  thinking is off.
- **`depth.changes_prefix`**: say that changing the level mid-conversation
  re-processes the whole conversation, because the prompt prefix changes and
  the cache cannot be reused.

```python
def thinking_options(row: dict) -> list[tuple[str, dict]]:
    """(label, request fields) pairs for one model's thinking control."""
    thinking = (row.get("engine") or {}).get("thinking") or {}
    depth = thinking.get("depth") or {}
    off = set(depth.get("off") or [])
    opts = [("Default", {})]
    if thinking.get("switch"):
        opts.append(("Off", {"thinking": False}))
        if depth.get("default") is None or depth.get("default") in off:
            opts.append(("On", {"thinking": True}))
    opts += [(v, {"reasoning_effort": v})
             for v in depth.get("values") or [] if v not in off]
    return opts
```

## Model switch

Load the model before the first request to it, so the load is a labelled wait
instead of a silent one inside a generation:

```python
from urllib.parse import quote

r = httpx.post(f"{base}/v1/models/{quote(model, safe='')}/load", params={"warm": "true"},
               headers={"X-Request-ID": str(uuid.uuid4())}, timeout=None)
# 400 unknown id, 503 busy (retry on Retry-After), 500 broken model.
# 200 with warmed: false is still loaded.
```

`warm=true` pays the Metal kernel JIT with a 1-token generation behind the
generation gate: do it on startup and on a model switch, never per request.

## Python: shared-prefix multi-branch streaming (`POST /v1/messages/branches`)

On MLX models advertising `"shared_prefix_batch"` (`2.0.556+`–`2.0.557+`),
prefill a shared prompt once at `B=1` and decode `2..8` lockstep arms with
per-arm post-prefill sampler overrides (`BranchArmParams`, `extra="forbid"`).
Streamed SSE events carry `branch_index: 0..B-1` and terminate on
`event: branches_stop`:

```python
import json
import os
import uuid

import httpx

_BRANCH_ARM_ALLOWED_KEYS = frozenset({
    "max_tokens",
    "temperature",
    "top_p",
    "top_k",
    "min_p",
    "top_n_sigma",
    "xtc_probability",
    "xtc_threshold",
    "repetition_penalty",
    "repetition_context_size",
    "presence_penalty",
    "seed",
    "stop_sequences",
})


def build_branches_body(
    model: str,
    messages: list[dict],
    branches: list[dict],
    *,
    system: str | list[dict] | None = None,
    stream: bool = True,
    **shared_options,
) -> dict:
    """Build a POST /v1/messages/branches payload for 2..8 lockstep arms."""
    if not (2 <= len(branches) <= 8):
        raise ValueError(f"branches must contain 2..8 arms, got {len(branches)}")
    cleaned_arms: list[dict] = []
    for idx, arm in enumerate(branches):
        extra = set(arm) - _BRANCH_ARM_ALLOWED_KEYS
        if extra:
            raise ValueError(f"arm {idx} has forbidden BranchArmParams keys: {sorted(extra)}")
        cleaned_arms.append({k: v for k, v in arm.items() if v is not None})
    body: dict = {
        "model": model,
        "messages": list(messages),
        "branches": cleaned_arms,
        "stream": bool(stream),
    }
    if system is not None:
        body["system"] = system
    body.update({k: v for k, v in shared_options.items() if v is not None})
    return body


def stream_branches(
    base: str,
    model: str,
    messages: list[dict],
    branches: list[dict],
    *,
    system: str | list[dict] | None = None,
    api_key: str | None = None,
    on_text=None,
    **shared_options,
) -> tuple[list[dict], dict]:
    """Stream multiplexed POST /v1/messages/branches SSE events.

    Returns (per_arm_results, branches_stop_payload). Cancel all arms via
    DELETE /v1/requests/{request_id}.
    """
    body = build_branches_body(
        model, messages, branches, system=system, stream=True, **shared_options
    )
    arms = [{"text": "", "thinking": "", "stop_reason": None, "usage": {}} for _ in branches]
    key = (api_key or os.environ.get("HEYLOOK_API_KEY") or "").strip()
    headers = {"Content-Type": "application/json", "X-Request-ID": str(uuid.uuid4())}
    if key:
        headers["x-api-key"] = key

    stop_payload: dict | None = None
    with httpx.Client(timeout=httpx.Timeout(None, connect=10.0)) as client:
        with client.stream("POST", f"{base}/v1/messages/branches", json=body, headers=headers) as r:
            r.raise_for_status()
            event = None
            for line in r.iter_lines():
                if not line:
                    event = None
                    continue
                if line.startswith("event: "):
                    event = line[7:]
                    continue
                if not (line.startswith("data: ") and event):
                    continue
                data = json.loads(line[6:])
                if event == "branches_stop":
                    stop_payload = data
                    break
                if event == "error":
                    err = data.get("error") or {}
                    raise RuntimeError(f"{err.get('type')}: {err.get('message')}")
                idx = data.get("branch_index")
                if not isinstance(idx, int) or not (0 <= idx < len(arms)):
                    continue
                if event == "content_block_delta":
                    delta = data.get("delta") or {}
                    if delta.get("type") == "thinking_delta":
                        arms[idx]["thinking"] += delta.get("thinking") or delta.get("text") or ""
                    elif delta.get("type") == "text_delta":
                        chunk = delta.get("text") or ""
                        arms[idx]["text"] += chunk
                        if on_text and chunk:
                            on_text(idx, chunk)
                elif event == "message_delta":
                    arms[idx]["stop_reason"] = (data.get("delta") or {}).get("stop_reason")
                    arms[idx]["usage"] = data.get("usage") or {}
    if stop_payload is None:
        raise RuntimeError("branch stream ended without branches_stop")
    return arms, stop_payload
```

## Python: multimodal embeddings with dynamic limits

Read `engine.embedding.limits` from `/v1/models` rather than hardcoding batch
sizes or media byte ceilings, and budget base64 uploads at ~75% of
`request_media_bytes` to stay comfortably below the wire cap:

```python
import os
import uuid
import httpx


def pick_ane_embedding_model(
    rows: list[dict],
    *,
    need_modalities: set[str] = frozenset({"text", "image"}),
) -> dict | None:
    """Strictly select a non-evicting CoreAI ANE embedding model (never GPU MLX/gguf)."""
    for row in rows:
        caps = set(row.get("capabilities") or [])
        if "embedding" not in caps:
            continue
        engine = row.get("engine") or {}
        runtime = (engine.get("runtime") or {}).get("value")
        emb = engine.get("embedding") or {}
        mods = set(emb.get("modalities") or [])
        if runtime == "coreai-ane" and emb.get("compute") == "ane" and need_modalities <= mods:
            return row
    return None


def _item_media_bytes(item: dict) -> int:
    total = 0
    for block in item.get("content") or []:
        src = block.get("source") or {}
        if src.get("type") == "base64" and src.get("data"):
            total += len(src["data"]) * 3 // 4
    return total


def plan_embedding_batches(
    items: list[dict],
    limits: dict,
    *,
    max_raw_ratio: float = 0.75,
) -> list[list[dict]]:
    """Split embedding items by engine.embedding.limits (items & request_media_bytes)."""
    max_items = max(1, int(limits["items"]))
    media_cap = int(limits["request_media_bytes"])
    raw_budget = max(1, int(media_cap * max_raw_ratio))

    batches: list[list[dict]] = []
    cur: list[dict] = []
    cur_bytes = 0
    for item in items:
        item_bytes = _item_media_bytes(item)
        if item_bytes > media_cap:
            raise ValueError(f"item media ({item_bytes} B) exceeds cap ({media_cap} B)")
        if cur and (len(cur) >= max_items or cur_bytes + item_bytes > raw_budget):
            batches.append(cur)
            cur = []
            cur_bytes = 0
        cur.append(item)
        cur_bytes += item_bytes
    if cur:
        batches.append(cur)
    return batches


def embed_items(
    base: str,
    model_row: dict,
    items: list[dict],
    *,
    dimensions: int | None = None,
    api_key: str | None = None,
) -> list[dict]:
    """Post embedding batches, checking engine.embedding.limits dynamically."""
    emb = model_row["engine"]["embedding"]
    key = (api_key or os.environ.get("HEYLOOK_API_KEY") or "").strip()
    results: list[dict] = []
    for batch in plan_embedding_batches(items, emb["limits"]):
        body: dict = {"model": model_row["id"], "input": batch}
        if dimensions is not None:
            body["dimensions"] = dimensions
        hdrs = {"X-Request-ID": str(uuid.uuid4())}
        if key:
            hdrs["x-api-key"] = key
        r = httpx.post(
            f"{base}/v1/embeddings",
            json=body,
            headers=hdrs,
            timeout=None,
        )
        r.raise_for_status()
        results.extend(sorted(r.json()["data"], key=lambda row: row["index"]))
    return results
```

For long videos on MLX or CoreAI ANE (`engine.embedding.video_windows`
non-null), attach `"windows": {}` (defaults to `"fps"` sampling, non-overlapping
`stride == seconds`) on a standalone video item, pass `"stride"` (e.g.
`{"seconds": 32, "stride": 16, "sampling": "content"}`) for overlapping sliding
windows up to `video_windows.max_windows` (`256`), and check
`video_windows.max_seconds` (clamped to the compiled text bucket on CoreAI ANE).

## Python: native audio (STT + streaming PCM16 TTS)

Audio models live in isolated, non-evicting child workers (`mlx-audio` for MLX
STT/TTS; `coreai-ane` with `engine.audio.compute == "ane"` for Apple Neural
Engine speech bundles). Prefer an ANE STT row when available to keep speech
transcription off the Metal GPU during concurrent LLM streaming:

```python
import os
import uuid
from typing import Iterator

import httpx


def pick_stt_model(rows: list[dict]) -> dict | None:
    """Pick the best STT row from /v1/models, preferring Apple Neural Engine (compute='ane')."""
    stt = [r for r in rows if "stt" in (r.get("capabilities") or [])]
    if not stt:
        return None

    def _rank(row: dict) -> tuple[int, int, str]:
        audio = (row.get("engine") or {}).get("audio") or {}
        is_ane = audio.get("compute") == "ane"
        arch = str(audio.get("architecture") or "").lower()
        is_cohere = "cohere" in arch
        return (0 if is_ane else 1, 0 if is_cohere else 1, row["id"])

    return min(stt, key=_rank)


def transcribe_wav(
    base: str,
    model_id: str,
    wav_bytes: bytes,
    *,
    language: str | None = None,
    api_key: str | None = None,
) -> dict:
    """POST /v1/audio/transcriptions with a valid RIFF/WAVE payload.

    Returns {text, language, duration_s, performance, acoustics} on 2.0.363+
    (null-check acoustics on older servers and f0_*/hf_lf_db on silence/whispers).
    """
    key = (api_key or os.environ.get("HEYLOOK_API_KEY") or "").strip()
    headers = {"X-Request-ID": str(uuid.uuid4())}
    if key:
        headers["x-api-key"] = key
    data = {"model": model_id}
    if language:
        data["language"] = language
    r = httpx.post(
        f"{base}/v1/audio/transcriptions",
        data=data,
        files={"file": ("clip.wav", wav_bytes, "audio/wav")},
        headers=headers,
        timeout=60.0,
    )
    r.raise_for_status()
    return r.json()


def pick_tts_model(rows: list[dict], *, prefer_voice_cloning: bool = False) -> dict | None:
    """Pick the best TTS row from /v1/models.

    Prefers checkpoints combining voice_cloning + tts_instruct + tts_prosody
    (such as donor-backed Qwen3-TTS CustomVoice 1.7B) so built-in and cloned
    voices share one resident model with full style and prosody control.
    """
    tts = [r for r in rows if "tts" in (r.get("capabilities") or [])]
    if not tts:
        return None

    def _rank(row: dict) -> tuple[int, int, int, int, str]:
        caps = set(row.get("capabilities") or [])
        has_clone = "voice_cloning" in caps
        has_instruct = "tts_instruct" in caps
        has_prosody = "tts_prosody" in caps
        has_stream = "tts_streaming" in caps
        if prefer_voice_cloning:
            # Prefer models supporting BOTH cloning and instruct/prosody over
            # Base-only, while never letting a clone-less row beat a cloner.
            return (
                0 if has_clone else 1,
                0 if (has_clone and has_instruct and has_prosody) else 1,
                0 if (has_clone and has_instruct) else 1,
                0 if has_stream else 1,
                row["id"],
            )
        return (
            0 if has_prosody else 1,
            0 if has_instruct else 1,
            0 if has_clone else 1,
            0 if has_stream else 1,
            row["id"],
        )

    return min(tts, key=_rank)


def build_tts_speech_body(
    model_id: str,
    text: str,
    *,
    voice: str = "default",
    instruct: str | None = None,
    prosody: dict[str, float] | None = None,
    prosody_end: dict[str, float] | None = None,
    temperature: float | None = None,
    top_k: int | None = None,
    subtalker_temperature: float | None = None,
    seed: int | None = None,
    response_format: str = "pcm",
    stream: bool = True,
) -> dict:
    """Build a strict POST /v1/audio/speech payload.

    Omits `instruct` whenever any non-zero `prosody` or `prosody_end` axis is
    active so cached text instruct does not fight opposing moods
    (whisper/stern/sigh); both (voice, instruct) and (voice, null) remain hot
    in TalkerPrefixCache. Pass `prosody_end={}` with active `prosody` to decay
    smoothly back to neutral. Set `subtalker_temperature` (`0.0..0.4`, `2.0.425+`)
    to tighten turn-to-turn timbre without flattening Talker prosody. Omit
    `seed` for natural per-turn randomness, or pass an integer `0..4294967294`
    (`2.0.424+`) for reproducible synthesis.
    """
    body: dict = {
        "model": model_id,
        "input": text,
        "voice": voice,
        "response_format": response_format,
        "stream": stream,
    }
    active_prosody = {k: float(v) for k, v in (prosody or {}).items() if float(v) != 0.0}
    active_end = (
        {k: float(v) for k, v in prosody_end.items() if float(v) != 0.0}
        if prosody_end is not None else None
    )
    has_prosody = bool(active_prosody or active_end)
    if active_prosody:
        body["prosody"] = active_prosody
    if active_end is not None and has_prosody:
        body["prosody_end"] = active_end
    if not has_prosody and instruct and instruct.strip():
        body["instruct"] = instruct.strip()
    if temperature is not None:
        body["temperature"] = float(temperature)
    if top_k is not None:
        body["top_k"] = int(top_k)
    if subtalker_temperature is not None:
        body["subtalker_temperature"] = float(subtalker_temperature)
    if seed is not None:
        body["seed"] = int(seed)
    return body


def stream_tts_pcm(
    base: str,
    model_id: str,
    text: str,
    *,
    voice: str = "default",
    instruct: str | None = None,
    prosody: dict[str, float] | None = None,
    prosody_end: dict[str, float] | None = None,
    temperature: float | None = None,
    top_k: int | None = None,
    subtalker_temperature: float | None = None,
    seed: int | None = None,
    api_key: str | None = None,
) -> Iterator[bytes]:
    """Stream containerless 24 kHz mono int16le PCM from POST /v1/audio/speech.

    Body is strict (extra='forbid'); omit instruct unless the row advertises
    `tts_instruct`, and omit prosody/prosody_end unless it advertises
    `tts_prosody`. Read `r.headers.get("X-Audio-Voice-Cache")` for cache hit
    telemetry. Cancel mid-stream by closing the generator or calling
    DELETE /v1/requests/{request_id}.
    """
    key = (api_key or os.environ.get("HEYLOOK_API_KEY") or "").strip()
    headers = {"X-Request-ID": str(uuid.uuid4())}
    if key:
        headers["x-api-key"] = key
    body = build_tts_speech_body(
        model_id,
        text,
        voice=voice,
        instruct=instruct,
        prosody=prosody,
        prosody_end=prosody_end,
        temperature=temperature,
        top_k=top_k,
        subtalker_temperature=subtalker_temperature,
        seed=seed,
        response_format="pcm",
        stream=True,
    )
    with httpx.Client(timeout=httpx.Timeout(None, connect=10.0)) as client:
        with client.stream("POST", f"{base}/v1/audio/speech", json=body, headers=headers) as r:
            r.raise_for_status()
            for chunk in r.iter_bytes():
                if chunk:
                    yield chunk
```
