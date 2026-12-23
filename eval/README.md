# Evaluation Artifacts

- `compare_matching.py` — compares SkillProof's evidence-based matching formula against a naive resume keyword baseline using `data/synthetic_relevance_labels.json`.
  - Run: `python eval/compare_matching.py` (or inside container).
  - **Important:** Fixtures are **synthetic pilot examples**, not empirical claims about real-world hiring.
- `templates/before_after_assessment.md` — structured template for capturing pre-session baseline assessments, SkillBarter sessions, and post-session reassessments.
