# AI Skill-Gap Detector · Release report

This historical report covers the individual-workspace and continuous-assessment releases. See the [current Question Diversity results](QUESTION_DIVERSITY_RELEASE.md).

## Continuous assessments · December 10, 2026

Independent assessments advance on submission and open results after the final question. The form resets answer and confidence for each new item. Guided practice retains the explanation, discussion and follow-up before advancing. A registered learner who refreshes signs back in to return to the assessment. Guests can refresh an assessment in the same tab while their session is valid and browser storage is available. My Progress downloads the PDF directly.

Five Chrome diagnostics completed 77 questions with one response, one BKT trace and one grading workflow per question. Checks included a blank submission, double-click, stale second tab, progress bar values, no interim feedback and final results. A separate mobile guided journey recorded eight tutor turns and 24 responses. Production-mode PostgreSQL verified guest recovery, results after refresh, PDF download and six responses after restart. All 328 regression tests passed. Migration 012 adds the guest recovery table.

## Individual learning

The application now has one sign-in form, direct registration and immediate guest access. The five sections are Dashboard, Learn & Practice, Skill-Gap Assessment, AI Tutor and My Progress. Registration keeps guest progress on the same account ID. My Progress adds a subject summary while keeping concept evidence, mastery, retention, history and reports. Password recovery by email remains unavailable. A browser refresh can require sign-in again, and data stays with the account.

The live application no longer imports or serves the teacher, classroom, curriculum-management or administrator interfaces. The old portal source, operator account-provisioning commands, classroom publication, invitation and approval services were removed from the release. Direct requests to start a retired classroom assessment fail at the service boundary. The operator-only import CLI validates catalog consistency, prerequisite cycles, reviewed references, distinct stems and item mappings. Validated procedural questions are still selected and graded by the existing generator. Unverified model proposals do not enter the shared bank or mastery pool.

## Migration and preservation

Migration 011 records legacy staff roles and converts valid accounts into individual learners. Previous staff sessions must sign in again. Retired records remain in the backed-up historical tables, and curriculum and existing assignments retain their data and access scope. Existing in-progress assigned sessions can finish. If a former owner deletes their account, a de-identified row preserves their archived foreign-key references. Previously privileged demo identities remain unavailable in production.

Synthetic migration tests exercised staff conversion, former-privilege denial, archive retention and account deletion. A separate PostgreSQL installation passed registration and restart through the browser.

## Assessment and teaching

The release retains the five subjects, 28 concepts, 1,156 published items and 593 verified generated forms. It keeps the prior computed keys, worked derivations, answer-choice checks, confidence intervals, BKT, misconception detection, prerequisite recommendations, adaptive practice, formal mastery and retention. No answer keys or question records were replaced. The deterministic assessment workflow keeps its durable step order and avoids compiling a parallel orchestration graph for each grade. LangGraph remains available for the teaching pipeline with a native fallback. Local Ollama and optional cloud settings remain supported. The redesigned browser tests exercised offline teaching, and the regression suite exercised provider fallback. Live model availability was last checked in the preceding worked-solution release. [Question coverage](CONCEPT_BANK_COVERAGE.md) · [Worked explanations](WORKED_SOLUTION_RELEASE.md)

## Measured results

The preceding checkpoint passed 360 tests. The individual-workspace suite passed 326 tests in 50.65 seconds with no failures or skips. Removed institutional workflows and their test cases are archived in the workspace checkpoint. Individual security, grading and persistence tests were retained or retargeted. New tests cover staff retirement, profile deletion with preserved foreign keys, and vetted CLI imports.

Five complete Chrome journeys used widths 360, 390, 768, 1366 and 1920. Each finished 24 responses, eight teaching turns, fresh follow-up practice and independent mastery. Each saved pending retention, reopened all five learner pages and recovered progress after a new process. The isolated PostgreSQL browser run exercised a diagnostic with incorrect answers, skill-gap guidance, guest-to-account conversion, personal report download and six recovered responses after restart. It measured startup at 2.06 seconds and restart at 0.72 seconds. [Subject journeys](skill-gap-verification/subjects-browser.json) · [PostgreSQL browser run](skill-gap-verification/postgres-browser.json)

| Synthetic SQLite service, median of 12 | Earlier release | Individual release |
| --- | ---: | ---: |
| Question selection and session start | 1.569 ms | 1.546 ms |
| Grading and durable workflow | 13.257 ms | 8.700 ms |
| Offline tutor reply | 1.828 ms | 1.932 ms |
| Dashboard data | 0.623 ms | 0.574 ms |

Fresh SQLite initialization in the same benchmark was 57.876 ms before and 59.329 ms after. These are local measurements, and small timing differences are sensitive to machine load. pytest and pypdf moved from runtime to developer dependencies. [Performance samples](skill-gap-verification/performance.json)

## Delivery limits

The source distribution includes the sanitized curriculum seed, source, tests, migrations and deployment configuration.

Public deployment needs an authorized source repository and Render and persistent PostgreSQL workspaces. No paid infrastructure was activated and no public HTTPS URL was verified. Physical devices, native Windows, live hosted inference and exhaustive interaction combinations remain unverified. [Deployment steps](DEPLOYMENT.md)
