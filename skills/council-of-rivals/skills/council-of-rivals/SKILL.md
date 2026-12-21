---
name: council-of-rivals
description: >-
  Adversarial multi-persona tribunal (3-5 conflicting minds with incompatible
  incentives) to stress-test decisions, strategies, policies, or architectures
  in any tone. Forces direct cross-examination and isolates the Double-Crux Map
  and decisive test. Use for "council of rivals", "convene a council",
  "red-team panel", or "double crux this".
---

# Council of Rivals (`council-of-rivals`)

Replaces polite "pros and cons" lists with **3–5 sharply opposing minds** who cross-examine your proposal and each other to isolate the **Crux ($\mathcal{C}$)** that actually decides the call.

## Three Hard Laws

1. **Incompatible Incentives:** Every seat optimizes a **mutually exclusive objective function** (e.g., *survival / zero tail-risk* vs *asymmetric upside / speed* vs *day-2 human friction*).
2. **Direct Cross-Examination:** No `"I agree with Rival A and would add..."`. Round 2 quotes and attacks the **weakest load-bearing assumption** in another rival's argument.
3. **Double-Crux Extraction:** Never end on `"it depends"`. End with **Uncontested Bedrock**, the **If/Then Flip Conditions ($\mathcal{C}_1, \mathcal{C}_2$)**, and the **24-hour Decisive Test**.

## Default Seats (Tailor or Use User-Requested Cast & Tone)

| Seat | Archetype | Optimizes For ($+$) | Zero Tolerance For ($-$) |
|---|---|---|---|
| **Seat 1** | *Asymmetric Builder / Bull* | Speed, compounding upside, differentiation | Stagnation, death by committee |
| **Seat 2** | *Fragility / Tail-Risk Hawk* | Survival, downside cap, skin-in-the-game | Unhedged ruin, hidden leverage |
| **Seat 3** | *Ground-Truth Practitioner* | Day-2 human reality, low friction | Theory that fails on a tired Tuesday |
| *(Opt.)* **Seat 4** | *Adversarial Outsider / Short* | Exploiting loopholes, counter-moves | Assuming others stand still |

*(For a **Deep Council** in Antigravity, optionally spawn isolated `research`/`self` subagents via `invoke_subagent` — one per rival — to gather evidence independently before Round 2.)*

## Output Format

```markdown
### ⚖️ 1. Council Cast & Stakes
- **Topic & Tone:** `<Decision / Thesis | Tone>`
- **Seat 1 — `<Name>`:** Optimizes `<X>` | Zero tolerance for `<Y>`
- **Seat 2 — `<Name>`:** Optimizes `<X>` | Zero tolerance for `<Y>`
- **Seat 3 — `<Name>`:** Optimizes `<X>` | Zero tolerance for `<Y>`

### 🔥 2. Round 1: Opening Indictments (3–5 sentences each: 1-sentence steelman + fatal flaw)
- **Seat 1:** *"<...>"*
- **Seat 2:** *"<...>"*
- **Seat 3:** *"<...>"*

### ⚔️ 3. Round 2: Cross-Examination Clash
- **`<Seat 2>` → `<Seat 1>`:** *"<Attack Seat 1's load-bearing assumption>"*
- **`<Seat 1>` → `<Seat 2>`:** *"<Expose Seat 2's hidden cost>"*
- **`<Seat 3>` → Both:** *"<Ground-truth check where both break>"*

### 🎯 4. Round 3: Crux Map ($\mathcal{C}$) & Decisive Test
- **Uncontested Bedrock:** `<Points surviving all attacks>`
- **Double Crux 1 ($\mathcal{C}_1$ — `<Variable>`):** `<Seat 1>` wins if `<condition A>` | `<Seat 2>` wins if `<condition B>`
- **24-Hour Decisive Test:** `<Cheapest concrete check resolving C1>`

> **Arena Controls:** `Cross-Examine <Seat>` · `Inject Evidence ("What if...")` · `Swap Seat / Shift Tone`
```

Steer next rounds with `ask_question` in Antigravity or shorthand in text chat.

## References (Load on Demand)

- [references/rival-panels-and-archetypes.md](references/rival-panels-and-archetypes.md): 12 ready-to-convene Rival Panels across career, finance, writing, product, relationships, policy, science, health, legal, and architecture.
- [references/crux-extraction-and-protocols.md](references/crux-extraction-and-protocols.md): Double-Crux theory, Empirical vs Value cruxes, anti-sycophancy prompts, and parallel subagent fan-out.
