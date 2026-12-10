"""Individual account lifecycle and bounded public entry points."""
from datetime import timedelta
import hashlib
from secrets import token_urlsafe
import time
from uuid import uuid4

from database.backend import INTEGRITY_ERRORS, PostgresTransaction
from database.store import DomainError, LoginRestricted, User, audit, require_role, stamp, utcnow, validate_account

SESSION_SECONDS = 8 * 3600


def consume_rate(db, scope, key, maximum, window):
    digest = hashlib.sha256(key.encode()).hexdigest()
    now = int(time.time())
    start = now - now % window
    updated = db.execute("""
        INSERT INTO rate_windows VALUES (?,?,?,1)
        ON CONFLICT(scope,subject) DO UPDATE SET
          attempts=CASE WHEN rate_windows.expires_at<=? THEN 1 ELSE rate_windows.attempts+1 END,
          expires_at=excluded.expires_at
        WHERE rate_windows.expires_at<=? OR rate_windows.attempts<?""",
        (scope, digest, start + window, now, now, maximum)).rowcount
    if not updated:
        raise LoginRestricted(start + window - now)
    # Cleanup must never wait for an unrelated learner's in-flight transaction.
    lock = " FOR UPDATE SKIP LOCKED" if isinstance(db, PostgresTransaction) else ""
    db.execute(f"""DELETE FROM rate_windows WHERE (scope,subject) IN (
        SELECT scope,subject FROM rate_windows WHERE expires_at<=?
        ORDER BY expires_at,scope,subject LIMIT 16{lock})""", (now,))


class Accounts:
    def __init__(self, store):
        self.store = store

    def rate(self, scope, key, maximum, window):
        with self.store.connect(write=True) as db:
            consume_rate(db, scope, key, maximum, window)

    def sign_in(self, email, password, client):
        if not email.strip() or not password:
            raise DomainError("Enter your email and password.")
        if self.store.production:
            # The account budget is enforced separately. The address budget protects
            # the service from rotating identities and is shared by users on a network.
            self.rate("login", client, 120, 60)
        user = self.store.authenticate(email, password, report_restriction=True)
        if user is None:
            raise DomainError("Email or password is incorrect.")
        return user

    def guest(self, client):
        self.rate("guest", client, 15, 3600)
        with self.store.connect(write=True) as db:
            for expired in db.execute("SELECT student FROM guest_accounts WHERE expires_at<=? ORDER BY expires_at LIMIT 20",
                                      (stamp(),)).fetchall():
                self._delete_student(db, expired[0], guests_only=True)
            guest = db.execute("""INSERT INTO users(name,email,password,role,created_at)
                VALUES ('Guest',?,'','guest',?) RETURNING id""",
                (f"{uuid4().hex}@guest.invalid", stamp())).fetchone()[0]
            db.execute("INSERT INTO guest_accounts VALUES (?,?)",
                       (guest, stamp(utcnow() + timedelta(hours=24))))
            return User(guest, "Guest", "guest")

    def register(self, name, email, password, client, guest=None):
        self.rate("registration", client, 12, 3600)
        if guest is None:
            return self.store.register_student(name, email, password)
        name, email, stored = validate_account(name, email, password)
        try:
            with self.store.connect(write=True) as db:
                require_role(db, guest, "guest")
                db.execute("UPDATE users SET name=?,email=?,password=?,role='student' WHERE id=?",
                           (name, email, stored, guest))
                db.execute("DELETE FROM guest_accounts WHERE student=?", (guest,))
                audit(db, guest, "account_created", "student")
        except INTEGRITY_ERRORS as exc:
            raise DomainError("An account already uses this email.") from exc
        return User(guest, name, "student")

    def guest_assessment_token(self, student, signed_in_at):
        token = token_urlsafe(32)
        with self.store.connect(write=True) as db:
            require_role(db, student, "guest")
            db.execute("""INSERT INTO guest_assessment_tokens VALUES (?,?,?) ON CONFLICT(student)
                DO UPDATE SET digest=excluded.digest,signed_in_at=excluded.signed_in_at""",
                (student, hashlib.sha256(token.encode()).hexdigest(), int(signed_in_at)))
        return token

    def resume_guest_assessment(self, token, session):
        if not isinstance(token, str) or len(token) != 43 or not session.isascii() or not session.isdecimal() or len(session) > 18:
            return None
        with self.store.connect() as db:
            row = db.execute("""SELECT u.id,u.name,u.role,t.signed_in_at FROM guest_assessment_tokens t
                JOIN guest_accounts g ON g.student=t.student JOIN users u ON u.id=t.student
                JOIN practice_sessions s ON s.student=t.student WHERE t.digest=? AND s.id=?
                AND s.mode!='adaptive' AND u.role='guest' AND g.expires_at>? AND t.signed_in_at>?
                AND NOT EXISTS (SELECT 1 FROM suspended_accounts WHERE account=u.id)""",
                (hashlib.sha256(token.encode()).hexdigest(), int(session), stamp(), int(time.time()) - SESSION_SECONDS)).fetchone()
        if row:
            return User(row["id"], row["name"], row["role"]), row["signed_in_at"]

    def forget_guest_assessment(self, student):
        with self.store.connect(write=True) as db:
            db.execute("DELETE FROM guest_assessment_tokens WHERE student=?", (student,))

    def current(self, user_id):
        with self.store.connect() as db:
            row = db.execute("""SELECT u.id,u.name,u.role,u.email FROM users u LEFT JOIN guest_accounts g
                ON g.student=u.id WHERE u.id=? AND u.role IN ('student','guest') AND (u.role!='guest' OR g.expires_at>?)
                AND NOT (?=1 AND EXISTS (SELECT 1 FROM retired_privileges p WHERE p.account=u.id AND p.demo=1))
                AND NOT EXISTS (SELECT 1 FROM suspended_accounts WHERE account=u.id)""",
                (user_id, stamp(), int(self.store.production))).fetchone()
        if not row:
            return None
        return User(row["id"],row["name"],row["role"])

    def profile(self, student, name):
        name = name.strip()
        if not 1 <= len(name) <= 80:
            raise DomainError("Enter a name up to 80 characters.")
        with self.store.connect(write=True) as db:
            require_role(db, student, "student")
            db.execute("UPDATE users SET name=? WHERE id=? AND role='student'", (name, student))

    def delete(self, user_id, password):
        with self.store.connect() as db:
            row = db.execute("SELECT email FROM users WHERE id=? AND role='student'", (user_id,)).fetchone()
        user = self.store.authenticate(row[0], password) if row else None
        if user is None or user.id != user_id:
            raise DomainError("Confirm with your current password.")
        with self.store.connect(write=True) as db:
            require_role(db, user_id, "student")
            self._delete_student(db, user_id)

    def _delete_student(self, db, user_id, *, guests_only=False):
        role = db.execute("SELECT role FROM users WHERE id=?", (user_id,)).fetchone()
        if not role or role[0] not in (("guest",) if guests_only else ("student", "guest")):
            return
        require_role(db, user_id, "student", expired_guest=guests_only)
        role = db.execute("SELECT role,email FROM users WHERE id=?", (user_id,)).fetchone()
        if (guests_only and role[0] != "guest") or role[0] not in ("guest", "student"):
            return
        db.execute("DELETE FROM agent_activity WHERE run IN (SELECT id FROM agent_runs WHERE student=?)",
                   (user_id,))
        db.execute("DELETE FROM diagnostic_topics WHERE session IN (SELECT id FROM practice_sessions WHERE student=?)",
                   (user_id,))
        for table in ("agent_runs", "tutor_preferences", "recommendations", "learning_gaps", "mastery_estimates",
                      "mastery_events", "knowledge_trace", "responses", "practice_sessions", "retention_checks", "enrollment",
                      "class_invitations", "teacher_requests", "guest_accounts"):
            db.execute(f"DELETE FROM {table} WHERE student=?", (user_id,))
        db.execute("DELETE FROM audit_events WHERE actor=?", (user_id,))
        db.execute("DELETE FROM login_windows WHERE identity_digest=?", (hashlib.sha256(role[1].encode()).hexdigest(),))
        legacy_owner = db.execute("""SELECT 1 FROM retired_privileges WHERE account=?
            UNION SELECT 1 FROM questions WHERE owner=?
            UNION SELECT 1 FROM classes WHERE teacher=?
            UNION SELECT 1 FROM curriculum_subjects WHERE teacher=?
            UNION SELECT 1 FROM curriculum_uploads WHERE teacher=?
            UNION SELECT 1 FROM question_drafts WHERE teacher=?""", (user_id,) * 6).fetchone()
        if legacy_owner:
            # Keep the non-identifying foreign-key anchor for historical content.
            db.execute("UPDATE users SET name='Deleted account',email=?,password='',role='retired' WHERE id=?",
                       (f"{uuid4().hex}@deleted.invalid", user_id))
        else:
            db.execute("DELETE FROM users WHERE id=?", (user_id,))
