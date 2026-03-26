# Test Scenarios

## Scenario 1: Base Matching Request
1. User: "Find me candidates with React and 3+ years experience"
2. Agent behavior: parses JD, extracts requirements, screens up to 100 resumes, ranks top 10.
3. Expected output: ranked candidates plus final top 3 recommendations.

## Scenario 2: Requirement Refinement Mid-Conversation
1. User (follow-up): "Also add TypeScript and AWS"
2. Agent behavior: updates requirements and re-ranks candidates.
3. Expected output: ranking-change explanation and refreshed shortlist.

## Scenario 3: Side-by-Side Comparison
1. User: "Compare the top 3 matches side by side"
2. Agent behavior: invokes `compare_candidates` tool on current shortlist.
3. Expected output: per-candidate covered criteria and gaps.

## Scenario 4: Ranking Explainability
1. User: "Why did John rank higher than Jane?"
2. Agent behavior: compares top candidates and explains score differences with strengths and gaps.
3. Expected output: explicit rationale tied to must-have coverage and score delta.

## Scenario 5: Interview Screening Questions
1. User: "Generate screening questions for the top candidate"
2. Agent behavior: invokes `generate_interview_questions(candidate_id)`.
3. Expected output: 5 interview questions for round-2 screening.

## Scenario 6: Borderline Candidate Coaching
1. User: "Show me who is borderline and how they can improve"
2. Agent behavior: extracts borderline candidates from ranked set.
3. Expected output: improvement suggestions tied to missing requirements.
