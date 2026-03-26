import pandas as pd
import streamlit as st

from matching_agent import run_turn


st.set_page_config(page_title="Agentic Profile Matching", page_icon="🤝", layout="wide")
st.title("🤝 Agentic Profile Matching")
st.caption("LangGraph workflow: Parse JD -> Extract Requirements -> Search -> Rank -> Report -> Human Feedback")

if "chat" not in st.session_state:
    st.session_state.chat = []

if "agent_state" not in st.session_state:
    st.session_state.agent_state = None

for message in st.session_state.chat:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])


prompt = st.chat_input("Try: 'Find me candidates with React and 3+ years experience'")
if prompt:
    st.session_state.chat.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    state = run_turn(prompt, st.session_state.agent_state)
    st.session_state.agent_state = state

    assistant_text = state.get("final_response", "No response generated.")
    st.session_state.chat.append({"role": "assistant", "content": assistant_text})

    with st.chat_message("assistant"):
        st.markdown(assistant_text)

        report = state.get("report", {})
        if report.get("top_matches"):
            st.markdown("### Ranked Candidates")
            view = [
                {
                    "name": item["name"],
                    "score": item["score"],
                    "recommendation": item["recommendation"],
                    "reasoning": item["reasoning"],
                }
                for item in report["top_matches"]
            ]
            st.dataframe(pd.DataFrame(view), use_container_width=True)

        if report.get("comparison"):
            st.markdown("### Comparison")
            st.dataframe(pd.DataFrame(report["comparison"]), use_container_width=True)

        if report.get("interview_questions"):
            st.markdown("### Interview Questions")
            for name, questions in report["interview_questions"].items():
                st.markdown(f"**{name}**")
                for q in questions:
                    st.write(f"- {q}")


with st.sidebar:
    st.subheader("Current State")
    if st.session_state.agent_state:
        safe_view = {
            "intent": st.session_state.agent_state.get("intent"),
            "job_description": st.session_state.agent_state.get("job_description", "")[:300],
            "requirements": st.session_state.agent_state.get("requirements", {}),
            "ranking_changes": st.session_state.agent_state.get("ranking_changes", []),
            "top_candidates": [
                {"name": c["name"], "score": c["score"], "decision": c["recommendation"]}
                for c in st.session_state.agent_state.get("top_candidates", [])[:5]
            ],
        }
        st.json(safe_view)
    else:
        st.info("No state yet. Start by entering a job requirement.")
