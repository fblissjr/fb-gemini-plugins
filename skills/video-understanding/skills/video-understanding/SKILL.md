---
name: video-understanding
description: >-
  Media QA and grounding router with a Native-First Gate in Antigravity: uses
  read_file (.1fps companions, <100 MB clips, stills) and local
  scripts/gemini_media.py (encode-1fps, crop) at $0 first, escalating to
  gemini-api only for >100 MB clips, slicing, agentic video, box_2d/masks, or
  multi-speaker transcription. Use for video frame QA, crops, boxes, or long video.
---

# Video, Image & Audio Understanding Router

Routes media QA, grounding, and perception across native `read_file`, local Python helpers (`scripts/gemini_media.py`), and `gemini-api`. `<plugin-root>` is `<HOME>/.gemini/config/plugins/video-understanding` (installed) or `skills/video-understanding` (repo checkout).

## Rule 0 — Native-First Gate (`$0` API Spend First)

Never call `gemini-api` or upload local media for tasks `agy` performs natively:
1. **Every-frame video QA (`<100 MB`):** Raw `read_file` samples at `1 fps` (`t ≈ N + 0.5s`, skipping 23/24 frames). Generate frame-held companions (`-r 1`, muted, `<80 MB` parts) and call `read_file` on them for deterministic `1:1` frame alignment (`00:00` → `first`, `00:01` → `first+1`):
   ```bash
   python3 "<plugin-root>/skills/video-understanding/scripts/gemini_media.py" encode-1fps path/to/clip.mp4 [--first F --last L] [--burn-frame-numbers]
   ```
   `gemini_media.py` refuses uploading any `<100 MB` `.mp4` that has a `.1fps.*.mp4` sibling unless `--force-api` is passed.
2. **Audio, vocal sync, real-time cadence (`<100 MB`):** Call `read_file` directly on the native-FPS `.mp4` / audio clip.
3. **Stills, contact sheets, dense grids:** Call `read_file` directly; crop small tiles or run pixel math locally via `gemini_media.py crop <image> --box x1,y1,x2,y2 --out /tmp/crop.png` + `read_file`.
4. **Boxes / masks:** Inspect existing local `.json` / `.npz` detector outputs before any remote call.
5. **Privacy gate:** Never upload private/sensitive user media to `gemini-api` without asking the user and naming what leaves the machine.

## Routing Matrix

| Path | `agy` Native? | Escalate to `gemini-api` Only When | Subcommand & Reference |
|---|---|---|---|
| **1. Local `encode-1fps` / `crop` + `read_file`** | **YES** | Never when Path 1 suffices | `encode-1fps`, `crop` + `read_file` |
| **2A. Static High-FPS & Slicing** | No (`>100 MB` or no `.1fps.mp4`) | Slicing `[first..last]` on uploaded `>100 MB` masters or remote `files/<id>` | `slice` · [`references/video_static_and_slicing.md`](references/video_static_and_slicing.md) |
| **2B. Agentic Video (`"processing": "agentic"`)** | No | Long single-canvas videos (`>5–10 min` or `>100 MB`). **BANNED on multi-panel/stacked strips.** | `agentic-video` · [`references/video_agentic.md`](references/video_agentic.md) |
| **3A. `0..1000` `box_2d` & Polygon `mask`** | No | Zero-VRAM grounding when no local detector exists/hits | `boxes` · [`references/image_boxes_and_masks.md`](references/image_boxes_and_masks.md) |
| **3B. Agentic Image Zoom (`code_execution`)** | YES (via local `crop`) | Only if remote `code_execution` + `"resolution": "ultra_high"` is explicitly needed | `zoom` · [`references/image_agentic_zoom.md`](references/image_agentic_zoom.md) |
| **4. Speaker & Frame-Span Transcription** | YES (`<100 MB`) | Only on `>100 MB` videos or frame-aligned `--visual-speakers` attribution | `transcribe-spans` · [`references/audio_and_transcription.md`](references/audio_and_transcription.md) |

## `gemini-api` Rules (When Escalation Is Permitted)

- **Model flag:** Omit `"model"` from `--body` JSON; pass `-m "${GEMINI_VIDEO_MODEL:-gemini-3.8-flash}"` on CLI.
- **Auth:** Managed by `gemini-api configure` / `gemini-api auth login` (checked via `gemini-api whoami`) or `GEMINI_API_KEY`. Never inspect secret files or inline keys. If unset, stop and ask the user to run `gemini-api configure`.
- **Cleanup:** Files `~<12 MB` can be sent inline; delete uploaded `files/<id>` objects immediately after use (`gemini-api files delete "$FILE_ID"`, otherwise they persist 48h against the 20 GB quota).
