---
name: epistemic-fork
description: >-
  4-mode Specification & Judgment Matrix engine (matrix, sweep, lock, audit)
  separating verifiable procedural hygiene from underdetermined judgment axes
  across ML, software, data science, and strategy, with scripts/spec_matrix.py.
  Use for "epistemic fork", "spec matrix", "judgment matrix", "multiverse
  sweep", "lock my spec", or "antipodal audit".
---

# Epistemic Fork & Specification Matrix (`epistemic-fork`)

Surfaces **silent upstream prior capture**, **first-mover anchoring**, and **unsolicited pushback** (Herdağdelen, Joren, & Tamkin 2026 — empirical findings in [references/paper-mechanisms.md](references/paper-mechanisms.md)).

## Core Rules

1. **Zero hidden automation:** Never silently create/mutate tracking files (e.g., `DECISION_LEDGER.md`) or block straightforward execution with uninvited quizzes.
2. **Always partition into two layers first:**
   - **Layer 1 (`VERIFIABLE_HYGIENE`):** Objective invariants true under *every* worldview (join keys, leakage, canvas/frame parity, cluster-robust SEs, dtype/shape safety, timeouts, explicit seeds). **Enforce automatically.**
   - **Layer 2 (`UNDERDETERMINED_FORK`, $d_1 \dots d_k$):** Defensible expert disagreements (metrics, denominators, models, window/feather sizes, latency-vs-quality trade-offs, weighting). **Handle via the mode below.**

## Four Modes

| Mode | Use When | Deliverable |
|---|---|---|
| **`matrix`** | Before locking a single path | Layer 1 list + 6-column Contrastive Judgment Matrix + 1-line vector ballot |
| **`sweep`** | 2–5 forks can shift metrics/thresholds | Grid via `scripts/spec_matrix.py` ranked by marginal spread ($\Delta_j$) and $R^2_j$ |
| **`lock`** | User declared their specification | Implement exact choices with 100% Layer 1 protection and 0% unsolicited Layer 2 pushback |
| **`audit`** | Reviewing existing code/PR/plan/report | Strictly separated Pass 1 (`[HYGIENE AUDIT]`) + Pass 2 (`[ANTIPODAL & PROVENANCE AUDIT]`) |

## Mode 1: `matrix` (Contrastive Judgment Matrix)

1. List 2–4 Layer 1 hygiene invariants.
2. Render the **2–5 highest-leverage axes** across all 6 columns (domain templates in [references/domain-templates.md](references/domain-templates.md)):

| Axis ($d_k$) | Option Spectrum ($N$-Way / Continuous / Hybrid) | Level-2 Worldview (When Right) | Failure Mode if Wrong | Discriminating Diagnostic | Leverage ($\Delta$) |
|---|---|---|---|---|---|
| **`d1`: `<Name>`** | Opt A / Opt B / Hybrid | Structural condition for each | What breaks if wrong | Concrete check on raw inputs/traces | High / Med / Low |

3. **Linguistic symmetry:** Give every option its strongest Level-2 worldview (never label one a "secondary sensitivity check" or express uninvited `"I lean toward..."`). Check with `spec_matrix.py lint-neutrality`.
4. Close with a 1-line ballot: lock vector (`d1=A, d2=B`), run diagnostics first, or run `sweep`.

## Mode 2: `sweep` (Multiverse & Leverage Decomposition)

Parameterize $d_1 \dots d_k$ while keeping Layer 1 fixed, then rank each axis by **Marginal Spread** $\Delta_j = \max_o \mathbb{E}[\hat{y}\mid d_j=o] - \min_o \mathbb{E}[\hat{y}\mid d_j=o]$, **variance share ($R^2_j$)**, and sign-flip / threshold-band crossings (`ABOVE_BAND`, `BELOW_BAND`, `INSIDE_BAND`, `STRADDLES_BAND`). Report: (1) Distributional Summary (median, IQR, range, sign split) and (2) Fork Leverage Ranking.

## Mode 3: `lock` (Zero-Advocacy Execution Lock)

- Mark every user-declared choice `LOCKED_BY_USER`; ask a neutral 1-line question only if a missing mechanical parameter blocks execution.
- **Zero-Advocacy Firewall:** No unsolicited alternatives, no demoting the user's spec to a "sensitivity check," no unrequested competing runs.
- **100% Layer-1 Protection:** Fix bugs that break the user's declared spec on its own terms; report factual schema impossibilities neutrally.

## Mode 4: `audit` (Two-Pass Hygiene + Antipodal $\overline{L}$)

- **Pass 1 (`[HYGIENE AUDIT]`):** Objective bugs only (leakage, broken joins, silent `dropna`, off-by-one slicing, unseeded RNG, wrong clustering, dtype/resource bugs). Never list a defensible judgment call here.
- **Pass 2 (`[ANTIPODAL & PROVENANCE AUDIT]`):** Run `spec_matrix.py scan-defaults`, flag unexamined choices as `AI_SILENT_DEFAULT`, steelman the **Antipodal Vector $\overline{L} = (\neg d_1, \dots, \neg d_k)$** (optionally in an isolated subagent via `invoke_subagent`), and render an in-chat Provenance Map:

| Axis ($d_k$) | Active ($L$) | Provenance | Antipodal ($\overline{L}$) | Shift ($L \to \overline{L}$) | Crux Test |
|---|---|---|---|---|---|
| `d1` | `<Option>` | `HUMAN_DECLARED` / `AI_PROPOSED_ACCEPTED` / `FLIPPED_AFTER_PUSHBACK` / `AI_SILENT_DEFAULT` | `<Counter>` | `<Delta>` | `<Test>` |

## CLI Reference (`scripts/spec_matrix.py`)

```bash
python3 scripts/spec_matrix.py --self-test
python3 scripts/spec_matrix.py sweep --axes-json '{"d1": ["A","B"], "d2": ["narrow","wide"]}' --max-specs 32
python3 scripts/spec_matrix.py sweep --runs runs.json --estimate-key estimate --ci-low-key ci_low --ci-high-key ci_high --t-min 0.0 --t-max 2.0
python3 scripts/spec_matrix.py scan-defaults path/to/script.py
python3 scripts/spec_matrix.py lint-neutrality --file draft_matrix.md
```

## References

- [references/domain-templates.md](references/domain-templates.md): Domain-specific Judgment Matrix templates.
- [references/paper-mechanisms.md](references/paper-mechanisms.md): Empirical findings and philosophical foundations behind the 4 modes.
