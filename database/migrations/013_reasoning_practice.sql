CREATE TABLE IF NOT EXISTS session_compositions (
    session INTEGER NOT NULL REFERENCES practice_sessions(id) ON DELETE CASCADE,
    question TEXT NOT NULL REFERENCES questions(id),
    method TEXT NOT NULL,
    PRIMARY KEY(session,question)
);
CREATE TABLE IF NOT EXISTS numeric_responses (
    response INTEGER PRIMARY KEY REFERENCES responses(id) ON DELETE CASCADE,
    entered TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS question_views (
    session INTEGER NOT NULL REFERENCES practice_sessions(id) ON DELETE CASCADE,
    question TEXT NOT NULL REFERENCES questions(id),
    PRIMARY KEY(session,question)
);
