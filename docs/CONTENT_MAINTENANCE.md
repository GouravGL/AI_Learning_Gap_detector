# Reviewed curriculum and question imports

Use a trusted terminal with access to the intended database. The CLI has no browser endpoint. Make a backup first and test the import against a separate database.

`python -m database import-catalog --db runtime/learning.sqlite3 --catalog curriculum.json` accepts an object with `subjects` and `concepts` lists. Each subject has `id` and `title`. Each concept has `id`, `subject`, `title`, `notes`, `practice`, and a `prerequisites` list of concept IDs. IDs must be new, prerequisites must exist, and the graph must be acyclic. The CLI imports the entire catalog batch in one transaction.

`python -m database import-reviewed --db runtime/learning.sqlite3 --bank questions.json --references reviewed-keys.json` imports a batch of `datasets.bank.Question` records into the practice pool. The separate references object maps item IDs to `answer` and `fingerprint`. Have the reference reviewer work each question independently, then bind the reviewed result to the serialized item using `datasets.concept_generation.signature`. Objective numerical designs include an independently checkable calculation. Existing IDs, families, and duplicate stems are rejected. A mismatch aborts the batch. Meaning-level near-duplicate and correctness review remain operator responsibilities. Practice also supports independently verified model-authored queries and deterministic offline questions. Held-out assessments draw from reviewed independent pools.

The CLI never executes imported programs. To expand the procedural catalog, add repository-authored templates and validate their answers offline. Keep uncertain model suggestions out of the imported bank and formal mastery pools.
