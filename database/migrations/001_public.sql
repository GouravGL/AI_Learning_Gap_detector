CREATE TABLE IF NOT EXISTS subject_visibility (
    subject TEXT PRIMARY KEY REFERENCES subjects(id),
    public INTEGER NOT NULL CHECK(public IN (0,1))
);
CREATE TABLE IF NOT EXISTS class_invitations (
    class_id INTEGER NOT NULL REFERENCES classes(id),
    student INTEGER NOT NULL REFERENCES users(id),
    PRIMARY KEY(class_id,student)
);
CREATE TABLE IF NOT EXISTS teacher_requests (
    student INTEGER PRIMARY KEY REFERENCES users(id),
    requested_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS guest_accounts (
    student INTEGER PRIMARY KEY REFERENCES users(id),
    expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS guest_expiry ON guest_accounts(expires_at);
CREATE TABLE IF NOT EXISTS rate_windows (
    scope TEXT NOT NULL, subject TEXT NOT NULL, expires_at BIGINT NOT NULL,
    attempts INTEGER NOT NULL,
    PRIMARY KEY(scope,subject)
);
CREATE INDEX IF NOT EXISTS rate_expiry ON rate_windows(expires_at);
CREATE TABLE IF NOT EXISTS mastery_events (
    student INTEGER NOT NULL REFERENCES users(id),
    concept TEXT NOT NULL REFERENCES concepts(id),
    session INTEGER NOT NULL REFERENCES practice_sessions(id),
    happened_at TEXT NOT NULL,
    status TEXT NOT NULL,
    PRIMARY KEY(student,concept,session)
);
CREATE TABLE IF NOT EXISTS curriculum_uploads (
    teacher INTEGER NOT NULL REFERENCES users(id),
    digest TEXT NOT NULL,
    title TEXT NOT NULL,
    contents TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    PRIMARY KEY(teacher,digest)
);
CREATE TABLE IF NOT EXISTS question_versions (
    question TEXT PRIMARY KEY REFERENCES questions(id),
    previous TEXT NOT NULL UNIQUE REFERENCES questions(id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_subject_title ON subjects(LOWER(title));
CREATE INDEX IF NOT EXISTS idx_sessions_assignment ON practice_sessions(assessment);
CREATE INDEX IF NOT EXISTS idx_class_invites_student ON class_invitations(student);
