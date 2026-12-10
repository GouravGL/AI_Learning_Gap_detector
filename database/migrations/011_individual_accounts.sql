CREATE TABLE IF NOT EXISTS retired_privileges (
    account INTEGER PRIMARY KEY REFERENCES users(id),
    previous_role TEXT NOT NULL CHECK(previous_role IN ('teacher','admin')),
    demo INTEGER NOT NULL CHECK(demo IN (0,1)),
    retired_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
INSERT INTO roles VALUES ('student') ON CONFLICT DO NOTHING;
INSERT INTO roles VALUES ('retired') ON CONFLICT DO NOTHING;
INSERT INTO retired_privileges(account,previous_role,demo)
SELECT id,role,CASE WHEN SUBSTR(LOWER(email), LENGTH(email)-12, 13) = '@demo.invalid' THEN 1 ELSE 0 END
FROM users WHERE role IN ('teacher','admin') ON CONFLICT DO NOTHING;
UPDATE users SET role='student' WHERE role IN ('teacher','admin');
