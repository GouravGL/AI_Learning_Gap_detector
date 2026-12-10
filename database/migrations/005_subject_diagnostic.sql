CREATE TABLE IF NOT EXISTS diagnostic_topics (
    session INTEGER NOT NULL REFERENCES practice_sessions(id),
    concept TEXT NOT NULL REFERENCES concepts(id),
    items INTEGER NOT NULL CHECK(items > 0),
    PRIMARY KEY(session,concept)
);
