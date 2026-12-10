CREATE TABLE IF NOT EXISTS teaching_preferences (
 student INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE, depth TEXT NOT NULL, language TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS teaching_reviews (
 student INTEGER REFERENCES users(id) ON DELETE CASCADE, session INTEGER REFERENCES practice_sessions(id) ON DELETE CASCADE,
 sequence TEXT NOT NULL, cursor INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL, touched TEXT NOT NULL,
 PRIMARY KEY(student,session)
);
CREATE TABLE IF NOT EXISTS teaching_turns (
 student INTEGER REFERENCES users(id) ON DELETE CASCADE, response INTEGER REFERENCES responses(id) ON DELETE CASCADE,
 position INTEGER NOT NULL, prompt TEXT NOT NULL, message TEXT NOT NULL, method TEXT NOT NULL, source TEXT NOT NULL,
 PRIMARY KEY(student,response,position)
);
CREATE TABLE IF NOT EXISTS teaching_checks (
 id TEXT PRIMARY KEY, student INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 root INTEGER NOT NULL REFERENCES responses(id) ON DELETE CASCADE, question TEXT NOT NULL REFERENCES questions(id),
 issued TEXT NOT NULL, outcome INTEGER UNIQUE REFERENCES responses(id) ON DELETE CASCADE, UNIQUE(student,question)
);
CREATE INDEX IF NOT EXISTS teaching_checks_thread ON teaching_checks(student,root);
CREATE TABLE IF NOT EXISTS teaching_flags (
 student INTEGER REFERENCES users(id) ON DELETE CASCADE, question TEXT REFERENCES questions(id), reason TEXT NOT NULL,
 PRIMARY KEY(student,question)
);
