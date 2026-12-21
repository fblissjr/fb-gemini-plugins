---
name: omni-flash-prompting
description: >-
  Craft, choreograph, refactor, and lint prompts and storyboards for Gemini Omni
  1.2 Flash (gemini-omni-1.2-flash) on the Interactions API (3s-15s video, 6
  image + 3 video refs, Minimal Delta + Anchor edits, extensions, 720p-to-4K
  loop). Use for "omni 1.2 flash", "omni flash prompt", "15-second video
  prompt", or video edit/reference prompts.
---

# Gemini Omni 1.2 Flash Prompting (`omni-flash-prompting`)

Builds role-tagged prompts, multi-turn storyboards, and Interactions API payloads for **`gemini-omni-1.2-flash`**.
- **Specs:** `3s–15s` (`1s` steps), `24 FPS`, `16:9`/`9:16`, `360p`/`720p` (default, `$0.07/s` drafts)/`1080p`/`4k` (SynthID watermarked). Use `delivery="uri"` for `>4 MB` outputs (`1080p`, `4k`, `15s`).
- **Unsupported API knobs:** No `system_instruction`, `temperature`, `top_p`, `stop_sequences`, or `negative_prompt` — inline all rules and negatives at the end of the prompt.

`<plugin-root>` is `<HOME>/.gemini/config/plugins/omni-flash-prompting` (installed) or `skills/omni-flash-prompting` (repo checkout). Helper CLI: `<plugin-root>/skills/omni-flash-prompting/scripts/omni_prompt.py`.

## Core Polarity: Generate vs. Edit

- **Generate (`generate`):** Rich 6-layer spec (Omni cuts shots autonomously unless locked).
- **Edit (`edit` / `multiturn`):** **Minimal Delta + Anchor only** — never re-describe the whole scene or the model regenerates and drifts. State the targeted change, then `"Keep everything else the same."` (or `"Keep [A, B, C] identical to the source video, only change [D]."`).

## Five Modes

| Mode | Use When | Reference |
|---|---|---|
| **`generate`** | New `3s–15s` clip from text, keyframes, or up to 6 image + 3 video refs | [`references/prompt-architecture-and-tags.md`](references/prompt-architecture-and-tags.md) |
| **`edit`** | Modifying `<=10s` clip (style, add/remove, relight, swap background/text) | [`references/editing-extension-and-multiturn.md`](references/editing-extension-and-multiturn.md) |
| **`extend`** | Appending `3s–10s` (final `10s` context, up to `30s–40s` total) | [`references/editing-extension-and-multiturn.md`](references/editing-extension-and-multiturn.md) |
| **`multiturn`** | `720p` draft (`store=true`) -> single-axis edits -> `1080p`/`4k` URI upscale | [`references/domain-prompt-playbooks.md`](references/domain-prompt-playbooks.md) |
| **`lint`** | Auditing/compiling prompt & config for 12 failure modes via `omni_prompt.py` | [`references/prompt-architecture-and-tags.md`](references/prompt-architecture-and-tags.md) |

## Mode 1: `generate` — 6-Layer Spec

1. **Shot & Continuity Lock:** Open with `"Continuous, unbroken [camera] shot in a single scene. No scene cuts."` or declare cut rhythm upfront.
2. **Subject & Micro-Detail:** Specific materials, wardrobe, and textures; add `"Consider micro-detail, expression, and timing..."` when dense realism matters.
3. **Action, Physics & Timecodes (`[0-15s]`):** Anchor `10s–15s` pacing with `[0-5s] ... [5-10s] ... [10-15s] ...` or natural cues (`"After 4 seconds..."`).
4. **Camera & Framing:** Aspect ratio (`16:9`/`9:16`), lens/shot size, continuous trajectory (FPV, dolly, orbit).
5. **Lighting, Setting & `"Quoted"` Text:** Put every on-screen/sign word in **exact double quotes**.
6. **Audio & Inline Negatives:** Direct soundscape/music explicitly; place negatives last (`"No dialogue. No scene cuts. No extra sound effects."`).

## Media Role Tagging

- **`<FIRST_FRAME>` / `<LAST_FRAME>`:** `<LAST_FRAME>` requires `<FIRST_FRAME>`; identical image in both makes a seamless loop.
- **`<IMAGE_REF_0>..<IMAGE_REF_5>`:** Up to 6 images (up to 3 per character for 2 characters).
- **`<VIDEO_REF_0>..<VIDEO_REF_2>`:** Up to 3 clips (`~3s` ideal; reference audio ignored).
- **Combined prefix (`@Image1`/`@Video1` are 1-indexed; `<*_REF_0>` are 0-indexed):** Always append explicit role guardrails at the end:
  ```text
  [# Sources <FIRST_FRAME>@Image1] [# References <IMAGE_REF_0>@Image2 <VIDEO_REF_0>@Video1]
  Continuous tracking shot of <IMAGE_REF_0> moving with the stride of <VIDEO_REF_0>.
  Use Image1 as the starting frame. Use Image2 as a reference; do not use it as an initial frame. Use Video1 as a reference; do not use it as a source for editing.
  ```

## Mode 2–4 Hard Rules

- **Edit Audio Gate:** Input audio is preserved/adapted by default. To regenerate a brand-new soundtrack, strip audio **before** upload: `ffmpeg -i input.mp4 -c:v copy -an input_silent.mp4`.
- **Extend + Refs:** Setting `task="extend"` **blocks** `<IMAGE_REF_N>`/`<VIDEO_REF_N>`. **Omit `task`** and trigger via prompt (`"Extend this video."`). Timecodes reset to `0s` at the extension boundary.
- **Spoken Dialogue Extension:** Cannot extend spoken dialogue from an *uploaded* video — generate the base clip in Omni Flash and extend via `previous_interaction_id`.
- **Draft-to-Upscale Loop:** Turn 1 at `720p` with `store=true` -> Turns 2..N single-axis Minimal Delta edits via `previous_interaction_id` -> Final render at `1080p`/`4k` with `delivery="uri"`.

## CLI Helper (`scripts/omni_prompt.py`)

```bash
OMNI_PY="<plugin-root>/skills/omni-flash-prompting/scripts/omni_prompt.py"
python3 "$OMNI_PY" lint --mode edit --prompt "..." --has-source-audio
python3 "$OMNI_PY" compile --mode generate --duration 15 --aspect-ratio 16:9 --resolution 720p \
  --single-shot --first-frame opening.jpg --image-refs a.png,b.png --video-refs move.mp4 \
  --beats '0-5:...|5-10:...|10-15:...' --audio "..." --negatives "dialogue,scene cuts"
python3 "$OMNI_PY" cost --duration 15 --draft-turns 3 --final-resolution 4k
python3 "$OMNI_PY" --self-test
```

## Constraints Checklist

- **Regional upload block:** Uploading existing videos for edit/extend is unavailable in EEA, Switzerland, UK, and certain US states (returns `total_output_tokens: 0`). Generating new clips and editing via `previous_interaction_id` work normally.
- **Safety:** Uploads/edits of minors (EEA/CH/UK) or recognizable public figures are blocked. No standalone audio refs or YouTube URLs.
- **Limits:** Max 6 reference images + 3 reference videos (`~3s` each); SynthID watermark on all outputs.
