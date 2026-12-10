CREATE TABLE IF NOT EXISTS knowledge_trace (
    student INTEGER NOT NULL REFERENCES users(id),
    concept TEXT NOT NULL REFERENCES concepts(id),
    response INTEGER PRIMARY KEY REFERENCES responses(id),
    estimate DOUBLE PRECISION NOT NULL CHECK (estimate >= 0 AND estimate <= 1)
);
CREATE INDEX IF NOT EXISTS trace_student_concept ON knowledge_trace(student,concept,response);
