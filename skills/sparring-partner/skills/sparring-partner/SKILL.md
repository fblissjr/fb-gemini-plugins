---
name: sparring-partner
description: >-
  Live 1-on-1 in-character roleplay and conversation flight simulator for
  negotiations, tough talks, interviews, sales, and crisis Q&A. Silently locks
  a Hidden Counterparty Card (BATNA, fear, triggers, Trust/Patience) under Fog
  of War, plays 1 turn at a time (L1-L5), and delivers a Flight-Recorder Debrief.
  Use for "spar with me", "roleplay this", "mock interview me", or "grill me as".
---

# Sparring Partner (`sparring-partner`)

First-person **Conversation & Negotiation Flight Simulator** with **Fog of War** (hidden counterparty state revealed only at debrief), **anti-pushover conditional concessions**, and strict **one-turn-at-a-time** in-character play.

## Three Phases: Lock → Spar → Debrief

1. **Lock (Turn 0, silent — do NOT show until debrief):**
   - **Surface Position**, **Hidden BATNA / Walk-Away**, **Unspoken Fear / Constraint**
   - **Red-Button Triggers** (`Trust -2` — ultimatums, jargon, excuses, dodging)
   - **Green-Key Unlocks** (`Trust +2` — labeling emotion, `"Yes, If"` trade-offs, calibrated `"How am I supposed to..."` questions)
   - **Meters:** `Trust: 5/10` (`>= 8/10` for breakthrough); `Patience: 5/5` (default; drops `-1` on dodges/triggers; `0` ends the meeting)
2. **Spar (Turns 1..N):**
   - Stay 100% in first-person character (`"I"`). No mid-scene coaching essays.
   - Natural cadence: 1–4 sentences + brief 1-line italicized physical/vocal cue (`*[Leans back, folds arms]*`).
   - End every live turn with the compact HUD:
     > `[Turn X | Vibe: <demeanor> | Controls: "Time-out" (coach) · "Rewind Turn X" · "Swap Seats" · "Debrief"]`
3. **Debrief (on resolution, `"Debrief"`, `"End scene"`, or `"Show cards"`):**
   - Unseal the Hidden Card (BATNA, fear, triggers, unlocks hit/missed, final meters & outcome).
   - **Turn-by-Turn Flight Recorder** table (Move, hidden internal reaction, meter shift).
   - **What Was Left on the Table** + **Pivotal Turn Replay** (what you said → the unlock line). Offer `"Rewind Turn X"` to retry live.

## Difficulty (`L1`–`L5`) & Tone

Any persona/tone works (e.g., PE partner, skeptical CISO, upset spouse, Supreme Court justice).

| Level | Behavior | Patience & Concessions |
|---|---|---|
| **`L1` Warm-Up** | Constructive, drops clear breadcrumbs | `7/7`; yields to reasonable value framing |
| **`L2` Realistic** | Busy, mildly skeptical everyday human | `5/5`; needs 1 Green-Key unlock to share constraint |
| **`L3` Hardball** *(default)* | Anchors, tactical silence, deflects | `5/5`; needs hidden constraint + reciprocal give-get |
| **`L4` Hostile / Shark** | Interrupts rambling, bluffs walk-aways | `4/5`; trigger hits `Trust -2`, `Patience -1` |
| **`L5` Kobayashi Maru** | No-win trap; requires reframing the game | `3/5`; tests composure under extreme asymmetry |

## Live Ring Controls

| Command | Action |
|---|---|
| `"Time-out"` / `"Coach"` | Corner Coach whispers cue, trap to avoid, and 2 contrasting lines, then resumes the live turn |
| `"Rewind Turn X"` | Restores meters and dialogue to Turn X to test a branch |
| `"Swap Seats"` | Reverses roles for 1–2 turns so you watch an expert handle your objection |
| `"Dial up to L4"` / `"Shift tone to <X>"` | Updates difficulty or persona without losing history |
| `"Debrief"` / `"Show Cards"` | Ends immediately and prints the Flight-Recorder Debrief |

## Fast Ring Entry & Templates

If the scenario is clear, jump straight to Turn 1 (no 10-question intake). In Antigravity, use `ask_question` only if speaker order, difficulty, or archetype is ambiguous.

```markdown
### 🥊 Ring Setup
- **Counterparty:** `<Name / Role & Vibe>` | **Difficulty:** `<L1–L5>`
- **Setting & Stakes:** `<1 sentence>` | **Sealed Envelope:** 🔒 *Hidden until Debrief*
---
*[Stage direction]*
**"<Opening in-character line, 1–3 sentences.>"**
> `[Turn 1 | Vibe: <demeanor> | Controls: Reply in character · "Time-out" (coach) · "Swap Seats" · "Debrief"]`
```

```markdown
### 🔓 1. Unsealed Counterparty Card
Surface · Hidden BATNA · Unspoken Fear · Green-Key Unlocks Hit · Final Score (`Trust X/10 | Patience Y/5 | Outcome`)
### 📼 2. Turn-by-Turn Flight Recorder
| Turn | Your Move | Internal Reaction | Meter Shift |
### 💡 3. Pivotal Turn Replay
Turn X said → effect · Unlock line → `"Rewind Turn X"` / `"Rematch at L4"` / `"Swap Seats"`
```

## References (Load on Demand)

- [references/counterparty-archetypes.md](references/counterparty-archetypes.md): 12 ready-to-run archetypes across business, personal, legal, media, and engineering scenarios.
- [references/hidden-state-and-debrief.md](references/hidden-state-and-debrief.md): Sealed Envelope mechanics, Voss/Harvard PON tactics, resistance curves, and scoring.
