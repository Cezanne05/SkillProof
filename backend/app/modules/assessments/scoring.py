"""Pure deterministic scoring engine using Decimal arithmetic.

Rules (docs/PRD.md §4.3 & docs/ARCHITECTURE.md §4.2):
- Missing components are 'unverified' (score=None), NEVER 0.
- score = weighted average of available components (rounded to 2 decimals HALF_UP).
- coverage_pct = sum(weights of available components) / sum(all 5 weights) * 100.
- verification_status = 'verified' ONLY IF:
    practical_assessment is present AND at least 2 components are present
    AND coverage_pct >= min_verified_coverage_pct.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

COMPONENT_KEYS: tuple[str, ...] = (
    "practical_assessment",
    "project_quality",
    "project_defence",
    "individual_contribution",
    "mentor_evaluation",
)

TWO_DP = Decimal("0.01")


def _to_dec(value: Decimal | int | float | str) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value))


@dataclass(frozen=True)
class ComponentInput:
    component_key: str
    score: Decimal | None  # None means 'unverified', never 0


@dataclass(frozen=True)
class ScoringConfigValues:
    weights: Mapping[str, Decimal]
    min_verified_coverage_pct: Decimal = Decimal("55.00")
    min_teaching_score: Decimal = Decimal("70.00")


@dataclass(frozen=True)
class ScoringResult:
    computed_score: Decimal | None
    coverage_pct: Decimal
    verification_status: str  # 'verified' | 'unverified'
    present_count: int
    has_practical: bool


def compute_evaluation_score(
    components: Iterable[ComponentInput],
    config: ScoringConfigValues,
) -> ScoringResult:
    total_weight = sum((_to_dec(config.weights[k]) for k in COMPONENT_KEYS), Decimal("0"))
    if total_weight <= 0:
        raise ValueError("Total scoring weight must be positive.")

    present_by_key: dict[str, Decimal] = {}
    for comp in components:
        if comp.component_key not in config.weights:
            raise ValueError(f"Unknown component key: {comp.component_key}")
        if comp.score is not None:
            score_dec = _to_dec(comp.score)
            if score_dec < 0 or score_dec > 100:
                raise ValueError(f"Component score out of range 0..100: {score_dec}")
            present_by_key[comp.component_key] = score_dec

    if not present_by_key:
        return ScoringResult(
            computed_score=None,
            coverage_pct=Decimal("0.00"),
            verification_status="unverified",
            present_count=0,
            has_practical=False,
        )

    coverage_weight = sum(
        (_to_dec(config.weights[k]) for k in present_by_key),
        Decimal("0"),
    )
    weighted_sum = sum(
        (_to_dec(config.weights[k]) * s for k, s in present_by_key.items()),
        Decimal("0"),
    )

    coverage_pct = ((coverage_weight / total_weight) * Decimal("100")).quantize(
        TWO_DP, rounding=ROUND_HALF_UP
    )
    computed_score = (weighted_sum / coverage_weight).quantize(TWO_DP, rounding=ROUND_HALF_UP)

    has_practical = "practical_assessment" in present_by_key
    present_count = len(present_by_key)
    is_verified = (
        has_practical
        and present_count >= 2
        and coverage_pct >= _to_dec(config.min_verified_coverage_pct)
    )
    return ScoringResult(
        computed_score=computed_score,
        coverage_pct=coverage_pct,
        verification_status="verified" if is_verified else "unverified",
        present_count=present_count,
        has_practical=has_practical,
    )


def compute_mcq_score(questions: list[dict], answers: Mapping[str, str]) -> Decimal | None:
    """Auto-grade multiple-choice items safely without executing any code."""
    gradable = [q for q in questions if q.get("correct_option_id")]
    if not gradable:
        return None
    correct = sum(
        1 for q in gradable if answers.get(str(q["id"])) == str(q["correct_option_id"])
    )
    return ((Decimal(correct) / Decimal(len(gradable))) * Decimal("100")).quantize(
        TWO_DP, rounding=ROUND_HALF_UP
    )


def suggest_practical_score(
    mcq_score: Decimal | None,
    mentor_task_score: Decimal | None,
) -> Decimal | None:
    """Suggested default blend 40% MCQ / 60% task (mentor sets final practical_assessment score)."""
    if mcq_score is not None and mentor_task_score is not None:
        return (
            Decimal("0.40") * _to_dec(mcq_score)
            + Decimal("0.60") * _to_dec(mentor_task_score)
        ).quantize(TWO_DP, rounding=ROUND_HALF_UP)
    if mentor_task_score is not None:
        return _to_dec(mentor_task_score).quantize(TWO_DP, rounding=ROUND_HALF_UP)
    if mcq_score is not None:
        return _to_dec(mcq_score).quantize(TWO_DP, rounding=ROUND_HALF_UP)
    return None
