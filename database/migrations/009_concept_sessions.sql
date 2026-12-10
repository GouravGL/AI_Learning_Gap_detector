CREATE TABLE IF NOT EXISTS concept_sessions (
    session INTEGER PRIMARY KEY REFERENCES practice_sessions(id) ON DELETE CASCADE,
    settings TEXT NOT NULL, level INTEGER NOT NULL CHECK(level BETWEEN 1 AND 3),
    level_since INTEGER NOT NULL DEFAULT 0, lesson_seen INTEGER NOT NULL DEFAULT 0,
    deadline TEXT, finish_reason TEXT, transition TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS concept_exposures (
    session INTEGER NOT NULL REFERENCES concept_sessions(session) ON DELETE CASCADE,
    position INTEGER NOT NULL, question TEXT NOT NULL REFERENCES questions(id),
    level INTEGER NOT NULL, reason TEXT NOT NULL,
    PRIMARY KEY(session,position), UNIQUE(session,question)
);
CREATE TABLE IF NOT EXISTS generated_practice (
    question TEXT PRIMARY KEY REFERENCES questions(id), fingerprint TEXT NOT NULL,
    method TEXT NOT NULL, validation TEXT NOT NULL, approval TEXT NOT NULL
);
