# Model-family guidance (samplers, thinking, TTS prosody & latency)

Runtime discovery (`/v1/models` `capabilities` and `engine.*`) always outranks
static assumptions: model ids are install-local, operators can override
templates (`chat_template.heylook.jinja`) or defaults (`model.heylook.toml`),
and any control must still be gated on `capabilities` and `engine`. Use this
guide when tuning prompts, presets, thinking budgets, samplers, or caching for
specific model families served by heylook.

## Cross-family rules

1. **Omit sampler fields you have no opinion on.** Unset fields resolve through
   heylook's 4-layer cascade (global floor `temp=1.0, top_p=0.95,
   max_tokens=16384` -> vendor `generation_config.json` / GGUF header ->
   `model.heylook.toml` — including per-model `thinking_budget_tokens >= 1` and
   `repetition_context_size >= 1` across both MLX and GGUF -> request).
   Hardcoding client defaults (like `max_tokens: 1024` or `top_k: 40`) overrides
   vendor tuning on every call. When a model pins a per-model
   `thinking_budget_tokens` default and a single call needs unbounded reasoning,
   send `thinking: {"budget_tokens": 0}` (explicit uncap sentinel).
2. **Never judge thinking bloat or speculative acceptance under greedy
   `temperature: 0.0` alone.** Greedy decoding exaggerates `<think>` looping and
   distorts MTP draft acceptance compared to stochastic vendor/production
   sampling (`temperature: 1.0`, `min_p: 0.05` or `top_p: 0.95`).
3. **Know what keeps MLX speculative drafting (`mtp` & `dflash` / `DFlash2` on `b1_runner`) active vs. what disables it:**

| Feature / request parameter | MLX drafting (`mtp` & `dflash`) | Prefix cache (APC) | Notes |
|---|---|---|---|
| `temperature`, `top_p`, `top_k`, `min_p`, `top_n_sigma`, `xtc_*`, `seed` | **Active** | Preserved | Lossless **Sun et al. block verification** (`2.0.421+`); `top_n_sigma` & reply-only deterministic `SS_XTC` (`2.0.555+`); stateless `mx.random.key` (`2.0.422+`) |
| `presence_penalty`, `repetition_penalty` | **Active** (`mtp` & `dflash`) | Preserved | MLX counts generated tokens only; GGUF includes prompt tail |
| `thinking.budget_tokens`, `thinking.prefix`, `thinking_loop_guard`, & live `reasoning-end` | **Active** (`mtp` & `dflash`) | Preserved | Includes Muse channel-hop close (`2.0.553+`); `prefix` pre-injects thought onset (`2.0.551+`); `/v1/cache/warm` persists drafter KV |
| `layer_contrast` (DoLa) | Disabled for turn | Preserved | 4 native MLX families (`qwen4*`, `qwen3_5*`, `gemma4*`, `muse_glimmer*`); passes through `<think>` (`0.0`); `loop_contrast` retired `422` (`2.0.551`) |
| Prompts exceeding `draft_max_context` | Disabled for turn | Preserved | Reported in `performance.decoding.draft_blocked` |

4. **Sampler speed & penalty hygiene across all families:**
   - **Wide-vocab Metal sampling (`2.0.422+`):** MLX runs a 2-stage chunked
     Metal `top_k` + fused `logsumexp` kernel (`1 <= K <= 64`), exactness-checked
     top-512 sparse `top_p` (keeping `top_k: 0, 0 < top_p < 1` on sparse block
     verify), and zero-sort log-space `min_p`, so `top_k`, `top_p`, and `min_p`
     are all fast on wide-vocab models (`248K` Qwen4 / `262K` Gemma 4) without
     full-vocab sort overhead.
   - Prefer `presence_penalty` (`0.3`–`0.6` for prose; `0.0` for code, SQL, and
     strict JSON where identifiers repeat verbatim) over `repetition_penalty`.
   - Keep `repetition_penalty` at `1.0` for assistant chat, thinking turns, and
     structured output: multiplicative logit scaling above `1.05` corrupts
     whitespace, JSON braces, Markdown fences, and closing thought tags.
   - When using `min_p` (e.g. `0.04`–`0.08`) for varied prose, explicitly send
     `top_k: 0` so a vendor `generation_config.json` `top_k` ceiling (often `20`)
     does not clip adaptive tail selection.

---

## Gemma 4 (`26B-A4B` MoE & `31B` Dense MLX + MTP)

- **Boolean thinking switch only (no trained `reasoning_effort` tiers):**
  Gemma 4 uses native `<|channel>thought\n...<channel|>` delimiters and exposes
  a boolean thinking switch (`engine.thinking.switch`) with no depth tiers.
  Never send `reasoning_effort` to Gemma 4 (`400`).
- **Curbing edit & structured-output CoT latency (`thinking.budget_tokens`):**
  Uncapped Gemma 4 MoE thinking frequently burns 1,000–5,000+ thought tokens on
  multimodal prompt-expansion or JSON-editing tasks — often taking longer than
  downstream image/video renders. Use engine-enforced `budget_tokens`:
  - `thinking: {"type": "enabled", "budget_tokens": 512}` (or `512`–`1024`) is
    the quality/latency sweet spot: on `2.0.387+` MLX closes cleanly at a
    natural sentence or paragraph boundary inside the final 15% of the cap
    (falling back to a hard close after `budget_tokens + 1` thinking tokens), cutting wall latency roughly 2x
    while keeping **MTP speculative drafting active**, maintaining zero-repair
    JSON compliance, and preserving visual grounding (catching image-vs-prompt
    contradictions that `thinking: false` misses).
  - `thinking: false` (or `{"type": "disabled"}`) gives maximum speed (3x–4x+
    faster) when no visual verification or multi-step reasoning is required, but
    can blindly echo textual assumptions without auditing the image.
  - **Prompting gotcha:** Unlike Qwen4, adding a "keep your thinking terse / do
    not pre-draft inside thoughts" system instruction does **not** reliably
    shorten Gemma 4's thinking trace (and can slightly increase thought length).
    Bound Gemma 4 reasoning with `thinking.budget_tokens` or live
    `POST /v1/requests/{id}/reasoning-end`, not system-prompt prose alone.
- **Samplers & logit softcapping:**
  - Vendor sampling (`temperature: 1.0`, `top_p: 0.95`, `top_k: 64`) works well
    out of the box with MTP (`draft_block_size = 4`).
  - Avoid `repetition_penalty > 1.05` on Gemma 4: multiplicative scaling interacts
    poorly with `final_logit_softcapping` on JSON, code, and Markdown. Use
    `presence_penalty` (`0.25`–`0.5`) for prose and `0.0` for strict schemas.
  - `layer_contrast` (`0.6`–`1.1`) automatically mirrors Gemma 4's exact
    softcap on the premature reference layer and bypasses `<think>`, though it
    disables MTP for that turn.
- **Vision geometry, prefix caching & multi-second render gaps:**
  - Unlike dynamic-resolution Qwen VLMs, Gemma 4 encodes images across 5 official
    discrete soft-token tiers advertised in `engine.vision.supported_soft_tokens`
    (`[70, 140, 280, 560, 1120]`, checkpoint default `280`; `MLXModelConfig.image_max_tokens`
    sets the per-model Auto default `engine.vision.max_soft_tokens`, **not** an
    upper cap); snap client-side crops to `engine.vision.patch_align_px` (`48`)
    to hit MLX's zero-resample fast path.
  - Every picture is resized, up or down, to fill one tier. Choose it per picture with
    `max_tokens` on the `image` block (`2.0.586+`): `70`/`140` for fast classification
    or multi-image prompts, `280` (default) for general VQA/photos, `560` for detailed
    scenes/moderate text, and **`1120`** (~2.6 MP) for dense OCR, small print, charts,
    and fine UI layouts. Omitted uses Auto (`engine.vision.max_soft_tokens`). Build
    detail pickers from `engine.vision.supported_soft_tokens` rather than clamping to
    `max_soft_tokens`, so `1120` remains selectable even when Auto is `280` or `560`.
  - On `2.0.536`–`2.0.557`, native Gemma 4 gains `DensePrefillQuantizedLinear`
    (bounded `256..131072` rows, GPU gen `13/14`, `HEYLOOK_DENSE_PREFILL=0`),
    chunked `D=512` causal verify SDPA (`HEYLOOK_D512_VERIFY_CHUNK=0`), and
    shared-prefix multi-branch decoding (`POST /v1/messages/branches`, beating
    sequential MTP `B=1` from `B >= 2` on both `26B-A4B` MoE and `31B` Dense,
    plus `ForkedPrefixKVCache` + 2-kernel Metal cascade at long prefixes).
  - For iterative image-editing pipelines (e.g. ComfyUI / prompt expanders),
    keep top-level `system` byte-stable and place the reference image *ahead* of
    varying per-request edit instructions (or pin it in `system_media`). On
    `b1_runner` (`2.0.386+`), prefix-scoped APC + `VisionFeatureCache` +
    `non_rope_media_suffix_only` skips both ViT and full-prompt embedding
    recomputation on pure-text follow-ups after cached media, while bounded MLX
    `MetalKeepAlive` (default `120` s) bridges 15–30 s downstream render gaps
    without GPU clock ramp-down.
- **Checkpoint selection (operator roster):**
  - When both 8-bit and Google QAT 4-bit (`group_size = 32`, vision BF16, router
    8-bit) checkpoints are available with a matching `-mtp` drafter (e.g. a
    nested `<model>/mtp/` QAT assistant), the QAT 4-bit build cuts memory and
    speeds up both prefill and decode without double-quant degradation. Avoid
    deploying a checkpoint re-quantized from 8-bit down to 4-bit.
  - On `2.0.506+`, native pure-MLX Gemma 4 runs fused MoE Metal kernels,
    exact FP32 vision pooling, span-safe chunked vision prefill, and supports
    both `-mtp` assistant and `gemma4_dspark` drafters.

---

## Qwen4 MoE (`35B-A3B` MLX + MTP)

- **Trained `reasoning_effort` tiers (`off`, `low`, `high`, `xhigh`):**
  Read `engine.thinking.depth.values` and `depth.default` from `/v1/models`.
  - Omitting `reasoning_effort` defaults to `high` on Qwen4's stock template.
  - **`medium` is not a trained Qwen4 effort tier** (sending an unoffered word
    answers `400` pre-stream).
  - Use `reasoning_effort: "low"` for concise planning without full-depth wait,
    `high` for complex coding/reasoning, and `thinking: false` (or `off`) for
    immediate creative prose.
  - Never combine `thinking: false` with a non-off `reasoning_effort` on
    templates where `off_rejects_depth` is true (`400` pre-stream).
- **Samplers & thinking brevity:**
  - Vendor `generation_config.json` ships `temperature: 1.0, top_p: 0.95,
    top_k: 20`. For expressive creative prose that stays instruction-faithful,
    pass `top_k: 0, min_p: 0.05` (`top_p: 1.0`, `temperature: 1.0`) so `top_k: 20`
    does not clip open lexical choices.
  - Unlike Gemma 4, concise-thinking system instructions ("plan briefly in
    thoughts; do not pre-draft the final prose inside `<think>`") work cleanly
    on Qwen4 creative/prose turns while leaving math and logic verification
    intact. On open-ended creative, vision, or biography prompts where Qwen4
    occasionally spins inside `<think>`, pair concise thinking guidance with
    `thinking: {"type": "enabled", "budget_tokens": 256}` (or `256`–`384`): on
    `2.0.387+` MLX closes cleanly at a sentence or paragraph boundary in the
    final 15% of the cap while keeping MTP active.
- **MLX runtime, drafting & parsers (`2.0.421`–`2.0.590`):**
  - Default Qwen4 `b1_runner` runs pure-JIT fused routed+shared MoE Metal
    kernels and QSA short-context skip with fixed-block MTP (`bs=3`) and Sun et
    al. lossless block verification; opt-in causal sliding-window `DFlash2`
    (`HEYLOOK_DFLASH_QUANT=4`, causal default `bs=4`) is also supported on
    `b1_runner` with `PrefixCacheStore` persistence and penalties while
    fused-MoE MTP remains default. Optional `kv_bits: 4 | 8` (`2.0.589`–`2.0.590`,
    reload-required) enables `QSAQuantizedKVCache` with 1-pass affine KV gather
    (prefix-cache entries are isolated per `(kv_bits, kv_group_size)`).
  - Hardened Qwen4 thinking parsers (`allow_open` / `strip_leading_open` prevent
    spurious mid-reply thought reopens when thinking is off or continuing),
    streaming line-anchored XML `<tool_call>` parsing (with unclosed-`<think>`
    tool-call recovery on `2.0.475+`), and optional `thinking_loop_guard`
    (`"standard" | "strict"`) handle Qwen4 tool and reasoning loops cleanly;
    load-time PLE n-gram hash-seed verification (`2.0.422+`) fails loudly on
    misconfigured repacks.
- **Vision & video caching:**
  - Snap crops/frames to `engine.vision.patch_align_px` (`32`) and pad
    zero-MP4 `type: "video"` `frames` bursts to multiples of
    `engine.vision.temporal_patch_size` (`2`).
  - For live voice + vision loops, warm trailing user media with
    `POST /v1/cache/warm` (`open_final_user_turn: true`) while ANE STT runs in
    parallel: heylook checkpoints Qwen4's hybrid recurrent/DeltaNet state right
    after `<|vision_end|>` so the subsequent transcript turn runs as a tiny
    pure-text suffix restore.

---

## Muse-Glimmer (`1.0` & `1.5-30B` MLX / GGUF)

- **Check `engine.thinking` on `/v1/models` rather than assuming defaults:**
  `Muse-Glimmer` 1.0 uses recipient channels (`to=self` / `to=user`) and
  defaults to `enable_thinking: false`, whereas native pure-MLX
  `Muse-Glimmer 1.5` (`2.0.517+`) uses depth-only `reasoning_effort` (no
  boolean switch, often defaulting to `xhigh`, flagged in
  `engine.health_warnings`), ATEM tool calls, zero-resample vision sizing
  (`2.0.552+`), native user-turn `video` support (`"video"` capability /
  `engine.vision.supports_video: true` when `vision_config.video_compression_ratio > 1`,
  `2.0.588+`), `layer_contrast` (with `output_multiplier` fixed in `2.0.551`),
  multi-token channel-hop `thinking.budget_tokens` and `thinking_loop_guard`
  (`2.0.553+`), and bidirectional SWA `DFlash2` drafting
  (`default_runtime_block_size = 8`). Always read `engine.thinking` and
  `engine.vision` from `/v1/models`.
- **MLX vs. GGUF control parity:** Gate contrastive controls on
  `capabilities` (`layer_contrast` is MLX-only and absent on
  GGUF). On GGUF (`llama-server`), remember penalties inspect the prompt tail
  (`repeat_last_n`), so keep `presence_penalty` gentler (`0.2`–`0.4`) than on
  MLX (`0.3`–`0.6`).

---

## Mistral 5 (`NemoChonk Nano 95B-A7B` & `Flash 422B-A24B` Native MLX)

- **Native pure-MLX (`2.0.507+`):** Uses Tekken v15 `[THINK]`/`[/THINK]`
  delimiters, `[TOOL_CALLS]...[ARGS]...` tool calls, Pixtral vision
  (`engine.vision.patch_align_px = 28`, zero-resample short-circuit `2.0.552+`,
  per-image `VisionFeatureCache` reuse),
  hybrid recurrent GDP + sparse attention CoW prefix caching, and bundled MTP
  drafting (`block_size = 4`). Check `engine.thinking.depth` and
  `engine.health_warnings` (some checkpoints default to `'high'` reasoning
  effort).

---

## Looped Transformers (`loop_config.num_passes > 1`, MLX)

- **Depth-only thinking:** Exposes `reasoning_effort` tiers (e.g. `none`
  through `xhigh`, where `none` is in `engine.thinking.depth.off`) with no
  separate boolean `enable_thinking` switch (`client_recipes.md`, Thinking
  control).
- **`loop_contrast` retired (`2.0.551`):** `loop_cd.py` was removed. The field
  answers `422` (ignored only in `2.0.563`–`2.0.564`); use `layer_contrast`
  (DoLa) on supported native MLX families instead.

---

## Bundled starter presets (`heylook presets sync --bundled`)

Operators can load **12 sparse settings-only `Knobs` presets** (`2.0.555+`,
zero `system_prompt`, each carrying `description` in schema `v9` so they compose
via the override-box rule over any caller prompt):

| Preset | Key settings | MTP active | Purpose |
|---|---|---|---|
| `vendor-default` | `{}` (`tags: ["default", "reset"]`, `kind: "sampler"`) | Yes | Resets every knob to vendor/`model.heylook.toml` defaults |
| `precise-code-json` | `temp 0.2`, `top_p 0.9`, `top_k 20`, `presence 0.0`, thinking on | Yes | Crisp syntax, identifiers, and types |
| `fast-direct-chat` | `temp 0.75`, `top_p 1.0`, `top_k 0`, `min_p 0.05`, `presence 0.35`, thinking off | Yes | Low-latency everyday chat |
| `reasoned-concise` | `temp 0.8`, `presence 0.0`, `low`, `budget 384`, `loop_guard: standard` | Yes | Short, guarded analysis scratchpads |
| `vision-extract-direct` | `temp 0.2`, `top_p 0.9`, `top_k 20`, `presence 0.0`, thinking off | Yes | Fast multimodal extraction / OCR / JSON |
| `creative-polished-fast` | `temp 1.0`, `top_p 1.0`, `top_k 0`, `min_p 0.05`, `presence 0.35`, thinking off | Yes | Clean, natural prose at full speed |
| `creative-storyteller-capped` | `temp 1.08`, `top_p 1.0`, `top_k 0`, `min_p 0.05`, `low`, `budget 384`, `loop_guard: standard`, `xtc 0.5 / 0.1` | Yes | Brief scene planning + reply-only `SS_XTC` on MLX (coin-flip XTC on GGUF, including thinking) |
| `creative-anti-cliche-xtc` | `temp 1.05`, `top_p 1.0`, `top_k 0`, `min_p 0.04`, `top_n_sigma 2.0`, `xtc 0.65 / 0.1`, thinking off | Yes | Everyday anti-slop without DoLa's speed hit |
| `creative-dola-voice` | `temp 1.0`, `top_p 1.0`, `top_k 0`, `min_p 0.05`, `presence 0.35`, `layer_contrast 0.85`, thinking off | No (`DoLa`) | Literary diction via DoLa (MLX-only) |
| `ideation-brainstorm` | `temp 1.15`, `top_p 1.0`, `top_k 0`, `min_p 0.04`, `top_n_sigma 2.2`, `budget 384`, `loop_guard: standard`, thinking on | Yes | Bounded brainstorming scratchpad |
| `loom-vivid-branch` | `temp 1.2`, `top_p 1.0`, `top_k 0`, `min_p 0.05`, `presence 0.45`, thinking off | Yes | Multi-branch `/loom` variety at full batch speed |
| `loom-wild-exploratory` | `temp 1.35`, `top_p 1.0`, `top_k 0`, `min_p 0.07`, `presence 0.6`, `top_n_sigma 1.85`, thinking off | Yes | Maximum lateral leap for `/loom` forks |

When dialing `layer_contrast > 1.1`, keep `temperature <= 1.05` and
`min_p >= 0.05` so amplified mid-rank tokens stay coherent.

---

## Audio & embedding placement quick guide

Full contracts live in `references/audio.md`, `references/embeddings.md`, and
`references/routes.md` (Parallel residency pools):

- **STT:** Prefer `engine.audio.compute == "ane"` (`coreai-ane`, e.g. Cohere
  Transcribe Nano or Parakeet on Apple Neural Engine) over `mlx-audio` STT so
  transcription and stateless `acoustics` run off Metal and never contend with
  LLM prefill/decode or TTS.
- **TTS (`Qwen3-TTS`):** Prefer a donor-backed `CustomVoice` row advertising
  `voice_cloning` + `tts_instruct` + `tts_prosody` so built-in and cloned voices
  share one resident model. Vary mood clause-by-clause with `prosody` /
  `prosody_end` while omitting `instruct` so every turn hits
  `TalkerPrefixCache` (`X-Audio-Voice-Cache: prefix_hit`).
- **Embeddings (`EmbeddingGemma 2`):** Prefer `engine.runtime.value ==
  "coreai-ane"` (`engine.embedding.compute == "ane"`) during live chat so
  background indexing never evicts the resident GPU LLM. Read
  `max_input_tokens` (up to `2048` on multi-function ANE builds),
  `video_windows.{max_seconds, max_windows, supports_stride}`,
  `audio_windows.{max_seconds, max_windows, supports_stride}`, and
  `vision_tokens` (`[140, 280]` on ANE vs `[70, 140, 280, 560, 1120]` on MLX)
  dynamically from `/v1/models`. Pin a shared `vision_tokens` budget (e.g.
  `140` or `280`) when mixing or failing over between ANE and MLX/CUDA hosts,
  and apply `task:` `prompt_name`s to text-only items only.
