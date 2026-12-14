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
  `tts_streaming`, `voice_cloning`, `tts_instruct`, and `tts_prosody`. On
  `2.0.351+`, `Qwen3-TTS` `CustomVoice` 1.7B checkpoints with a bundled,
  sidecar (`<model_dir>/speaker_encoder/`), or sibling `Base` speaker encoder
  advertise **all** of `voice_cloning`, `tts_instruct`, and (with a
  `prosody_axes/` pack) `tts_prosody`, unifying built-in and cloned voices on
  one resident model with zero `Base <-> CustomVoice` reloads.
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
| `supports_ref_audio` | Whether inline `ref_audio` cloning and `/v1/audio/voices` uploads are supported (once loaded, reports whether the runtime overlay / speaker encoder graft actually bound — `2.0.411+`) |
| `speaker_encoder_source` | Present when a `CustomVoice` checkpoint grafts a speaker encoder (`"bundled"`, `"sidecar"`, or `"sibling_base"`) |
| `supports_instruct` | Whether `instruct` vocal style cues are honoured (required on `voice_design`; `false` on `Base` and `0.6B`) |
| `supports_prosody` | Whether post-prefix mid-layer `prosody` axis steering is supported (`"tts_prosody"` capability; once loaded, reflects actual runtime bind status — `2.0.411+`) |
| `prosody_source` | `"sidecar"` (`<model_dir>/prosody_axes/`) or `"sibling"` when `supports_prosody` is true |
| `prosody_axes` | Offered continuous axis names (e.g. `["warm", "whisper", "energetic", "urgent", "amused", "tender", "sigh", "stern"]`; `[]` when unsupported or unbound at load) |
| `voices` | Merged deterministic list `[...builtin_voices, ...registered_voices]` (`voices[0]` stays the first built-in speaker when built-ins exist) |
| `builtin_voices` | Checkpoint's native built-in speakers (`[]` on `Base`/`VoiceDesign`); use this for built-in speaker dropdowns |
| `registered_voices` | Model-agnostic managed voices from SQLite `voices` + content-addressed `data/voices/` (`2.0.429+`, overlaid via in-memory `VoiceRegistry` while keeping model weight folders read-only); use `GET/POST/DELETE /v1/audio/voices` to manage them |
| `limits` | Enforced caps: `max_audio_bytes` (STT: 32 MiB); `max_input_chars` (8192), `max_ref_audio_bytes` (16 MiB), `max_ref_text_chars` (2048), `max_instruct_chars` (512), `max_prosody_axes` (`16`), `prosody_weight_min` (`-2.0`), `prosody_weight_max` (`2.0`), `streaming_interval_min_s` (`0.08`), `streaming_interval_max_s` (`2.0`) |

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
  },
  "acoustics": {
    "rms_db": -22.4,
    "peak_db": -4.1,
    "voiced_s": 1.62,
    "voiced_ratio": 0.76,
    "pause_ratio": 0.24,
    "f0_median_hz": 178.5,
    "f0_iqr_st": 3.2,
    "hf_lf_db": -9.8,
    "words_per_sec": 3.09
  }
}
```

- **Stateless physical `acoustics` (`2.0.363+`, both `mlx-audio` and `coreai-ane`)**:
  extracted concurrently with STT transcription directly from the uploaded WAV
  (zero session or speaker state; callers maintain any per-speaker rolling
  baseline themselves):
  - `rms_db` / `peak_db`: full-clip level in dBFS (floor `-100.0`).
  - `voiced_s` / `voiced_ratio`: harmonic voiced speech duration and share of
    active speech frames.
  - `pause_ratio`: share of frames below the adaptive speech-activity floor
    (`1.0` on silence).
  - `f0_median_hz` / `f0_iqr_st`: median fundamental pitch (Hz, `70..450 Hz`)
    and interquartile spread (semitones) across voiced frames — `null` on
    silence or unvoiced speech (e.g. pure whispers).
  - `hf_lf_db`: spectral balance `10*log10(P[2..6 kHz] / P[0.1..1 kHz])` across
    active frames — `null` on silence or sample rates below ~4.2 kHz.
  - `words_per_sec`: transcript words divided by active speech duration (`0.0`
    when transcript is empty).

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
  "prosody": {"warm": 0.85},
  "prosody_end": {"whisper": 0.9},
  "language": "English",
  "streaming_interval": 0.16
}
```

- **Streaming PCM16 vs. WAV**: `stream: true` (default) requires
  `response_format: "pcm"` (`422` with `"wav"`) and streams raw containerless
  signed 16-bit little-endian mono PCM (`Content-Type: audio/pcm`,
  `X-Audio-Sample-Rate`, `X-Audio-Channels`, `X-Audio-Voice-Cache`,
  `X-Request-ID`, `Cache-Control: no-store`, `X-Accel-Buffering: no`) with an
  eager 1-frame chunk-1 emit (`~80 ms`) and a compiled 15-step residual code
  predictor. Set `stream: false` for complete `audio/wav` or `audio/pcm`
  responses (also carrying `X-Audio-Voice-Cache`: `"prefix_hit" |
  "prefix_miss" | "hit" | "miss" | "na"`).
- **Voices and cloning**:
  - Pass a built-in speaker (`engine.audio.builtin_voices`) or registered voice
    (`engine.audio.registered_voices`) in `voice` (or `"default"` / omit).
    Read `builtin_voices` for built-in speaker menus so registered clones never
    pollute default speaker pickers.
  - Or pass inline `ref_audio` (`{"type": "base64", "media_type": "audio/wav",
    "data": "..."}` or `{"type": "url", "url": "https://..."}`, up to 16 MiB)
    plus optional `ref_text` on `voice_cloning` models. **Never send local
    server filesystem paths** (`422`).
  - Do not combine an explicit non-default `voice` with `ref_audio` (`422`),
    and do not send `ref_text` without `ref_audio` (`422`).
  - **Voice cloning modes & ideal reference clips**:
    - `Qwen3-TTS` `Base` runs full **ICL** (`ref_codes` + `ref_text` alignment +
      2.0 s vocoder priming) — highest vocal/accent/cadence fidelity, but no
      `instruct`/`prosody`. Provide **6–10 s** of clean 24 kHz+ mono speech with
      an **exact verbatim `ref_text`** and tight silence trimming (the last 2.0 s
      primes the streaming vocoder). Since `2.0.428`, the `speaker_embed` branch
      inside `Base` ICL also runs server-side pre-ECAPA-TDNN conditioning (edge
      silence trim, DC removal, `-18 dBFS` RMS normalization under `-1 dBFS`
      peak ceiling, and `> 8 s` multi-segment averaging at natural ECAPA norm)
      while leaving the raw waveform fed to `speech_tokenizer.encode`
      (`ref_codes`) and vocoder priming untouched.
    - Donor-backed `CustomVoice` (`2.0.351+`) runs shell-normalized
      **`x_vector_only`** (ECAPA-TDNN speaker vector, `ref_text` unused during
      synthesis) so one resident model combines voice cloning with `instruct`
      and continuous `prosody` without prefix-cache jumps. Since `2.0.426`,
      heylook automatically trims leading/trailing silence, removes DC offset,
      RMS-normalizes active speech toward `-18 dBFS` (with a `-1 dBFS` peak
      ceiling), and on clips `> 8 s` averages unit embeddings across up to 6
      overlapping `6 s` active-speech segments before the `A1a` shell rescale.
      Provide **8–15 s** (sweet spot 10–12 s) of clean, dry, single-speaker
      speech with natural pitch range (`24 kHz+` mono PCM16 WAV), and lower
      `subtalker_temperature` (`0.0..0.4`) to tighten turn-to-turn timbre lock.
- **Style (`instruct`), continuous `prosody` steering, and `TalkerPrefixCache`**:
  - `instruct` (1..512 chars): gated on `tts_instruct` (`422` when unsupported;
    required on `tts_model_type == "voice_design"`).
  - `prosody` (`dict[str, float]`, `2.0.353+`) and optional `prosody_end`
    (`dict[str, float]`, `2.0.358+`): gated on `tts_prosody` /
    `engine.audio.supports_prosody`. Each accepts up to `limits.max_prosody_axes`
    (`16`) case-insensitive axis keys from `engine.audio.prosody_axes`, with
    strict finite numeric weights in `limits.prosody_weight_min..max`
    (`-2.0..2.0`; booleans, strings, NaN/Inf, unknown or duplicate keys, and
    unsupported models answer `422`). `prosody_end` smoothly interpolates from
    `prosody` (or neutral `{}` if `prosody` is omitted) to `prosody_end`
    across the utterance (explicit `prosody_end: {}` decays back to neutral).
    Steering applies post-prefix at Talker mid-layers so per-clause mood shifts,
    multi-axis blends, and intra-clause trajectories hit `TalkerPrefixCache` (96
    entries, `X-Audio-Voice-Cache: prefix_hit`) with zero prefix misses or
    code-predictor recompiles.
  - **Omit `instruct` (or send `"instruct": null`) whenever `prosody` is
    active**: the server auto-damps `prosody` if stacked on a non-empty
    `instruct`, and a cheerful cached text `instruct` anchors voicing against
    opposing moods (`whisper`, `stern`, `sigh`). Because `TalkerPrefixCache`
    holds 96 entries, both `(voice, base_instruct)` for neutral speech and
    `(voice, null)` for prosody-steered turns stay hot simultaneously.
  - Optional bounded knobs: `language`, `temperature` (`0.05..2.0`), `top_k`
    (`2.0.425+`, strict integer `0..2048`, `0` disables; checkpoint default `50`),
    `top_p` (`0.05..1.0`), `subtalker_temperature` (`2.0.425+`, `0.0..2.0`;
    controls Code Predictor codebooks `1..15` independently of Talker codebook
    `0` — `0.0` greedy or `0.2..0.4` tightens turn-to-turn vocal timbre while
    keeping Talker prosody expressive), `subtalker_top_k` (`0..2048`),
    `subtalker_top_p` (`0.05..1.0`), `repetition_penalty` (`1.0..3.0`),
    `streaming_interval` (`0.08..2.0` s; default `0.16` s), and `seed`
    (`2.0.424+`, strict integer `0..4294967294` matching `/v1/messages`; omit
    for a fresh random draw on each turn/clause in live conversation, or pass an
    integer for reproducible A/B tests and replays using stateless per-request
    RNG keys across Talker and the compiled 15-step Code Predictor with zero
    global RNG mutation, zero recompiles per seed, and zero `TalkerPrefixCache`
    / `PreparedVoiceCache` invalidation). Both prosody-steered and unsteered
    `CustomVoice` / `VoiceDesign` runs apply a text-scaled `max_tokens` EOS
    guardrail (`2.0.373` / `2.0.375`) to prevent trailing stalls on short
    clauses.
- **Barge-in cancellation**: hanging up or calling `DELETE /v1/requests/{id}`
  cancels synthesis cleanly between codec frames.

## Named voice registry: `/v1/audio/voices`

Upload a reference WAV once into the **model-agnostic** content-addressed voice
store (`data/voices/<sha[:2]>/<sha>.wav` + SQLite `voices` with `COLLATE NOCASE`,
preserved across `POST /v1/data/clear`; `2.0.429+`) so per-clause
`/v1/audio/speech` calls on any cloning-capable model (`CustomVoice` or `Base`)
reference `voice: "<name>"` with zero per-request base64 upload and model weight
directories stay read-only:

- `GET /v1/audio/voices` (`2.0.429+`, optional `?owner_app=` filter) returns
  `{voices, total}` with `name`, `bytes`, `duration_s`, `sample_rate`,
  `has_ref_text`, `sha256`, `owner_app`, `acoustics`, `created_at`,
  `updated_at`, and `last_used_at` (throttled hourly on use; zero absolute
  paths).
- `POST /v1/audio/voices` (`multipart/form-data`): `name` matching
  `^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$` (no `..`, and **cannot collide
  case-insensitively with built-in speakers across any discovered TTS model**
  — `422`), `file` (valid RIFF/WAVE up to 16 MiB), optional `model`, optional
  `ref_text` (<=2048 chars), `overwrite` (default `true`), optional `owner_app`
  (default `"user"`, regex `^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$`). Computes
  stateless WAV `acoustics`, enforces managed store quotas (`HEYLOOK_MAX_VOICES`
  default `256`, `HEYLOOK_MAX_VOICES_BYTES` default `512 MiB` unique bytes ->
  `413`; `2.0.432+`), logs a `WARNING` if `overwrite=true` changes `owner_app`,
  returns `201` (created) or `200` (overwritten) with
  `{model, name, bytes, duration_s, sample_rate, has_ref_text, sha256, owner_app, acoustics}`,
  and atomically evicts `PreparedVoiceCache`, `SpeakerEmbedCache`, and
  `TalkerPrefixCache` entries across all loaded TTS models. Returns `409` when
  `overwrite=false` and the voice already exists.
- `DELETE /v1/audio/voices/{name}` (`2.0.429+`, plus backward-compatible
  `DELETE /v1/audio/voices/{model}/{name}`) deletes the voice globally, unlinks
  its WAV only when its `sha256` refcount reaches `0`, and evicts all three
  worker caches across all loaded TTS models (`{deleted: true, model, name}`;
  `404` if missing; `422` if `name` matches a built-in speaker).

## Errors

| Code | Condition |
|---|---|
| 400 | Non-STT model sent to `/transcriptions`, non-TTS model sent to `/speech` or `/voices`, or symlink/path-escape guard |
| 401 | Server-wide access gate enabled and `x-api-key` / `Authorization: Bearer` / session cookie missing or invalid |
| 403 | Unknown `Host` header, or cross-origin / `same-site` `POST` / `DELETE` (`csrf_rejected`) |
| 404 | Unknown model id or unknown voice name on `DELETE` |
| 409 | Cancelled request, or `overwrite=false` on an existing voice |
| 413 | Managed voice store quota reached (`HEYLOOK_MAX_VOICES` or `HEYLOOK_MAX_VOICES_BYTES`; `2.0.432+`) |
| 422 | Extra field on `/speech`, non-WAV or oversized upload, `stream=true` with `wav`, statically unsupported `ref_audio` / `instruct` / `prosody` / `stream`, unknown/duplicate/out-of-range `prosody` weight, out-of-range or non-integer `seed`, local path in `ref_audio`, unknown `voice`, built-in speaker name collision on `/voices`, or invalid voice slug |
| 499 | Cancelled in-flight CoreAI ANE transcription |
| 500 | Worker inference failure |
| 503 | Audio runtime unavailable (`mlx-audio` / `heylook-coreai-worker` missing), runtime TTS overlay / `speaker_encoder` graft / `prosody` pack failed to bind at load (`2.0.411+`), or `auth_misconfigured` |
