# Audio (STT, Streaming TTS, and Named Voices)

Native speech-to-text (`/v1/audio/transcriptions`), streaming text-to-speech
(`/v1/audio/speech`), and server-side named voices (`/v1/audio/voices`) run in
**isolated, non-evicting child workers**. Audio requests overlap cleanly with
`/v1/messages` generation without evicting the resident LLM or waiting behind
the LLM generation gate.

Shapes are in the running server's `/openapi.json`; heylook's own contract is
`docs/frontend_v3_spec.md` §4 and `docs/api_integration.md` §11 in the heylook
repo.

## Finding an audio model

Check `GET /v1/capabilities` for `endpoints.audio_transcriptions` (advertised
when either `mlx-audio` or the CoreAI ANE worker is installed) and
`endpoints.audio_speech` (advertised when `mlx-audio` is installed; direct
macOS dependency since `2.0.336`, no `[audio]` extra required).

On `GET /v1/models`, audio rows carry `engine.audio` (null on chat and
embedding models) and **never** list `chat` in `capabilities`:

- **STT selector**: filter on `stt` (`probe.py --need stt`).
- **TTS selector**: filter on `tts` (`probe.py --need tts`), plus optional
  `tts_streaming`, `voice_cloning`, and `tts_instruct`.
- **Two STT runtimes**:
  - `engine.runtime.value == "mlx-audio"` (`AudioRouter`): isolated Python
    worker running `mlx-audio` (`parakeet`, `nemotron_asr`, `cohere_asr` /
    `cohere_asr_v2`, and `qwen3_tts`).
  - `engine.runtime.value == "coreai-ane"` with `engine.audio.compute == "ane"`
    (`CoreAIRouter`): isolated Swift `heylook-coreai-worker` running compiled
    Apple Neural Engine `.aimodel` / `.mlmodelc` speech bundles
    (`coreai_parakeet`, `coreai_whisper`, `coreai_cohere_asr_v2`), keeping STT
    completely off the Metal GPU while an LLM is streaming.

`engine.audio` fields:

| Field | Use |
|---|---|
| `kind` | `"stt"` or `"tts"` |
| `architecture` | e.g. `coreai_cohere_asr_v2`, `coreai_parakeet`, `coreai_whisper`, `cohere_asr_v2`, `parakeet`, `nemotron_asr`, `qwen3_tts` |
| `compute` | `"ane"` on CoreAI / CoreML Apple Neural Engine bundles (absent on MLX GPU audio rows) |
| `tts_model_type` | TTS only: `"base"`, `"custom_voice"`, or `"voice_design"` |
| `sample_rate`, `channels` | Native sample rate (16000 STT, 24000 TTS) and channel count (`1`) |
| `supported_formats` | `["wav"]` (STT) or `["pcm", "wav"]` (TTS) |
| `supports_streaming_pcm` | Whether `stream: true` + `response_format: "pcm"` is supported |
| `supports_ref_audio` | Whether inline `ref_audio` cloning and `/v1/audio/voices` uploads are supported |
| `supports_instruct` | Whether `instruct` vocal style cues are honoured (required on `voice_design`) |
| `voices` | Deterministic list of registered server-side voices + built-in checkpoint speakers |
| `limits` | Enforced caps: `max_audio_bytes` (STT: 32 MiB); `max_input_chars` (8192), `max_ref_audio_bytes` (16 MiB), `max_ref_text_chars` (2048), `max_instruct_chars` (512), `streaming_interval_min_s` (`0.08`), `streaming_interval_max_s` (`2.0`) |

Preload and warm any STT or TTS model without touching the LLM LRU via
`POST /v1/models/{id}/load?warm=true`.

## Speech-to-text: `POST /v1/audio/transcriptions`

Multipart form upload (`Content-Type: multipart/form-data`):

- `file`: valid RIFF/WAVE audio clip (`audio/wav`, up to `limits.max_audio_bytes` = 32 MiB; 16 kHz mono PCM16 recommended)
- `model`: discovered STT model id
- `language`: optional ISO language hint (e.g. `"en"`)

Response (`200 OK`, `application/json`, echoing `X-Request-ID`):

```json
{
  "text": "Transcribed text.",
  "language": "en",
  "duration_s": 2.14,
  "performance": {
    "latency_ms": 180.0,
    "rtf": 0.084,
    "model": "<stt-model-id>"
  }
}
```

Send a fresh `X-Request-ID`; `DELETE /v1/requests/{id}` cancels in-flight MLX
and CoreAI ANE transcriptions (`409` / `499`).

## Streaming text-to-speech: `POST /v1/audio/speech`

**The body is strict (`extra="forbid"`):** any unknown field is a `422`.

```json
{
  "model": "<discovered tts model id>",
  "input": "Hello from heylook.",
  "voice": "default",
  "response_format": "pcm",
  "stream": true,
  "instruct": "Warm, calm delivery.",
  "language": "English",
  "streaming_interval": 0.16
}
```

- **Streaming PCM16 vs. WAV**: `stream: true` (default) requires
  `response_format: "pcm"` (`422` with `"wav"`) and streams raw containerless
  signed 16-bit little-endian mono PCM (`Content-Type: audio/pcm`,
  `X-Audio-Sample-Rate`, `X-Audio-Channels`, `X-Request-ID`,
  `Cache-Control: no-store`, `X-Accel-Buffering: no`). Set `stream: false` for
  complete `audio/wav` or `audio/pcm` responses.
- **Voices and cloning**:
  - Pass a built-in speaker or registered voice from `engine.audio.voices` in
    `voice` (or `"default"` / omit).
  - Or pass inline `ref_audio` (`{"type": "base64", "media_type": "audio/wav",
    "data": "..."}` or `{"type": "url", "url": "https://..."}`, up to 16 MiB)
    plus optional `ref_text` on `voice_cloning` models. **Never send local
    server filesystem paths** (`422`).
  - Do not combine an explicit non-default `voice` with `ref_audio` (`422`),
    and do not send `ref_text` without `ref_audio` (`422`).
- **Style and sampling knobs**:
  - `instruct` (1..512 chars): gated on `tts_instruct` (`422` when unsupported;
    required on `tts_model_type == "voice_design"`).
  - Optional bounded knobs: `language`, `temperature` (`0.05..2.0`), `top_p`
    (`0.05..1.0`), `repetition_penalty` (`1.0..3.0`), `streaming_interval`
    (`0.08..2.0` s; default `0.16` s).
- **Barge-in cancellation**: hanging up or calling `DELETE /v1/requests/{id}`
  cancels synthesis cleanly between codec frames.

## Named voice registry: `/v1/audio/voices`

Upload a reference WAV once on a `voice_cloning` model so per-clause
`/v1/audio/speech` calls reference `voice: "<name>"` with zero per-request
base64 upload:

- `POST /v1/audio/voices` (`multipart/form-data`): `model`, `name` matching
  `^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$` (no `..`), `file` (valid RIFF/WAVE up to
  16 MiB), optional `ref_text` (<=2048 chars), `overwrite` (default `true`).
  Returns `201` (created) or `200` (overwritten) with
  `{model, name, bytes, duration_s, sample_rate, has_ref_text, sha256}`, and
  immediately invalidates cached voice tensors in the worker. Returns `409`
  when `overwrite=false` and the voice already exists.
- `DELETE /v1/audio/voices/{model}/{name}` deletes the voice and evicts its
  cached tensors (`{deleted: true, model, name}`; `404` if missing).

## Errors

| Code | Condition |
|---|---|
| 400 | Non-STT model sent to `/transcriptions`, non-TTS model sent to `/speech` or `/voices`, or symlink/path-escape guard |
| 401 | Server-wide access gate enabled and `x-api-key` / `Authorization: Bearer` / session cookie missing or invalid |
| 403 | Unknown `Host` header, or cross-origin / `same-site` `POST` / `DELETE` (`csrf_rejected`) |
| 404 | Unknown model id or unknown voice name on `DELETE` |
| 409 | Cancelled request, or `overwrite=false` on an existing voice |
| 422 | Extra field on `/speech`, non-WAV or oversized upload, `stream=true` with `wav`, unsupported `ref_audio` / `instruct` / `stream`, local path in `ref_audio`, unknown `voice`, or invalid voice slug |
| 499 | Cancelled in-flight CoreAI ANE transcription |
| 500 | Worker inference failure |
| 503 | Audio runtime unavailable (`mlx-audio` / `heylook-coreai-worker` missing) or `auth_misconfigured` |
