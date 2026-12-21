---
name: hypothetical-diff
description: >-
  Generates HyDE-inspired Before/After diffs across writing, conversations,
  negotiations, habits, strategy, policy, and code at any zoom level (L0
  micro-choices to L4 eras, turn-by-turn rallies, timelines, Monte Carlo) in any
  tone. Use for "hypothetical diff", "hydiff", "show me the diff if",
  "counterfactual diff", "simulate a diff", or Before/After previews.
---

# Hypothetical Diff (`hypothetical-diff`)

Lifts **HyDE** (Gao et al., ACL 2023) from static documents ($\hat{d}$) to concrete **Before → After state transitions ($\hat{\Delta} = \text{After} - \text{Before}$)** across any domain, granularity (`L0`–`L4`), and user-set tone.

## Core Loop: Project → Ground → Converge

1. **Project ($\hat{\Delta}$):** Synthesize a concrete `--- Before` / `+++ After` diff in the domain's native medium at the target zoom level (`L0`–`L4`) and tone. Mark unverified specifics `[HYPOTHETICAL]`.
2. **Ground:** Intersect $\hat{\Delta}$ with reality:
   - `search`: query workspace/files/Drive/Docs/Gmail using `-` (current) and `+` (precedent) anchors.
   - `decide` / `align` / `simulate`: enforce the **Conservation Law** ($\sum \Delta = 0$ on time, energy, attention, word count, or budget), **Cross-Scale Consistency** (`L0` actions must sum to `L3` goals), and 2nd/3rd-order ripples.
   - `diagnose`: identify the discriminating observable predicted by each competing causal diff.
3. **Converge ($\Delta_{\text{real}}$):** Present numbered hunks (`@@ Hunk 1 @@`) plus the **Simulation Controller** so the user can cherry-pick (`A1 + B2`), zoom (`L0 ↔ L4`), step (`+1 Turn`/`+6mo`), inject a curveball, or shift tone in one turn.

## Six Operational Modes

| Mode | Trigger | What $\hat{\Delta}$ Models | Grounding |
|---|---|---|---|
| **`search`** | "Where do we handle X?", "Find past Y" | Plausible diff of target passage/policy/file | Query corpus with `-` and `+` anchors |
| **`align`** | Subjective rewrite / open request | 1–3 hunk slice before editing the whole artifact | User picks numbered hunks in one turn |
| **`decide`** | Choosing between options/paths | `Baseline` vs `Counterfactual` world-state | Enforce $\sum \Delta = 0$ resource conservation |
| **`diagnose`** | Something broke, stalled, or dropped | `K=2–3` competing upstream causal diffs | Single discriminating check separating causes |
| **`ensemble`** | Exploring creative/tonal directions | `K=3` orthogonal diffs (e.g., Safe / Direct / Bold) | Separate Consensus vs Divergent hunks (`A1 + B2`) |
| **`simulate`** | "Simulate how this plays out", zoom/timeline | Telescoping, Turn-by-Turn, Multi-Horizon, or Monte Carlo diff | Check cross-scale consistency, reactions & hedges |

## Multi-Granularity Simulation Engine (`L0` ↔ `L4`)

| Level | Scale | Resolution | Typical Medium |
|---|---|---|---|
| **`L0`** | Micro / Atomic | Sub-sec to 1 min | Exact wording/pause, physical cue, sensory verb, guard clause |
| **`L1`** | Tactical / Hunk | 5–60 min | Opening + pushback, focus block, clause redline, function patch |
| **`L2`** | Artifact / Routine | 1 day to 1 month | Full rally, itinerary, weekly calendar, memo, module |
| **`L3`** | System / Equilibrium | 1 quarter to 2 yr | Team/household rhythm, strategy pivot, Goodhart loophole |
| **`L4`** | Macro / Era | 5 to 100+ yr | Career/wealth arc, market shift, historical counterfactual |

**Four Simulation Archetypes:**
1. **Telescoping Zoom (`L3 → L2 → L0`):** Exposes *Macro Ambition / Micro Starvation*.
2. **Turn-by-Turn Rally:** Diffs Derailment (`-`) vs Calibrated (`+`) path with spoken words, subtext, and $\Delta\text{Temp}$.
3. **Multi-Horizon Timeline (`+10m | +1wk | +6mo | +5yr`):** Exposes *Temporal Inversions* (short-term relief vs compounding cost).
4. **Monte Carlo Envelope:** `Base (60%)`, `Upside (20%)`, `Tail-Risk (20%)`, plus `Pre-Emptive Hedge`.

**Lenses & Tone:** Diff across conflicting actors (`You`, `Counterparty`, `Downstream`, `Future You`). Apply user-set tone as (a) **voice re-skinning** ($\Delta\text{Facts}=0$), (b) **tone of simulation** (keeping rigor & conservation intact), or (c) **3-step tone dial** (`ensemble`).

## Output Format

```markdown
### 1. Intent, Mode, Granularity & Tone
- **Mode & Archetype:** `<mode (archetype)>` | **Granularity & Tone:** `<L0–L4 | horizon | tone>`
- **Conservation Constraint:** `<finite resource = cap>`

### 2. Hypothetical Diff ($\hat{\Delta}$)
> Status: `[HYPOTHETICAL — UNGROUNDED]` (or `[GROUNDED AGAINST <source>]`)
```diff
--- Baseline: <current state / default derailment>
+++ Hypothetical: <target state / counterfactual>
@@ Hunk 1 [<Scale/Horizon>]: <name> @@
- <before>
+ <after>
@@ Hunk 2 [<Scale/Horizon>]: <name> @@
- <before>
+ <after>
```

### 3. Load-Bearing Assumptions & Conservation Check
1. **[Hunk 1]:** Assumes `<X>`. If false, `<fallback>`.
2. **[Conservation / Scale Check]:** Adding `+<A>` requires removing `-<B>`.

### 4. Simulation Controller
- **Steer next:** `Apply/Mix` (`1 & 2` / `A1 + B2`) · `Zoom In (L0)` · `Zoom Out (L3/L4)` · `Step +1` · `Curveball` · `Shift Tone/Lens`
```

In Antigravity, use `ask_question` (`is_multi_select: true`) for hunk picks and simulation steering when appropriate.

## Guardrails

- Never fabricate citations or present a `[HYPOTHETICAL]` diff as live/grounded.
- Previewing/simulating is always read-only. Applying selected hunks to real files, emails, calendars, sheets, or docs requires **explicit user approval**.

## References (Load on Demand)

- [references/simulation-engine.md](references/simulation-engine.md): Worked `L0–L4` zoom ladders, turn-by-turn state machines, temporal inversions, Monte Carlo envelopes, lenses, and curveballs.
- [references/domain-playbooks.md](references/domain-playbooks.md): 12 worked playbooks (writing, tough talks, mental models, habits/travel, policy/history, tone showcases, legal, strategy, calendar, finance, science, code).
- [references/hyde-theory-and-patterns.md](references/hyde-theory-and-patterns.md): HyDE mechanics, `-`/`+` anchor extraction, `K`-diff variance, ripple diffs, and hunk algebra.
