CREATE TABLE IF NOT EXISTS suspended_accounts (
    account INTEGER PRIMARY KEY REFERENCES users(id),
    suspended_at TEXT NOT NULL
);
