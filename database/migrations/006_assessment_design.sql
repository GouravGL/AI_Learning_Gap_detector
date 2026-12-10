CREATE TABLE IF NOT EXISTS item_design (
    question TEXT PRIMARY KEY REFERENCES questions(id), objective TEXT NOT NULL,
    bloom TEXT NOT NULL, item_type TEXT NOT NULL, purpose TEXT NOT NULL,
    source TEXT NOT NULL, rationales TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS assessment_profiles (
    session INTEGER PRIMARY KEY REFERENCES practice_sessions(id) ON DELETE CASCADE, profile TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS assessment_marks (
    session INTEGER REFERENCES practice_sessions(id) ON DELETE CASCADE,
    question TEXT REFERENCES questions(id), PRIMARY KEY(session,question)
);
CREATE TABLE IF NOT EXISTS catalog_releases (name TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS assessment_queue (
    session INTEGER REFERENCES practice_sessions(id) ON DELETE CASCADE,
    position INTEGER NOT NULL, question TEXT REFERENCES questions(id),
    PRIMARY KEY(session,position), UNIQUE(session,question)
);
