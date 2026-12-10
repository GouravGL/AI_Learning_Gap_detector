# Question diversity and validation release

Verified locally on December 10, 2026, using synthetic learner accounts. The comparison uses the preceding assessment-navigation ZIP and the same grading service entry points. The [verification data](skill-gap-verification/question-diversity.json) includes all 420 paired sessions, their formats, follow-on results, browser records, worked examples and coverage totals.

## What changed

The old picker could count several IDs for a single parameterized calculation. Family labels split some equivalent operations, exposure checks often compared question IDs, and selection tie-breaks favored the same part of the bank. The former AI planning hook recommended predefined families. Fixed-level filtering passed the audit, including before the redesign.

The new selector combines reviewed items, executable subject models and eligible model-authored problems. It filters previous exposure and candidate-to-candidate overlap before advertising capacity. The comparison uses exact wording, instructional family aliases, Python syntax trees, normalized C and SQL tokens and word-trigram similarity. The wording check removes a common scenario description and normalizes numbers before comparing different families. Selection then balances question formats, objectives, prior mistakes and prerequisites. Unanswered exposures count across sessions. A learner can explicitly revisit a missed family through Retry Incorrect Concepts.

Easy tasks include naming a quantity, tracing its inputs, identifying an example and a direct calculation. Medium tasks add ranking, reversing a rule, diagnosing an incorrect record, checking statements and comparing changes. Hard tasks include distinguishing experiments, binding constraints, minimax regret, noisy measurements, recovering a batch mixture, finding dominated designs and calibrating a scale. The level follows the operation. Each of the 28 topics has its own measured quantities and reference implementation.

## Measured offline results

Each of 28 concepts was tested at three levels and five requested lengths. Every delivered question was opened, checked against its stored reference and graded. A fresh synthetic learner started each matrix session. The 20-question learner immediately requested five more at the same level and topic.

| Measurement | Previous | Current |
| --- | ---: | ---: |
| Questions delivered | 3,470 | 6,295 |
| Exact prompt repeats | 0 (0.0%) | 0 (0.0%) |
| Repeated instructional families | 2,378 (68.5%) | 0 (0.0%) |
| Near-identical wording or code structure | 2,361 (68.0%) | 0 (0.0%) |
| Repeated by any detector | 2,388 (68.8%) | 0 (0.0%) |
| Distinct families observed across the complete matrix | 216 | 2,101 |
| Distinct format labels observed | 19 | 29 |
| Five-question continuations fulfilled | 2/84 | 47/84 |
| Previously exposed families among delivered continuation questions | 10/10 | 0/235 |

| Requested | Previous sessions delivering that many distinct families | Current sessions delivering that many distinct families |
| ---: | ---: | ---: |
| 5 | 4/84 | 84/84 |
| 10 | 0/84 | 84/84 |
| 15 | 0/84 | 84/84 |
| 20 | 0/84 | 84/84 |
| 30 | 0/84 | 10/84 |

Fresh eligible families per concept ranged from 20–25 on Easy, 22–29 on Medium and 21–35 on Hard. Each 20-question session displayed 5–13 format labels. Where 30 were unavailable, the app offered 20–29 fresh questions. More Questions reports the available count when it cannot fill the requested continuation.

One family represents an instructional operation applied to a subject-specific quantity, such as ranking join cardinalities or finding a transcription error. Counts exclude changes to operands and names. A metric crosses the detector threshold at 84% Jaccard word-trigram similarity, or when a normalized code structure matches. An observed zero applies to the specified checks and test sessions. Human disagreement about whether two tasks feel similar remains possible.

## Before-and-after examples

The verification data contains the complete prompts, correct answers and stored explanations for these delivered questions.

**Previous Python Hard**

What integer does this Python program print?

```python
q, r = divmod(-(3 * 3 + 1), 3)
print(q - r)
```

The answer is -6.

**Previous Python Hard**

What integer does this Python program print?

```python
q, r = divmod(-(4 * 3 + 1), 3)
print(q - r)
```

The answer is -7.

**Python Hard**

Python 3 processes a negative balance -n and a positive group size k. All inputs are integers.

Smaller **floor quotient** is better. Plan P gives A or B under conditions 1 or 2. Plan Q gives C or D under the same two conditions. Within a condition, regret equals a plan’s reading minus the better plan’s reading. What is the smallest achievable **worst-case regret** when one plan must be chosen in advance?

- Case A: n = 8, k = 2
- Case B: n = 12, k = 4
- Case C: n = 6, k = 5
- Case D: n = 11, k = 3

Measurement definitions: **Floor quotient** — The quotient rounded toward negative infinity.

The answer is 1. Compute floor quotient with (-n) // k. In case order A through D the readings are [-4, -3, -2, -4]. The better readings in conditions 1 and 2 are [-4, -4]. Subtract these within their own conditions. The worst regrets for P and Q are [1, 2]. The smaller of them is 1.

**C Medium**

A C array has n + k int elements. Its first n elements are initialized to 7 and its remaining k elements to 0. In this exercise sizeof(int) is 4.

Rank the four cases by **capacity**, largest first. Tied cases share a rank. What is the rank of case A (one plus the number of strictly larger readings)? The number of element slots in the array.

- Case A: n = 6, k = 5
- Case B: n = 9, k = 1
- Case C: n = 11, k = 4
- Case D: n = 7, k = 3

The answer is 2. Capacity: The number of element slots in the array. For n = 6, k = 5, apply n + k; the result is 11. In order A through D, n + k gives [11, 10, 15, 10]. 1 readings exceed A's 11. Counting them gives rank 2.

**DBMS Medium**

Customers comprise n customers with exactly two orders each, plus k customers with no orders. Every order belongs to one customer and its ID is non-NULL.

A test log claims to record **inner join rows**. Rows containing an actual customer-order match. Which row needs correction?

- A: n = 7, k = 3 → 14
- B: n = 10, k = 4 → 20
- C: n = 3, k = 4 → 3
- D: n = 6, k = 1 → 12

The answer is C. Inner join rows: Rows containing an actual customer-order match. For n = 7, k = 3, apply customers INNER JOIN orders on customer ID; the result is 14. Row C reported 3, the value for distinct matched customers; the correct reading is 6. The other three rows agree with the rule.

**ML Easy**

A binary classifier yields n true positives, k false positives, 2 false negatives and 3 true negatives. Positive is the class of interest.

Consider the rule for **predicted positives**, `TP + FP`. Over the allowed inputs (n from 1 to 12, k from 1 to 6), which inputs can change this result when varied separately?

The answer is Both inputs. The quantity is computed using TP + FP. Keep k=1. Changing n from 1 to 2 changes the result from 2 to 3. Keep n=1. Changing k from 1 to 2 changes the result from 2 to 3.

**Networks Hard**

A store-and-forward path has n identical links. Sending one packet takes k milliseconds per link; each link adds 2 milliseconds of propagation. No queueing or processing delays.

Select the case with the smallest **serialization total**, subject to **propagation total ≤ 20**.

- Case A: n = 10, k = 4
- Case B: n = 6, k = 6
- Case C: n = 12, k = 1
- Case D: n = 6, k = 4

Measurement definitions: **Serialization total** — Time spent transmitting one packet at all links, in ms. **Propagation total** — Time in propagation across this path, in ms.

The answer is D. Serialization total: Time spent transmitting one packet at all links, in ms. For n = 10, k = 4, apply n*k; the result is 40. The limit leaves cases A, B, D. Among those cases the objective values are 40, 36, 24; the unique minimum is 24 in D.

## Live model and offline behavior

In Chrome, local Ollama (qwen2.5:3b) supplied 3 of six graded Python items across Easy, Medium and Hard. The rest used verified offline content. Each level included an actual More Questions continuation. The account kept the topic and level, received a different family and saved one grade and BKT trace for each item. The JSON records the exact source and prompt for all six.

The model authors a bounded query over four original records. It chooses two subject measurements, a comparison, an aggregation and a pivot. The student sees the domain-specific question compiled from that query. The model receives the objective, prior task patterns, recent question excerpts, mistakes, aggregate performance and known gaps. A separate domain replay checks the result. Invalid, indistinct or unavailable model output falls back to the reviewed pool. No generated code is executed. Generated practice stays outside independent mastery and retention pools.

Local generation uses LEARNING_GAP_AI_PROVIDER=ollama and LEARNING_GAP_OLLAMA_MODEL. Production defaults to offline. Hosted question authoring requires the hosted provider, its HTTPS endpoint, model and server-side key, plus LEARNING_GAP_QUESTION_HOSTED=1. Only the mocked hosted path was exercised. All live inference in this release used local Ollama.

## Requirements and verification

| Requirement | Implementation and verification |
| --- | --- |
| Deployment and local startup | Community Cloud controls the server address and port. The macOS and Windows launchers use `127.0.0.1:8502`. [Launcher regression tests](../tests/test_launcher.py) cover the shared configuration and both launchers. |
| 1. Investigate repetition | The previous ZIP reproduced numeric variants and repeated families. The matched matrix above isolates the selection problem from fixed-level filtering. |
| 2. LLM-assisted generation | Question author and provider adapters produce a compositional query. Real Ollama, malformed output, explicit hosted opt-in, unavailable provider and deterministic fallback were exercised. |
| 3. Difficulty | Separate cognitive operations at each level and scaffolds for demanding Easy calculations. Each fixed-level delivery was checked. Empirical learner difficulty requires representative student outcomes. |
| 4. Formats | The matrix records each format by session. Typed numerical answers, MCQ, multiple answer, paired truth judgments, tracing, error diagnosis, application and analysis are available according to the concept. |
| 5–6. Family breadth and novelty | Reviewed practice and 2,300 executable offline compositions across all concepts. Distinct family, exact wording, normalized code, lexical similarity and persistent exposure checks run before selecting items. |
| 7. Independent validation | All 10,080 bounded subject readings were checked against independent reference implementations. A separate test independently recomputed answer keys for every offline composition. Regrading checks questions, answers, explanations and options against the reference and rejects tampering. |
| 8. Explanations | Each new task provides a verified derivation, choice rationale, its own inputs and results, a worked example and a follow-up. Tests checked multiple explanatory steps and uniqueness. Browser journeys exercised mistakes, another explanation, conversational follow-up and transfers. No external educator panel has rated teaching quality. |
| 9. More Questions | The same account requested five additional questions immediately after its 20-item test. UI journeys also covered rejected oversize requests and successful continuations. The provider can supply validated tasks when offline stock is low. |
| 10. Subjects | Five subjects and all 28 concepts. The 84 complete browser sessions are itemized in the verification data. |
| 11. Navigation | Subject, concept, difficulty and count are on the main practice form. Optional learning settings include mode and model use. Independent assessments advance on submit. Guided sessions keep discussion before progressing. |
| 12. Testing | Before-and-after graded service matrix, independent reference tests, local live-provider Chrome checks, complete browser journeys and PostgreSQL restart verification. |
| 13. Existing scope and data | Three additive tables record numerical entries, displayed items and question provenance. Migration tests exercise preservation. The public seed contains curriculum and zero learner records. |

## Execution results

- Full regression suite with PostgreSQL enabled: 363 passed in 138.64s (0:02:18). Line coverage was 87.8% (4,831 of 5,504 executable lines) across agents, AI, database, datasets, engine and frontend.
- Chromium completed 84 five-question guided sessions (420 submissions) with three parallel browser workers. It checked the first, intermediate and final items, guided feedback, level and format.
- Five extended subject journeys completed 120 responses and 40 tutor turns on mobile, tablet and desktop viewports. Each included continuation, independent mastery and a fresh process login. The measured complete journeys took 20.5–45.2 seconds locally.
- A PostgreSQL guest completed a six-question independent assessment including refresh, created an account and recovered all six responses after a server restart.
- The separate PostgreSQL load check exercised 5, 10, 25 and 50 simultaneous synthetic users. At 50, all 50 started a diagnostic, submitted one answer and passed the ownership check. Median time was 259.12 ms and p95 was 279.76 ms. End-to-end concurrent browser testing used three workers. Maximum production capacity was not measured.
- Deployment instructions are provided in [the hosting guide](DEPLOYMENT.md). The checked workflows ran locally.
