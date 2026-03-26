# Agentic Profile Matching System

## Overview
This project implements a LangGraph-based hiring assistant that supports conversational profile matching, iterative requirement refinement, explainable ranking, and multi-round screening.

## Assignment Coverage

### Part A: Agent Architecture
- `matching_agent.py` implements the required graph:
	- `START -> Parse JD -> Extract Requirements -> Search Resumes -> Rank Candidates -> Generate Report -> Human Feedback Loop -> END`
- Agent state stores:
	- Conversation history
	- Current and previous job requirements
	- Candidate shortlist with detailed reasoning
	- Ranking-change explanations after feedback
- Integrated tools:
	- Milestone 1 file-system tools via dynamic loading from `LLM Assignment/fs_tools.py`
	- Milestone 2 resume corpus integration from the workspace resume directory
	- Additional tools in `tools/recruitment_tools.py`:
		- `extract_requirements(jd)`
		- `compare_candidates(candidate_ids, requirements, resumes)`
		- `generate_interview_questions(candidate_id)`

### Part B: Interactive Features
- `app.py` provides a Streamlit conversational chat interface.
- Supports natural language flows such as:
	- "Find me candidates with React and 3+ years experience"
	- "Compare the top 3 matches side by side"
	- "Why did John rank higher than Jane?"
- Iterative refinement is supported: updated requirements trigger re-ranking and ranking-change summaries.

### Part C: Advanced Capabilities
- Multi-round screening pipeline:
	- Initial screen: top 10 from up to 100 resumes
	- Deep analysis on top 10
	- Final top 3 hire/no-hire recommendations
- Explainability output includes:
	- Strengths and gaps per candidate
	- Match reasoning
	- Improvement suggestions for borderline profiles

## Project Structure
- `matching_agent.py`: LangGraph state machine and per-turn orchestration
- `app.py`: Streamlit chat UI
- `tools/recruitment_tools.py`: Requirement extraction, candidate comparison, interview question generation
- `docs/state_machine.md`: Visual state machine diagram (Mermaid)
- `test_scenarios.md`: 6 scenario-based test flows
- `requirements.txt`: Dependencies

## Run Commands

```powershell
& "d:/Agentic Profile Matching/.venv/Scripts/python.exe" -m pip install -r requirements.txt
& "d:/Agentic Profile Matching/.venv/Scripts/python.exe" matching_agent.py
& "d:/Agentic Profile Matching/.venv/Scripts/python.exe" -m streamlit run app.py
```
