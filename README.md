# AI Learning-Gap Detector

A learner can pass a computing quiz while still struggling with a prerequisite, such as distinguishing a missing database value from zero. This Python application tracks evidence by concept, suggests what to practise next, and checks whether the learner can apply it independently. The interface is labelled **AI Skill-Gap Detector**.

## Learning objectives and features

- **Find specific gaps.** Diagnostics cover 28 concepts in C, Python, database management systems, machine learning and computer networks. Each result shows how much evidence supports it.
- **Practise the next skill.** Choose a topic, difficulty and session length. The selector considers prior mistakes, prerequisites and previously seen reasoning patterns. A shortage message explains when fewer distinct questions are available.
- **Understand a mistake.** Guided practice provides worked steps, examples and follow-up questions. The tutor retrieves curriculum material and can use local Ollama inference. A verified offline path supports learning without a model service.
- **Verify and retain mastery.** Independent assessments save each submission and advance automatically. Separate held-out challenges and delayed checks track mastery. Guests can try the application and convert their progress into a registered account.

![A synthetic learner answering a Python question in guided practice](docs/screenshots/guided-practice.png)

[View the guest and sign-in screen](docs/screenshots/welcome.png)

## Run locally

Install Python 3.12. From a clone of this repository, use the commands for your operating system. The setup script creates a virtual environment, installs the constrained dependencies and initializes SQLite. Existing installations should back up their database before upgrading.

**macOS**

```sh
sh setup_macos.sh
sh start_macos.sh
```

**Windows Command Prompt**

```bat
setup_windows.bat
start_windows.bat
```

Open [the local application](http://127.0.0.1:8502/) and choose **Continue as guest** or **Create account**. Local progress is stored in `runtime/learning.sqlite3`. Registered progress follows the account across devices connected to the same instance. To select deterministic offline teaching explicitly, set `LEARNING_GAP_AI_PROVIDER=offline` in the process environment before launching. Optional local generation uses `LEARNING_GAP_AI_PROVIDER=ollama` and `LEARNING_GAP_OLLAMA_MODEL` with a model already installed in Ollama.

## Architecture and methodology

Streamlit handles the learner interface. Python services grade answers, rank fresh questions, evaluate prerequisite evidence and update progress in SQLite or PostgreSQL. The tutor uses a bounded teaching workflow with a LangGraph adapter and a Python fallback. NumPy, SciPy and scikit-learn support scoring and evaluation. Pydantic validates structured inputs and model responses.

The learning engine tracks first attempts, recent difficulty-weighted accuracy, a Wilson interval and a Bayesian Knowledge Tracing estimate. A repeated reasoning family contributes limited evidence. Independent verification controls certification. A local or opted-in hosted model can propose a practice task. A separate subject model checks its answer before it is offered. [Architecture and module map](docs/ARCHITECTURE.md)

## Testing and verified results

Activate the environment created by setup (`source .venv/bin/activate` on macOS or `.venv\Scripts\activate.bat` in Windows Command Prompt), then run the commands below.

```sh
python -m pip install -r requirements-dev.txt
python -m pip check
python -m pytest -q
python -m evaluation.research
python -m evaluation.tracing
```

PostgreSQL integration cases require `LEARNING_GAP_TEST_POSTGRES` to point to a dedicated, disposable test database. Core tests use temporary data. The browser checks use Playwright with Chrome or Chromium.

| Question Diversity release check | Observed result |
| --- | --- |
| Regression with PostgreSQL enabled | 363 tests passed, 0 failed. Application module line coverage was 87.8%. |
| Offline question diversity | 6,295 graded items across 420 requested sessions. No within-session repeats were detected by the family, code-structure and wording checks. |
| Concept and difficulty coverage | All 84 combinations delivered 20 distinct questions. Ten combinations could supply 30. |
| Browser workflows | 84 guided sessions and 420 submissions, plus five extended subject journeys covering feedback, mastery and persistence. |
| Independent evaluation | The reference checks cover 10,080 bounded subject observations. On synthetic tracing sequences, BKT obtained a held-out Brier score of 0.203 across 217 predictions. |

The engineering checks use synthetic accounts and fixtures. Difficulty calibration, misconception labels and learning gains still require independent study with learners and educators. The finite offline catalog can exhaust fresh questions during long sessions. Future work includes an educator-reviewed difficulty study and broader concept coverage where that study finds gaps. [Academic evaluation and limitations](docs/EVALUATION.md)

[Question Diversity results and examples](docs/QUESTION_DIVERSITY_RELEASE.md) · [Publication verification](docs/skill-gap-verification/publication-checks.json)
