import re
import json
import os
from dataclasses import dataclass
from pathlib import Path

from openai import OpenAI
from dotenv import load_dotenv


# Load environment variables from project-root .env automatically.
_ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(_ROOT_DIR / ".env")


DEFAULT_SKILLS = [
    "python",
    "java",
    "javascript",
    "typescript",
    "react",
    "node",
    "next.js",
    "django",
    "flask",
    "fastapi",
    "sql",
    "mongodb",
    "postgresql",
    "aws",
    "azure",
    "gcp",
    "docker",
    "kubernetes",
    "ml",
    "machine learning",
    "nlp",
    "llm",
    "rag",
]


@dataclass
class Requirements:
    must_have: list[str]
    nice_to_have: list[str]
    min_years: int


def _get_llm_client() -> OpenAI | None:
    api_key = os.getenv("NVIDIA_API_KEY")
    if not api_key:
        return None
    return OpenAI(base_url="https://integrate.api.nvidia.com/v1", api_key=api_key)


def _extract_skills(text: str) -> list[str]:
    text_l = text.lower()
    return sorted({skill for skill in DEFAULT_SKILLS if skill in text_l})


def _extract_min_years(text: str) -> int:
    matches = re.findall(r"(\d+)\+?\s*years?", text.lower())
    if not matches:
        return 0
    return max(int(value) for value in matches)


def _fallback_extract_requirements(jd: str) -> Requirements:
    jd_l = jd.lower()
    min_years = _extract_min_years(jd)
    all_skills = _extract_skills(jd)

    if "nice to have" in jd_l or "preferred" in jd_l or "bonus" in jd_l:
        split = re.split(r"nice to have|preferred|bonus", jd_l, maxsplit=1)
        required_section = split[0]
        optional_section = split[1] if len(split) > 1 else ""
        must_have = sorted({skill for skill in all_skills if skill in required_section})
        nice_to_have = sorted({skill for skill in all_skills if skill in optional_section and skill not in must_have})
    else:
        must_have = all_skills
        nice_to_have = []

    if min_years > 0:
        must_have = sorted(set(must_have + [f"{min_years}+ years experience"]))

    return Requirements(must_have=must_have, nice_to_have=nice_to_have, min_years=min_years)


def extract_requirements(jd: str) -> Requirements:
    """Parse a JD into must-have and nice-to-have requirements.

    Uses NVIDIA-hosted OpenAI-compatible endpoint if NVIDIA_API_KEY is set.
    Falls back to deterministic local parsing when API is unavailable.
    """
    client = _get_llm_client()
    if client is None:
        return _fallback_extract_requirements(jd)

    prompt = (
        "Extract hiring requirements from this JD and return strict JSON with keys "
        "must_have (string array), nice_to_have (string array), min_years (int). "
        "Only return JSON and nothing else.\n\n"
        f"JD:\n{jd}"
    )

    try:
        completion = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            top_p=1,
            max_tokens=700,
            stream=False,
        )
        content = completion.choices[0].message.content or "{}"
        data = json.loads(content)

        must_have = [str(item).strip() for item in data.get("must_have", []) if str(item).strip()]
        nice_to_have = [str(item).strip() for item in data.get("nice_to_have", []) if str(item).strip()]
        min_years = int(data.get("min_years", _extract_min_years(jd)) or 0)

        # Guardrails: keep requirements usable even when model output is sparse.
        if not must_have and not nice_to_have:
            return _fallback_extract_requirements(jd)

        return Requirements(
            must_have=sorted(set(must_have)),
            nice_to_have=sorted(set(nice_to_have) - set(must_have)),
            min_years=max(min_years, 0),
        )
    except Exception:
        return _fallback_extract_requirements(jd)


def compare_candidates(candidate_ids: list[str], requirements: list[str], resumes: list[dict]) -> list[dict]:
    """Compare shortlisted candidates side-by-side against requirements."""
    comparison_results: list[dict] = []
    for candidate_id in candidate_ids:
        resume = next((item for item in resumes if item.get("id") == candidate_id), None)
        if not resume:
            continue

        text = resume.get("text", "").lower()
        covered = [req for req in requirements if req.lower() in text]
        gaps = [req for req in requirements if req not in covered]
        comparison_results.append(
            {
                "id": candidate_id,
                "name": resume.get("name", candidate_id),
                "covered": covered,
                "gaps": gaps,
            }
        )
    return comparison_results


def generate_interview_questions(candidate_id: str) -> list[str]:
    """Generate screening questions for a candidate id using NVIDIA API with fallback."""
    base = candidate_id.replace("_", " ").title()
    fallback = [
        f"{base}: Describe a project where you met tight delivery timelines.",
        f"{base}: Which stack components did you personally own end-to-end?",
        f"{base}: How do you validate code quality and reliability before release?",
        f"{base}: Share one system design trade-off you made and why.",
        f"{base}: What would be your first 30-day plan in this role?",
    ]

    client = _get_llm_client()
    if client is None:
        return fallback

    prompt = (
        f"Create exactly 5 concise technical screening interview questions for candidate {base}. "
        "Return plain text with one question per line and no numbering."
    )
    try:
        completion = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.4,
            top_p=1,
            max_tokens=500,
            stream=False,
        )
        content = completion.choices[0].message.content or ""
        lines = [line.strip(" -\t") for line in content.splitlines() if line.strip()]
        if len(lines) >= 5:
            return lines[:5]
        return fallback
    except Exception:
        return fallback
