# Architecture

The application serves individual learners through a Streamlit process and a relational database. A single authenticated learner identity scopes attempts, feedback, tutor tools and reports. SQLite supports a local installation. PostgreSQL supplies persistent shared storage for a hosted instance.

```mermaid
flowchart TD
  Browser[Learner browser] --> UI[Streamlit interface]
  UI --> Learning[Assessment and practice services]
  UI --> Tutor[Scoped tutor and teaching workflow]
  Learning --> Sources[Reviewed bank and practice candidates]
  Sources --> Grade[Independent validation and grading]
  Grade --> Database[(SQLite or PostgreSQL)]
  Grade --> Evidence[Concept evidence and revision priorities]
  Evidence --> Database
  Tutor --> Resources[Curriculum retrieval and released answers]
  Tutor --> Model[Optional model provider]
  Model --> Validator[Structured output validation]
  Validator --> Tutor
  Sources --> Author[Optional structured question author]
  Author --> Model
  Author --> Grade
```

## Follow one answer

1. The learner starts a session for selected concepts, difficulty and mode. The service filters candidate questions by availability, exposure and family similarity. Independent checks draw from reserved pools.
2. The browser submits a question ID, response and optional confidence. The server checks ownership, session state, question identity and the grading reference. Submission records, tracing evidence and session advancement share a database transaction.
3. The engine updates concept evidence. It computes a Wilson interval over first attempts and weights recent scores by difficulty. Under the default policy, gap detection requires at least five distinct evidence items, three patterns and two errors. A Bayesian tracker updates the probability of knowing the concept from observation and learning transitions.
4. A recurring tagged mistake can trigger a follow-up about a misconception. Prerequisite order provides a revision sequence. These are educational hypotheses, and the app withholds a gap classification when evidence is insufficient.
5. Independent assessments immediately advance and reveal results on completion. Guided practice can explain the submitted choice, retrieve examples and answer follow-ups. The teaching workflow runs bounded steps and validates generated output. The signed-in learner’s durable workflow cursor can resume after interruption.
6. A fresh independent challenge checks mastery. A successful verification schedules a separate retention check. The default interval is seven days. The policy and statistical thresholds are recorded in `config.toml`.

## Read the code

| Module | Responsibility |
| --- | --- |
| `app.py`, `frontend/` | Registration, guest entry, dashboards, question forms, tutor conversations and progress reports |
| `engine/learning.py`, `engine/concept_sessions.py` | Transactional grading, assessment order and configurable practice |
| `engine/question_diversity.py`, `datasets/` | Family grouping, duplicate detection, reviewed questions, executable subject models and independent reference calculations |
| `engine/scoring.py`, `engine/tracing.py`, `engine/insights.py` | Evidence thresholds, Wilson intervals, BKT and prerequisite reasoning |
| `agents/`, `ai/` | Scoped tools, curriculum retrieval, verified worked examples, bounded orchestration and optional provider integration |
| `database/`, `database/migrations/` | Database access, schema initialization, migrations and account ownership |
| `evaluation/`, `tests/`, `scripts/` | Research comparators, synthetic labels, regression tests and browser workflow checks |

## Model and data boundaries

The model can select or compose educational content within a structured schema. For authored practice, the deterministic compiler checks the domains, constraints and answer using independent calculations. It refuses invalid or ambiguous problems. Formal mastery and retention use held-out evidence. During an active independent assessment, the app withholds the answer key and restricts feedback.

The release includes executable source, reviewed curriculum and synthetic research fixtures. A new installation creates its own private runtime database. Keep live learner records, populated configuration and database backups outside the repository.
