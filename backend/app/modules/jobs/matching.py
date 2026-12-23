"""Pure Decimal advisory job matching & skill-gap calculation engine.

Formula (docs/PRD.md §4.4):
    match = sum(weight_i * min(score_i / required_i, 1)) / sum(weight_i)
- Unverified skills add 0 to the numerator and are labelled 'Unverified', NEVER 'Failed'.
- Matching is strictly advisory and NEVER auto-rejects candidates.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

FOUR_DP = Decimal("0.0001")
TWO_DP = Decimal("0.01")


def _dec(value: Decimal | int | float | str) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value))


@dataclass(frozen=True)
class SkillRequirementInput:
    skill_id: str
    skill_slug: str
    skill_name: str
    required_score: Decimal
    importance_weight: Decimal


@dataclass(frozen=True)
class CandidateSkillInput:
    score: Decimal | None
    coverage_pct: Decimal
    verification_status: str  # 'verified' | 'unverified'


@dataclass(frozen=True)
class GapRowResult:
    skill_id: str
    skill_slug: str
    skill_name: str
    candidate_score: float | None
    coverage_pct: float
    verification_status: str
    required_score: float
    importance_weight: float
    ratio: float
    weighted_contribution: float
    match_label: str  # 'Verified' | 'Unverified' (never 'Failed')
    action: str  # 'meets' | 'find_educator' | 'complete_assessment' | 'submit_project_evidence'


@dataclass(frozen=True)
class MatchReportResult:
    match_pct: float
    total_weight: float
    rows: list[GapRowResult]


def compute_match_and_gaps(
    requirements: Iterable[SkillRequirementInput],
    candidate_skills_by_id: dict[str, CandidateSkillInput],
) -> MatchReportResult:
    reqs = list(requirements)
    total_weight = sum((_dec(r.importance_weight) for r in reqs), Decimal("0"))
    weighted_total = Decimal("0")
    rows: list[GapRowResult] = []

    for req in reqs:
        cs = candidate_skills_by_id.get(req.skill_id)
        weight = _dec(req.importance_weight)
        required = _dec(req.required_score)

        if cs is None or cs.verification_status != "verified" or cs.score is None:
            coverage = float(cs.coverage_pct) if cs is not None else 0.0
            cand_score = float(cs.score) if (cs is not None and cs.score is not None) else None
            # [OPEN-13] Distinguish missing assessment vs partial coverage missing project evidence.
            action = "submit_project_evidence" if coverage > 0 else "complete_assessment"
            rows.append(
                GapRowResult(
                    skill_id=req.skill_id,
                    skill_slug=req.skill_slug,
                    skill_name=req.skill_name,
                    candidate_score=cand_score,
                    coverage_pct=coverage,
                    verification_status="unverified",
                    required_score=float(required),
                    importance_weight=float(weight),
                    ratio=0.0,
                    weighted_contribution=0.0,
                    match_label="Unverified",
                    action=action,
                )
            )
            continue

        score = _dec(cs.score)
        raw_ratio = score / required if required > 0 else Decimal("1")
        capped_ratio = min(raw_ratio, Decimal("1"))
        contribution = weight * capped_ratio
        weighted_total += contribution
        action = "meets" if score >= required else "find_educator"
        rows.append(
            GapRowResult(
                skill_id=req.skill_id,
                skill_slug=req.skill_slug,
                skill_name=req.skill_name,
                candidate_score=float(score),
                coverage_pct=float(cs.coverage_pct),
                verification_status="verified",
                required_score=float(required),
                importance_weight=float(weight),
                ratio=float(capped_ratio.quantize(FOUR_DP, rounding=ROUND_HALF_UP)),
                weighted_contribution=float(contribution.quantize(FOUR_DP, rounding=ROUND_HALF_UP)),
                match_label="Verified",
                action=action,
            )
        )

    match_pct = (
        ((weighted_total / total_weight) * Decimal("100")).quantize(TWO_DP, rounding=ROUND_HALF_UP)
        if total_weight > 0
        else Decimal("0.00")
    )
    return MatchReportResult(
        match_pct=float(match_pct),
        total_weight=float(total_weight),
        rows=rows,
    )
