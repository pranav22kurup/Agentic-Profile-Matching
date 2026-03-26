from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from typing import Annotated, Any, Literal, TypedDict, cast

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from tools.recruitment_tools import compare_candidates, extract_requirements, generate_interview_questions


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    conversation_history: list[dict[str, str]]
    current_query: str
    intent: Literal["match", "compare", "why", "questions", "refine"]
    job_description: str
    requirements: dict[str, Any]
    previous_requirements: dict[str, Any]
    all_resumes: list[dict[str, Any]]
    search_results: list[dict[str, Any]]
    top_candidates: list[dict[str, Any]]
    report: dict[str, Any]
    ranking_changes: list[str]
    feedback: str
    final_response: str


def _load_fs_tools() -> Any:
    root = Path(__file__).resolve().parent
    fs_path = root / "LLM Assignment" / "fs_tools.py"
    if not fs_path.exists():
        return None

    spec = importlib.util.spec_from_file_location("milestone_fs_tools", str(fs_path))
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


FS_TOOLS = _load_fs_tools()


def _find_resume_dir() -> Path:
    root = Path(__file__).resolve().parent
    candidates = [root / "resumes", root / "files" / "resumes", root / "LLM Assignment" / "resumes"]
    for directory in candidates:
        if directory.exists() and directory.is_dir():
            return directory
    (root / "resumes").mkdir(parents=True, exist_ok=True)
    return root / "resumes"


def _load_resumes(limit: int = 100) -> list[dict[str, Any]]:
    resume_dir = _find_resume_dir()
    items: list[dict[str, Any]] = []

    if FS_TOOLS:
        for info in FS_TOOLS.list_files(str(resume_dir))[:limit]:
            read_result = FS_TOOLS.read_file(info["path"])
            text = read_result.get("content", "") if read_result.get("status") == "success" else ""
            if not text.strip():
                continue
            stem = Path(info["name"]).stem
            items.append(
                {
                    "id": stem.lower().replace(" ", "_"),
                    "name": stem.replace("_", " ").title(),
                    "path": info["path"],
                    "text": text,
                }
            )
        return items

    for path in list(resume_dir.glob("*.txt"))[:limit]:
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            text = path.read_text(encoding="latin-1")
        if not text.strip():
            continue
        stem = path.stem
        items.append(
            {
                "id": stem.lower().replace(" ", "_"),
                "name": stem.replace("_", " ").title(),
                "path": str(path),
                "text": text,
            }
        )
    return items


def _extract_skills(text: str) -> set[str]:
    tokens = [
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
        "machine learning",
        "ml",
        "nlp",
        "llm",
        "rag",
        "redis",
    ]
    text_l = text.lower()
    return {token for token in tokens if token in text_l}


def _match_intent(query: str) -> Literal["match", "compare", "why", "questions", "refine"]:
    q = query.lower()
    if "compare" in q:
        return "compare"
    if "why" in q and "rank" in q:
        return "why"
    if "question" in q or "screen" in q:
        return "questions"
    if any(word in q for word in ["also", "add", "remove", "instead", "refine", "update"]):
        return "refine"
    return "match"


def _score_resume(resume: dict[str, Any], requirements: dict[str, Any]) -> dict[str, Any]:
    must_have: list[str] = requirements.get("must_have", [])
    nice_to_have: list[str] = requirements.get("nice_to_have", [])
    min_years: int = requirements.get("min_years", 0)

    text = resume["text"].lower()
    resume_skills = _extract_skills(text)
    matched_must = [req for req in must_have if req.lower() in text]
    matched_nice = [req for req in nice_to_have if req.lower() in text]

    inferred_years = 0
    year_lines = re.findall(r"(\d+)\+?\s*years?", text)
    if year_lines:
        inferred_years = max(int(x) for x in year_lines)

    must_ratio = len(matched_must) / max(len(must_have), 1)
    nice_ratio = (len(matched_nice) / max(len(nice_to_have), 1)) if nice_to_have else 0.5
    years_ratio = min(inferred_years / min_years, 1.0) if min_years > 0 else 0.7

    score = round((must_ratio * 0.55 + nice_ratio * 0.20 + years_ratio * 0.25) * 100, 2)

    strengths = []
    gaps = []
    for req in must_have:
        if req.lower() in text:
            strengths.append(f"Matches must-have: {req}")
        else:
            gaps.append(f"Missing must-have: {req}")

    if min_years > 0:
        if inferred_years >= min_years:
            strengths.append(f"Meets experience threshold: ~{inferred_years} years")
        else:
            gaps.append(f"Experience below threshold: ~{inferred_years} vs required {min_years}+")

    recommendation = "hire"
    if score < 70:
        recommendation = "borderline"
    if score < 55:
        recommendation = "no-hire"

    improvement_suggestions: list[str] = []
    if recommendation == "borderline":
        improvement_suggestions = [
            "Strengthen depth in missing must-have skills.",
            "Provide concrete impact metrics for recent projects.",
        ]

    return {
        "id": resume["id"],
        "name": resume["name"],
        "path": resume["path"],
        "score": score,
        "strengths": strengths,
        "gaps": gaps,
        "reasoning": "; ".join((strengths + gaps)[:5]),
        "recommendation": recommendation,
        "matched_skills": sorted(resume_skills.intersection(set(_extract_skills(" ".join(must_have + nice_to_have))))),
        "improvement_suggestions": improvement_suggestions,
    }


def parse_jd_node(state: AgentState) -> dict[str, Any]:
    if state.get("current_query"):
        query = state["current_query"]
    elif state.get("messages"):
        raw_content = state["messages"][-1].content
        if isinstance(raw_content, str):
            query = raw_content
        else:
            query = " ".join(str(part) for part in raw_content)
    else:
        query = ""

    conversation_history = state.get("conversation_history", []) + [{"role": "user", "content": query}]

    existing_jd = state.get("job_description", "")
    if not existing_jd:
        job_description = query
    elif _match_intent(query) == "refine":
        job_description = existing_jd + "\n" + query
    else:
        job_description = existing_jd

    return {
        "current_query": query,
        "intent": _match_intent(query),
        "job_description": job_description,
        "conversation_history": conversation_history,
        "all_resumes": state.get("all_resumes") or _load_resumes(limit=100),
    }


def extract_requirements_node(state: AgentState) -> dict[str, Any]:
    previous = state.get("requirements") or {}
    parsed = extract_requirements(state["job_description"])
    requirements = {
        "must_have": parsed.must_have,
        "nice_to_have": parsed.nice_to_have,
        "min_years": parsed.min_years,
    }

    ranking_changes: list[str] = []
    if previous and previous != requirements:
        ranking_changes.append("Requirements updated based on latest feedback.")
        old_must = set(previous.get("must_have", []))
        new_must = set(requirements.get("must_have", []))
        added = sorted(new_must - old_must)
        removed = sorted(old_must - new_must)
        if added:
            ranking_changes.append("Added must-have criteria: " + ", ".join(added))
        if removed:
            ranking_changes.append("Removed must-have criteria: " + ", ".join(removed))

    return {
        "previous_requirements": previous,
        "requirements": requirements,
        "ranking_changes": ranking_changes,
    }


def search_resumes_node(state: AgentState) -> dict[str, Any]:
    resumes = state.get("all_resumes", [])
    requirements = state.get("requirements", {})

    # Initial screening round: top 10 out of up to 100 resumes.
    scored = [_score_resume(resume, requirements) for resume in resumes[:100]]
    scored.sort(key=lambda item: item["score"], reverse=True)
    return {"search_results": scored[:10]}


def rank_candidates_node(state: AgentState) -> dict[str, Any]:
    # Second round deep screening for top candidates.
    second_round: list[dict[str, Any]] = []
    for candidate in state.get("search_results", []):
        deep_bonus = 4.0 if len(candidate["strengths"]) >= 3 else 0.0
        penalty = 6.0 if any("Missing must-have" in gap for gap in candidate["gaps"]) else 0.0
        candidate["score"] = round(max(0.0, min(100.0, candidate["score"] + deep_bonus - penalty)), 2)
        second_round.append(candidate)

    second_round.sort(key=lambda item: item["score"], reverse=True)
    return {"top_candidates": second_round}


def generate_report_node(state: AgentState) -> dict[str, Any]:
    top = state.get("top_candidates", [])
    requirements = state.get("requirements", {})
    intent = state.get("intent", "match")
    query = state.get("current_query", "")

    report: dict[str, Any] = {
        "requirements": requirements,
        "top_matches": top,
        "rounds": {
            "initial_screen_count": min(len(state.get("all_resumes", [])), 100),
            "second_round_count": len(top),
            "final_round_count": min(3, len(top)),
        },
        "final_recommendations": [],
        "comparison": [],
        "explanation": "",
        "interview_questions": {},
    }

    # Final round: top 3 hire/no-hire recommendations.
    for candidate in top[:3]:
        report["final_recommendations"].append(
            {
                "candidate": candidate["name"],
                "score": candidate["score"],
                "hire_decision": candidate["recommendation"],
                "summary": candidate["reasoning"],
            }
        )

    if intent == "compare":
        requested = re.findall(r"top\s*(\d+)", query.lower())
        n = int(requested[0]) if requested else 3
        ids = [item["id"] for item in top[:n]]
        resume_view = [{"id": item["id"], "name": item["name"], "text": item["reasoning"]} for item in top]
        all_reqs = requirements.get("must_have", []) + requirements.get("nice_to_have", [])
        report["comparison"] = compare_candidates(ids, all_reqs, resume_view)

    if intent == "why" and len(top) >= 2:
        higher = top[0]
        lower = top[1]
        report["explanation"] = (
            f"{higher['name']} ranked above {lower['name']} because the score is "
            f"{higher['score']} vs {lower['score']}. "
            f"Higher-ranked strengths: {', '.join(higher['strengths'][:2])}. "
            f"Lower-ranked gaps: {', '.join(lower['gaps'][:2])}."
        )

    if intent == "questions" and top:
        report["interview_questions"][top[0]["name"]] = generate_interview_questions(top[0]["id"])

    return {"report": report}


def human_feedback_loop_node(state: AgentState) -> dict[str, Any]:
    report = state.get("report", {})
    intent = state.get("intent", "match")
    top = report.get("top_matches", [])

    if intent == "compare":
        lines = ["Side-by-side comparison prepared for requested top candidates."]
        for row in report.get("comparison", []):
            lines.append(f"- {row['name']}: covered {len(row['covered'])} criteria, gaps {len(row['gaps'])}")
        final_response = "\n".join(lines)
    elif intent == "why" and report.get("explanation"):
        final_response = report["explanation"]
    elif intent == "questions" and report.get("interview_questions"):
        (candidate_name, questions), = report["interview_questions"].items()
        final_response = "Interview questions for " + candidate_name + ":\n" + "\n".join([f"- {q}" for q in questions])
    else:
        lines = [
            "Top matches ready.",
            f"Initial screen: {report.get('rounds', {}).get('initial_screen_count', 0)} resumes.",
            f"Second round: {report.get('rounds', {}).get('second_round_count', 0)} candidates.",
            "Final recommendations:",
        ]
        for candidate in report.get("final_recommendations", []):
            lines.append(f"- {candidate['candidate']} | score {candidate['score']} | decision {candidate['hire_decision']}")

        if state.get("ranking_changes"):
            lines.append("Ranking changes after feedback:")
            lines.extend([f"- {item}" for item in state["ranking_changes"]])

        if top:
            borderline = [item for item in top if item["recommendation"] == "borderline"]
            if borderline:
                lines.append("Borderline improvement suggestions:")
                for item in borderline[:2]:
                    if item["improvement_suggestions"]:
                        lines.append(f"- {item['name']}: {item['improvement_suggestions'][0]}")

        final_response = "\n".join(lines)

    return {"final_response": final_response, "messages": [AIMessage(content=final_response)]}


def _build_graph():
    builder = StateGraph(AgentState)
    builder.add_node("parse_jd", parse_jd_node)
    builder.add_node("extract_requirements", extract_requirements_node)
    builder.add_node("search_resumes", search_resumes_node)
    builder.add_node("rank_candidates", rank_candidates_node)
    builder.add_node("generate_report", generate_report_node)
    builder.add_node("human_feedback_loop", human_feedback_loop_node)

    builder.add_edge(START, "parse_jd")
    builder.add_edge("parse_jd", "extract_requirements")
    builder.add_edge("extract_requirements", "search_resumes")
    builder.add_edge("search_resumes", "rank_candidates")
    builder.add_edge("rank_candidates", "generate_report")
    builder.add_edge("generate_report", "human_feedback_loop")
    builder.add_edge("human_feedback_loop", END)

    return builder.compile()


matching_agent = _build_graph()


def build_initial_state(user_input: str, previous_state: AgentState | dict[str, Any] | None = None) -> AgentState:
    base = previous_state or {}
    return AgentState(
        messages=base.get("messages", []) + [HumanMessage(content=user_input)],
        conversation_history=base.get("conversation_history", []),
        current_query=user_input,
        intent=base.get("intent", "match"),
        job_description=base.get("job_description", ""),
        requirements=base.get("requirements", {}),
        previous_requirements=base.get("previous_requirements", {}),
        all_resumes=base.get("all_resumes", []),
        search_results=base.get("search_results", []),
        top_candidates=base.get("top_candidates", []),
        report=base.get("report", {}),
        ranking_changes=[],
        feedback=user_input,
        final_response="",
    )


def run_turn(user_input: str, previous_state: AgentState | dict[str, Any] | None = None) -> AgentState:
    state = build_initial_state(user_input, previous_state)
    return cast(AgentState, matching_agent.invoke(state))


if __name__ == "__main__":
    session_state: AgentState | None = None

    session_state = run_turn("Find me candidates with React and 3+ years experience", session_state)
    print(session_state["final_response"])

    session_state = run_turn("Compare the top 3 matches side by side", session_state)
    print("\n" + session_state["final_response"])
