# Agent Evaluation Metrics & Scoring Methodology

`EvaluatorRegistry` (`backend/app/evaluations/core/registry.py`) maintains eight orthogonal evaluators so a high aggregate score never hides a critical defect:

1. `factuality` — Exact assertions over structured domain fields, entity/period tags, and forbidden fabricated phrases.
2. `numerical_accuracy` — Strict `Decimal` comparison against hand-verified ratios, returns, HHI, and indicator deltas.
3. `evidence_quality` — Citation count bounds, finding grounding, and non-inflation of `unverified_claim` items.
4. `reasoning_quality` — Summary clarity, explicit assumptions/limitations, and absence of uncalibrated certainty hype.
5. `risk_detection` — Overall risk severity alignment and false-negative detection across required risk categories.
6. `completeness` — Required domain sections and explicit `unresolved_questions` on data gaps.
7. `consistency` — Conflict preservation across specialists, bullish/bearish balance, and deduplicated evidence counts.
8. `policy_compliance` — `GuardrailsEngine` output checks, non-advisory disclaimers, input blocking, and committee tool deny.

Any `hard_failure=True` sets `passed=False` for that case regardless of high scores on other dimensions.
