"""Optional local Ollama client for advisory defence questions and draft mentor feedback.

Never includes emails, full names, identity documents, or public tokens in prompts.
When Ollama is disabled or unreachable, returns available=False without failing review.
"""

from dataclasses import dataclass

import httpx

from app.core.config import get_settings


@dataclass(frozen=True)
class AiSuggestionResult:
    available: bool
    mode: str
    advisory_only: bool
    ai_generated: bool
    model: str | None
    message: str
    suggestions: list[str]


def _build_pii_free_prompt(
    *,
    mode: str,
    skill_name: str,
    project_summary: str | None,
    contribution_summary: str | None,
    task_summary: str | None,
) -> str:
    context_lines = [f"Skill under review: {skill_name}."]
    if project_summary:
        context_lines.append(f"Project summary (anonymized): {project_summary[:600]}")
    if contribution_summary:
        context_lines.append(f"Individual contribution (anonymized): {contribution_summary[:500]}")
    if task_summary:
        context_lines.append(f"Practical task submission (excerpt): {task_summary[:600]}")
    context = "\n".join(context_lines)

    if mode == "defence_questions":
        return (
            "You are assisting a human mentor evaluating a software engineering candidate. "
            "Do NOT assign scores. Return 3 concise, specific oral defence questions, "
            "one per line, without numbering or preamble.\n\n"
            f"{context}"
        )
    return (
        "You are drafting advisory feedback notes for a human mentor to edit and finalize. "
        "Do NOT assign scores or hiring recommendations. Return 3 concise bullet observations "
        "(strengths and next improvements), one per line.\n\n"
        f"{context}"
    )


def request_advisory_suggestions(
    *,
    mode: str,
    skill_name: str,
    project_summary: str | None = None,
    contribution_summary: str | None = None,
    task_summary: str | None = None,
) -> AiSuggestionResult:
    settings = get_settings()
    if not settings.ollama_enabled:
        return AiSuggestionResult(
            available=False,
            mode=mode,
            advisory_only=True,
            ai_generated=False,
            model=None,
            message="Local AI assistant is disabled (OLLAMA_ENABLED=false). Continue manual review.",
            suggestions=[],
        )

    prompt = _build_pii_free_prompt(
        mode=mode,
        skill_name=skill_name,
        project_summary=project_summary,
        contribution_summary=contribution_summary,
        task_summary=task_summary,
    )
    try:
        resp = httpx.post(
            f"{settings.ollama_base_url.rstrip('/')}/api/generate",
            json={"model": settings.ollama_model, "prompt": prompt, "stream": False},
            timeout=settings.ollama_timeout_seconds,
        )
        if resp.status_code != 200:
            return AiSuggestionResult(
                available=False,
                mode=mode,
                advisory_only=True,
                ai_generated=False,
                model=settings.ollama_model,
                message=f"Local AI assistant returned HTTP {resp.status_code}. Continue manual review.",
                suggestions=[],
            )
        raw_text = str(resp.json().get("response", "")).strip()
        lines = [
            line.lstrip("-*•0123456789.) ").strip()
            for line in raw_text.splitlines()
            if line.strip()
        ][:5]
        return AiSuggestionResult(
            available=True,
            mode=mode,
            advisory_only=True,
            ai_generated=True,
            model=settings.ollama_model,
            message="AI draft generated. A mentor must verify and finalize every subjective score.",
            suggestions=lines,
        )
    except Exception:
        return AiSuggestionResult(
            available=False,
            mode=mode,
            advisory_only=True,
            ai_generated=False,
            model=settings.ollama_model,
            message="Local AI assistant is offline. Continue manual review below.",
            suggestions=[],
        )
