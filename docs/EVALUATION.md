# Academic evaluation

Two research questions guide the evaluation. Can the detector distinguish a likely concept gap from insufficient evidence? How well does a tracing model predict the next response for an unseen learner? Both experiments below use synthetic data. Operational tests separately measure browser behavior and question diversity.

## Concept-level gap agreement

`python -m evaluation.research` reads the bundled synthetic responses and their supplied topic labels. The detector scores distinct evidence with the policy in `config.toml`. The overall-score baseline uses the learner’s first-attempt accuracy and a 70% cutoff. The comparison includes only labels eligible under the detector’s evidence policy.

| Measure | Current fixture result |
| --- | ---: |
| Reviewed learner–concept pairs | 6 |
| Eligible pairs | 2 |
| Abstentions | 4 |
| Coverage | 33.3% |
| Detector true negatives / true positives | 1 / 1 |
| Detector false positives / false negatives | 0 / 0 |

The baseline classified the same two labels correctly. Four abstentions and two scored examples give this fixture little power to compare methods. The labels exercise code paths and provide no estimate of real-world diagnostic accuracy. [Reproduced gap evaluation](evaluation/gap-fixtures.json)

## Knowledge tracing

`python -m evaluation.tracing` generates 36 simulated learners with 32 interactions each over eight concepts. With random seed 42, it assigns entire learners to training (22), validation (7) and test (7). It scores 217 next-response predictions from the test learners after one warm-up answer each. The experimental recurrent DKT model is an evaluation comparator. Live grading uses deterministic answer keys.

| Predictor | Brier score ↓ | Log loss ↓ | ROC AUC ↑ |
| --- | ---: | ---: | ---: |
| Overall score | 0.241 | 0.675 | 0.567 |
| Concept score | 0.223 | 0.638 | 0.674 |
| Bayesian Knowledge Tracing | 0.203 | 0.592 | 0.711 |
| Experimental DKT | 0.246 | 0.685 | 0.495 |

The simulator draws outcomes from latent mastery states with learning transitions, guesses and slips. This design favors a model with related assumptions. The ranking describes this simulation. The next study would need independent student sequences, held-out learners, educator-reviewed labels, and confidence intervals for model differences. [Reproduced tracing evaluation and calibration bins](evaluation/tracing-fixtures.json)

## Educational content and operational evidence

The Question Diversity release tested 28 concepts in five subjects at three difficulty levels. The service requested 5, 10, 15, 20 and 30 items per combination. Across 420 synthetic sessions, the previous release delivered 3,470 items with 2,388 within-session repeats flagged by at least one detector. The current release delivered 6,295 with zero flagged repeats. The definition covers repeated instructional families, normalized code structures and near-identical wording. Human reviewers may group tasks differently.

All 84 combinations provided 20 distinct offline questions. For 30-item requests, 10 combinations supplied the full length and the remainder offered a shorter set. Independent test code checked all 10,080 bounded subject observations. Actual Chrome forms exercised 84 five-question guided sessions. These checks measure behavior and internal consistency. Empirical difficulty and the effect of feedback on later independent performance remain open research questions.

The published screenshots show the learner interface connected to a separate review database. The visible learner and all example interactions are synthetic.
