"""Compare SkillProof evidence-based matching vs naive resume keyword baseline.

Runs strictly on committed SYNTHETIC fixtures against synthetic independently reviewed
relevance labels (0-3). Does NOT represent real-world hiring efficacy claims.
"""

from __future__ import annotations

import json
import math
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.modules.jobs.matching import (  # noqa: E402
    CandidateSkillInput,
    SkillRequirementInput,
    compute_match_and_gaps,
)


def dcg_at_k(relevances: list[int], k: int) -> float:
    return sum((2**rel - 1) / math.log2(idx + 2) for idx, rel in enumerate(relevances[:k]))


def ndcg_at_k(ranked_rels: list[int], ideal_rels: list[int], k: int) -> float:
    ideal = dcg_at_k(sorted(ideal_rels, reverse=True), k)
    return 0.0 if ideal == 0 else dcg_at_k(ranked_rels, k) / ideal


def spearman(xs: list[float], ys: list[float]) -> float:
    def _ranks(vals: list[float]) -> list[float]:
        indexed = sorted(enumerate(vals), key=lambda p: p[1])
        out = [0.0] * len(vals)
        i = 0
        while i < len(indexed):
            j = i
            while j + 1 < len(indexed) and indexed[j + 1][1] == indexed[i][1]:
                j += 1
            avg_rank = (i + j) / 2.0 + 1.0
            for m in range(i, j + 1):
                out[indexed[m][0]] = avg_rank
            i = j + 1
        return out

    rx, ry = _ranks(xs), _ranks(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry, strict=True))
    dx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    dy = math.sqrt(sum((b - my) ** 2 for b in ry))
    return 0.0 if dx == 0 or dy == 0 else num / (dx * dy)


def main() -> None:
    data_path = Path(__file__).resolve().parent / "data" / "synthetic_relevance_labels.json"
    fixture = json.loads(data_path.read_text(encoding="utf-8"))
    job_kw = {k.lower() for k in fixture["job"]["keywords"]}
    reqs = [
        SkillRequirementInput(
            skill_id=r["skill_slug"],
            skill_slug=r["skill_slug"],
            skill_name=r["skill_slug"],
            required_score=Decimal(str(r["required_score"])),
            importance_weight=Decimal(str(r["importance_weight"])),
        )
        for r in fixture["job"]["requirements"]
    ]

    rows = []
    for c in fixture["candidates"]:
        kw_hits = len(job_kw.intersection({k.lower() for k in c["resume_keywords"]}))
        kw_score = round((kw_hits / len(job_kw)) * 100.0, 2)

        skills_in = {
            slug: CandidateSkillInput(
                score=Decimal(str(v["score"])) if v["score"] is not None else None,
                coverage_pct=Decimal(str(v["coverage_pct"])),
                verification_status=v["verification_status"],
            )
            for slug, v in c["skills"].items()
        }
        ev_score = compute_match_and_gaps(reqs, skills_in).match_pct
        rows.append(
            {
                "id": c["id"],
                "label": c["label"],
                "rel": int(c["independent_relevance_label"]),
                "kw_score": kw_score,
                "ev_score": ev_score,
            }
        )

    all_rels = [r["rel"] for r in rows]
    kw_ranked = sorted(rows, key=lambda r: r["kw_score"], reverse=True)
    ev_ranked = sorted(rows, key=lambda r: r["ev_score"], reverse=True)

    print("SYNTHETIC EVALUATION ONLY — NOT REAL HIRING DATA")
    print("=" * 72)
    print(f"{'Candidate':<10} {'Rel':>4} {'Keyword%':>10} {'Evidence%':>11}  Profile")
    for r in rows:
        print(f"{r['id']:<10} {r['rel']:>4} {r['kw_score']:>10.2f} {r['ev_score']:>11.2f}  {r['label']}")
    print("-" * 72)
    for name, ranked, key in [
        ("Resume Keyword Baseline", kw_ranked, "kw_score"),
        ("SkillProof Evidence Matching", ev_ranked, "ev_score"),
    ]:
        p_at_2 = sum(1 for r in ranked[:2] if r["rel"] >= 2) / 2.0
        ndcg3 = ndcg_at_k([r["rel"] for r in ranked], all_rels, 3)
        rho = spearman([r[key] for r in rows], [float(r["rel"]) for r in rows])
        print(f"{name:<30} P@2={p_at_2:.2f}  NDCG@3={ndcg3:.4f}  Spearman={rho:.4f}")


if __name__ == "__main__":
    main()
