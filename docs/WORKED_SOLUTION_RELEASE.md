# Question accuracy and worked solutions

This historical checkpoint predates the [Question Diversity release](QUESTION_DIVERSITY_RELEASE.md).

## Root causes

The answer to the reported question was already correct. The original Python lesson printed a topic-level definition, the template's phrase about a parameter, and the final output. It displayed a recorded trace without explaining how the quotient and remainder were derived. On wrong numerical choices, a generic distractor tag and a computed distance from the key took the place of reasoning. The screen showed overlapping versions of the same material. Some practice topics also had too few independent families at a single difficulty to offer a follow-up.

Generated lessons now read item-specific derivations from the offline-verified manifest. The app checks the item fingerprint and the derivation structure. The tutor, source-line and choice explanations, and LangGraph and native adapters use the same evidence. Authored numerical formulas are checked against separate keys in the build. Trusted C and Python programs and SQLite queries run only in the offline verification commands. Runtime teaching does not run submitted code. The interface shows the selected and correct choices, pertinent feedback, the worked steps, an example and independent practice. The reported item has a separate floor-division prediction with a checked answer. When an independent question at the original level is unavailable, general follow-up selects the nearest fresh level and displays it. Explicit requests for a harder or easier follow-up keep their direction.

## Before and after across subjects

| Subject and case | Previous explanation | Updated reasoning |
| --- | --- | --- |
| C, index update at input 5 | “Update slot one using slot zero, then add the unchanged last slot.” | Start with [5, 2, 4]. Add a[0] to a[1], changing 2 to 7. Index 2 still holds 4, so the print expression gives 11. |
| Python, negative divmod | “The quotient is one below minus the parameter.” | Multiplication gives 15 and addition gives 16. Negation gives −16. Dividing by 3 falls between −6 and −5, so floor division gives −6 and truncation toward zero would give −5. The remainder is 2 because 3 × (−6) + 2 = −16. Print (−6) − 2 = −8. The selected 5 appears in the input expression. |
| DBMS, left join | “The unmatched key contributes a NULL replaced with four.” | Key 1 matches values 5 and 1. Key 2 survives the left join with a NULL, and COALESCE supplies 4. SUM returns 5 + 1 + 4 = 10. |
| Machine Learning, squared error | “Compare the old squared errors n² and 1 with the new squared errors (n−1)² and 4.” | At input 5, the old squared loss is 25 + 1 = 26. After subtracting one from both predictions, residuals are 4 and −2, and loss is 16 + 4 = 20. The reduction is 6. |
| Computer Networks, receive window | “Subtract the remaining n−2 in-flight packets from n+1.” | The ACK reduces 5 in-flight packets to 3. The receive window is 6 and the congestion window is 8. The smaller window governs, so 6 − 3 = 3 more packets can be sent. |

## Audit and verification

- Checked 1,749 active/generated question records and constructed all 6,996 possible choice explanations. Key, selected option, and lesson alignment checks passed. The 1,156 published keys comprise 464 compiled C programs, 150 executed Python examples, 150 executed SQL examples, 240 independently calculated numerical answers, and 152 authored qualitative references.
- All 593 generated variants, spanning 133 template IDs and 124 grouped instructional families, have worked steps in the manifest. Verification comprises 315 executed program/query cases, 150 worksheet calculations, 78 independently checked applied cases and 50 authored truth-set cases. Existing item IDs, fingerprints and answers match the prior manifest. The audit identified no incorrect shipped key requiring quarantine. Existing discrepancy handling was retained. Historical answers and existing databases were preserved.
- Fifteen reference lessons passed 135 criteria. A mobile Chrome session graded the reported choice 5 as wrong, displayed the −8 derivation, checked a separate prediction, and graded a fresh Medium follow-up when no independent Hard item remained. Five subjects and all three levels completed the incorrect-answer and fresh-practice browser workflows.
- Ollama was used locally with the installed llama3 model. It selected from validated teaching statements, and the Chrome run exercised cancellation, contextual replies and review recovery. Provider failure and offline fallback were covered. The model does not determine grades or invent intermediate calculations. Live hosted inference was not exercised or activated.
- Automated checks detect missing, repeated and unresolved steps and verify keys and supported computations. They cannot certify all legacy explanations, distractor intent, classroom fit or the clarity of individual sentences. Older published C and SQL explanations vary in detail. The reference set is synthetic and independent educator sign-off remains outstanding.

[Choice coverage](educational-verification/feedback.json) · [Published key checks](educational-verification/published.json) · [Reference lessons](educational-verification/lessons.json) · [Reported browser case](educational-verification/divmod.json) · [Local Ollama browser run](educational-verification/ollama-browser.json)

The final SQLite and PostgreSQL regression suite passed **360 tests** with zero failures or skips in **90.24 seconds**. All 15 subject-by-difficulty browser journeys passed on the release code. The redesigned app is available on local port 8530, connected to the original project database. [Five-subject browser evidence](educational-verification/all-subjects-browser.json)

## Source changes

Reviewed question cases, claims, investigations, reference manifests, generation and fingerprint checks, content validation, grading and the independent-practice selector. Updated the solution authoring and verification code in datasets/solution_steps.py and scripts/verify_concept_cases.py, the manifest, tutor assembly and clarification in ai/ and agents/teaching.py, follow-up selection in engine/tutoring.py, and learner rendering in frontend/teaching.py and frontend/student.py. Regression and browser tests cover the corrected pathways. No schema migration or new feature was required.
