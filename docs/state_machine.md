# LangGraph State Machine Diagram

```mermaid
graph TD
    START((START)) --> ParseJD[Parse JD]
    ParseJD --> ExtractReq[Extract Requirements]
    ExtractReq --> SearchResumes[Search Resumes]
    SearchResumes --> RankCandidates[Rank Candidates]
    RankCandidates --> GenerateReport[Generate Report]
    GenerateReport --> HumanFeedback[Human Feedback Loop]
    HumanFeedback --> END((END))

    HumanFeedback -. refinement query .-> ParseJD
```

## Node Responsibilities

- `Parse JD`: Ingests user query/JD and updates conversation history and intent.
- `Extract Requirements`: Builds must-have, nice-to-have, and min-years constraints.
- `Search Resumes`: Initial screening round, top 10 selected from up to 100 resumes.
- `Rank Candidates`: Deep analysis round over top 10 with penalties and bonuses.
- `Generate Report`: Produces final recommendations, comparisons, and explanations.
- `Human Feedback Loop`: Handles re-ranking after user feedback and ends each turn.
