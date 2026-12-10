CREATE TABLE IF NOT EXISTS guest_assessment_tokens (
    student INTEGER PRIMARY KEY REFERENCES guest_accounts(student) ON DELETE CASCADE,
    digest TEXT NOT NULL UNIQUE,
    signed_in_at BIGINT NOT NULL
);
