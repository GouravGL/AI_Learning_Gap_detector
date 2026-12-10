CREATE TABLE IF NOT EXISTS roles (name TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
  password TEXT NOT NULL, role TEXT NOT NULL REFERENCES roles(name), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS classes (
  id INTEGER PRIMARY KEY, teacher INTEGER NOT NULL REFERENCES users(id), name TEXT NOT NULL,
  UNIQUE(teacher, name)
);
CREATE TABLE IF NOT EXISTS enrollment (
  class_id INTEGER REFERENCES classes(id), student INTEGER REFERENCES users(id),
  PRIMARY KEY(class_id, student)
);
CREATE TABLE IF NOT EXISTS subjects (id TEXT PRIMARY KEY, title TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS concepts (
  id TEXT PRIMARY KEY, subject TEXT NOT NULL REFERENCES subjects(id), title TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS prerequisites (
  concept TEXT REFERENCES concepts(id), parent TEXT REFERENCES concepts(id),
  PRIMARY KEY(concept,parent), CHECK(concept <> parent)
);
CREATE TABLE IF NOT EXISTS learning_resources (
  id TEXT PRIMARY KEY, concept TEXT NOT NULL REFERENCES concepts(id), title TEXT NOT NULL,
  body TEXT NOT NULL, practice TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS misconceptions (
  id INTEGER PRIMARY KEY, concept TEXT NOT NULL REFERENCES concepts(id), label TEXT NOT NULL,
  UNIQUE(concept,label)
);
CREATE TABLE IF NOT EXISTS questions (
  id TEXT PRIMARY KEY, concept TEXT NOT NULL REFERENCES concepts(id), subtopic TEXT NOT NULL,
  difficulty INTEGER NOT NULL CHECK(difficulty BETWEEN 1 AND 3), family TEXT NOT NULL,
  kind TEXT NOT NULL, pool TEXT NOT NULL CHECK(pool IN ('practice','verification','retention')),
  prompt TEXT NOT NULL COLLATE NOCASE UNIQUE, answer INTEGER NOT NULL CHECK(answer BETWEEN 0 AND 3),
  explanation TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
  origin TEXT NOT NULL, owner INTEGER REFERENCES users(id)
);
CREATE INDEX IF NOT EXISTS idx_question_pool ON questions(concept,pool,active);
CREATE TABLE IF NOT EXISTS answer_options (
  question TEXT REFERENCES questions(id), position INTEGER CHECK(position BETWEEN 0 AND 3),
  text TEXT NOT NULL, misconception INTEGER REFERENCES misconceptions(id),
  PRIMARY KEY(question,position)
);
CREATE TABLE IF NOT EXISTS question_resources (
  question TEXT REFERENCES questions(id), resource TEXT REFERENCES learning_resources(id),
  PRIMARY KEY(question,resource)
);
CREATE TABLE IF NOT EXISTS assessments (
  id INTEGER PRIMARY KEY, class_id INTEGER NOT NULL REFERENCES classes(id),
  concept TEXT NOT NULL REFERENCES concepts(id), title TEXT NOT NULL,
  item_count INTEGER NOT NULL CHECK(item_count BETWEEN 3 AND 10),
  open INTEGER NOT NULL DEFAULT 1 CHECK(open IN (0,1)), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS retention_checks (
  id INTEGER PRIMARY KEY, student INTEGER NOT NULL REFERENCES users(id),
  concept TEXT NOT NULL REFERENCES concepts(id), due_at TEXT NOT NULL, completed_at TEXT,
  status TEXT NOT NULL CHECK(status IN ('pending','passed','reopened','cancelled'))
);
CREATE UNIQUE INDEX IF NOT EXISTS one_pending_check ON retention_checks(student,concept)
  WHERE status='pending';
CREATE TABLE IF NOT EXISTS practice_sessions (
  id INTEGER PRIMARY KEY, student INTEGER NOT NULL REFERENCES users(id),
  concept TEXT NOT NULL REFERENCES concepts(id),
  mode TEXT NOT NULL CHECK(mode IN ('diagnostic','adaptive','verification','retention')),
  item_count INTEGER NOT NULL CHECK(item_count > 0), next_question TEXT REFERENCES questions(id),
  question_at TEXT, created_at TEXT NOT NULL, completed_at TEXT, passed INTEGER CHECK(passed IN (0,1)),
  assessment INTEGER REFERENCES assessments(id), retention INTEGER REFERENCES retention_checks(id),
  UNIQUE(student,assessment), UNIQUE(retention), UNIQUE(id,student)
);
CREATE UNIQUE INDEX IF NOT EXISTS one_running_session ON practice_sessions(student)
  WHERE completed_at IS NULL;
CREATE TABLE IF NOT EXISTS responses (
  id INTEGER PRIMARY KEY, session INTEGER NOT NULL, student INTEGER NOT NULL,
  question TEXT NOT NULL, choice INTEGER NOT NULL, correct INTEGER NOT NULL CHECK(correct IN (0,1)),
  confidence INTEGER CHECK(confidence BETWEEN 1 AND 5),
  seconds REAL NOT NULL CHECK(seconds >= 0), submitted_at TEXT NOT NULL,
  FOREIGN KEY(session,student) REFERENCES practice_sessions(id,student),
  FOREIGN KEY(question,choice) REFERENCES answer_options(question,position),
  UNIQUE(session,question)
);
CREATE INDEX IF NOT EXISTS idx_response_student ON responses(student,id);
CREATE TABLE IF NOT EXISTS mastery_estimates (
  student INTEGER REFERENCES users(id), concept TEXT REFERENCES concepts(id),
  attempts INTEGER NOT NULL, count INTEGER NOT NULL, accuracy REAL, low REAL, high REAL, score REAL,
  status TEXT NOT NULL, certified INTEGER NOT NULL CHECK(certified IN (0,1)),
  updated_at TEXT NOT NULL, PRIMARY KEY(student,concept)
);
CREATE TABLE IF NOT EXISTS learning_gaps (
  student INTEGER, concept TEXT, opened_at TEXT NOT NULL, closed_at TEXT, level TEXT NOT NULL,
  PRIMARY KEY(student,concept), FOREIGN KEY(student,concept) REFERENCES mastery_estimates(student,concept)
);
CREATE TABLE IF NOT EXISTS recommendations (
  student INTEGER, concept TEXT, resource TEXT REFERENCES learning_resources(id), updated_at TEXT NOT NULL,
  PRIMARY KEY(student,concept,resource),
  FOREIGN KEY(student,concept) REFERENCES mastery_estimates(student,concept)
);
CREATE TABLE IF NOT EXISTS audit_events (
  id INTEGER PRIMARY KEY, actor INTEGER REFERENCES users(id), action TEXT NOT NULL,
  detail TEXT NOT NULL, occurred_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS agent_runs (
 id INTEGER PRIMARY KEY, student INTEGER NOT NULL REFERENCES users(id),
 response INTEGER REFERENCES responses(id), checkpoint TEXT NOT NULL,
 cursor INTEGER NOT NULL DEFAULT 0, complete INTEGER NOT NULL DEFAULT 0,
 created_at TEXT NOT NULL, UNIQUE(student,response)
);
CREATE INDEX IF NOT EXISTS agent_student_runs ON agent_runs(student,id);
CREATE TABLE IF NOT EXISTS agent_activity (
 run INTEGER REFERENCES agent_runs(id), step INTEGER, agent TEXT NOT NULL, tool TEXT NOT NULL,
 evidence TEXT NOT NULL, summary TEXT NOT NULL, elapsed_ms REAL NOT NULL, fallback INTEGER NOT NULL,
 PRIMARY KEY(run, step)
);
CREATE TABLE IF NOT EXISTS tutor_preferences (
 student INTEGER PRIMARY KEY REFERENCES users(id), level TEXT NOT NULL CHECK(level IN ('auto','simple','detailed'))
);
CREATE TABLE IF NOT EXISTS curriculum_subjects (
  subject TEXT PRIMARY KEY REFERENCES subjects(id),
  teacher INTEGER NOT NULL REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS curriculum_sources (
  concept TEXT PRIMARY KEY REFERENCES concepts(id),
  title TEXT NOT NULL, digest TEXT NOT NULL, section INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS question_drafts (
  id TEXT PRIMARY KEY, teacher INTEGER NOT NULL REFERENCES users(id),
  concept TEXT NOT NULL REFERENCES concepts(id), payload TEXT NOT NULL,
  source_digest TEXT NOT NULL, source_section INTEGER NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('pending','approved','rejected')),
  created_at TEXT NOT NULL, reviewed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_drafts_teacher ON question_drafts(teacher,created_at);
CREATE INDEX IF NOT EXISTS idx_enrollment_student ON enrollment(student,class_id);
CREATE INDEX IF NOT EXISTS idx_classes_teacher ON classes(teacher);

CREATE TABLE IF NOT EXISTS login_windows (
    identity_digest TEXT PRIMARY KEY,
    expires_at INTEGER NOT NULL,
    attempts INTEGER NOT NULL CHECK (attempts BETWEEN 1 AND 5)
);
CREATE INDEX IF NOT EXISTS login_windows_expiry ON login_windows(expires_at);
