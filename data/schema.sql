-- ExamHall: online exam system (26 tables)
PRAGMA foreign_keys = ON;

CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE users (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
  role TEXT NOT NULL CHECK (role IN ('student','examiner','admin')),
  dept TEXT NOT NULL DEFAULT '', active INTEGER NOT NULL DEFAULT 1, created TEXT NOT NULL,
  extra_time_pct INTEGER NOT NULL DEFAULT 0          -- accommodation, E12
);

CREATE TABLE courses (
  id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, title TEXT NOT NULL, examiner_id INTEGER NOT NULL REFERENCES users(id),
  color TEXT NOT NULL DEFAULT '#46178F', term TEXT NOT NULL DEFAULT '', active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE enrollments (
  id INTEGER PRIMARY KEY, course_id INTEGER NOT NULL REFERENCES courses(id), student_id INTEGER NOT NULL REFERENCES users(id),
  UNIQUE (course_id, student_id)
);

CREATE TABLE tags (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);

CREATE TABLE questions (
  id INTEGER PRIMARY KEY, course_id INTEGER NOT NULL REFERENCES courses(id), author_id INTEGER NOT NULL REFERENCES users(id),
  kind TEXT NOT NULL CHECK (kind IN ('single','multi','truefalse','numeric','short','essay')),
  prompt TEXT NOT NULL, explanation TEXT NOT NULL DEFAULT '', points REAL NOT NULL DEFAULT 1,
  difficulty TEXT NOT NULL DEFAULT 'medium' CHECK (difficulty IN ('easy','medium','hard')),
  numeric_answer REAL, numeric_tol REAL NOT NULL DEFAULT 0, short_answers TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','retired')), created TEXT NOT NULL, used INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE question_tags (question_id INTEGER NOT NULL REFERENCES questions(id), tag_id INTEGER NOT NULL REFERENCES tags(id), PRIMARY KEY (question_id, tag_id));
CREATE TABLE options (
  id INTEGER PRIMARY KEY, question_id INTEGER NOT NULL REFERENCES questions(id), pos INTEGER NOT NULL, text TEXT NOT NULL, correct INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE rubrics (
  id INTEGER PRIMARY KEY, question_id INTEGER NOT NULL REFERENCES questions(id), criterion TEXT NOT NULL, max_points REAL NOT NULL
);

CREATE TABLE exams (
  id INTEGER PRIMARY KEY, course_id INTEGER NOT NULL REFERENCES courses(id), title TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','published','closed')),
  opens TEXT NOT NULL, closes TEXT NOT NULL, minutes INTEGER NOT NULL, attempts_allowed INTEGER NOT NULL DEFAULT 1,
  pass_pct REAL NOT NULL DEFAULT 50, shuffle_questions INTEGER NOT NULL DEFAULT 1, shuffle_options INTEGER NOT NULL DEFAULT 1,
  negative_marking REAL NOT NULL DEFAULT 0, one_at_a_time INTEGER NOT NULL DEFAULT 1, show_answers TEXT NOT NULL DEFAULT 'after_close',
  access_code TEXT NOT NULL DEFAULT '', created_by INTEGER NOT NULL REFERENCES users(id), created TEXT NOT NULL
);
CREATE TABLE exam_sections (
  id INTEGER PRIMARY KEY, exam_id INTEGER NOT NULL REFERENCES exams(id), pos INTEGER NOT NULL, title TEXT NOT NULL,
  minutes INTEGER NOT NULL DEFAULT 0,                     -- 0 means: no time of its own, the exam clock governs
  negative_marking REAL NOT NULL DEFAULT -1,              -- -1 means: use the exam's wrong-answer penalty
  UNIQUE (exam_id, pos)
);
CREATE TABLE exam_questions (
  id INTEGER PRIMARY KEY, exam_id INTEGER NOT NULL REFERENCES exams(id), question_id INTEGER NOT NULL REFERENCES questions(id),
  pos INTEGER NOT NULL, points REAL NOT NULL, section_id INTEGER REFERENCES exam_sections(id), UNIQUE (exam_id, question_id)
);
CREATE TABLE exam_pools (
  id INTEGER PRIMARY KEY, exam_id INTEGER NOT NULL REFERENCES exams(id), tag_id INTEGER NOT NULL REFERENCES tags(id),
  difficulty TEXT NOT NULL DEFAULT '', picks INTEGER NOT NULL, points REAL NOT NULL DEFAULT 1
);
CREATE TABLE accommodations (
  id INTEGER PRIMARY KEY, exam_id INTEGER NOT NULL REFERENCES exams(id), student_id INTEGER NOT NULL REFERENCES users(id),
  extra_pct INTEGER NOT NULL DEFAULT 0, extra_attempts INTEGER NOT NULL DEFAULT 0, note TEXT NOT NULL DEFAULT '', UNIQUE (exam_id, student_id)
);

CREATE TABLE attempts (
  id INTEGER PRIMARY KEY, exam_id INTEGER NOT NULL REFERENCES exams(id), student_id INTEGER NOT NULL REFERENCES users(id), number INTEGER NOT NULL,
  started TEXT NOT NULL, deadline TEXT NOT NULL, submitted TEXT,
  status TEXT NOT NULL DEFAULT 'in_progress' CHECK (status IN ('in_progress','submitted','graded','void')),
  score REAL, max_score REAL, pct REAL, passed INTEGER, flags INTEGER NOT NULL DEFAULT 0, auto_submitted INTEGER NOT NULL DEFAULT 0,
  UNIQUE (exam_id, student_id, number)
);
CREATE TABLE attempt_questions (
  id INTEGER PRIMARY KEY, attempt_id INTEGER NOT NULL REFERENCES attempts(id), question_id INTEGER NOT NULL REFERENCES questions(id),
  pos INTEGER NOT NULL, points REAL NOT NULL, option_order TEXT NOT NULL DEFAULT ''
);
CREATE TABLE answers (
  id INTEGER PRIMARY KEY, attempt_id INTEGER NOT NULL REFERENCES attempts(id), question_id INTEGER NOT NULL REFERENCES questions(id),
  response TEXT NOT NULL DEFAULT '', flagged INTEGER NOT NULL DEFAULT 0, saved TEXT NOT NULL,
  score REAL, graded_by INTEGER REFERENCES users(id), feedback TEXT NOT NULL DEFAULT '', UNIQUE (attempt_id, question_id)
);
CREATE TABLE proctor_flags (
  id INTEGER PRIMARY KEY, attempt_id INTEGER NOT NULL REFERENCES attempts(id), kind TEXT NOT NULL, at TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','cleared','confirmed')), reviewed_by INTEGER REFERENCES users(id)
);
CREATE TABLE regrades (
  id INTEGER PRIMARY KEY, attempt_id INTEGER NOT NULL REFERENCES attempts(id), question_id INTEGER NOT NULL REFERENCES questions(id),
  reason TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','accepted','rejected')), reply TEXT NOT NULL DEFAULT '', created TEXT NOT NULL, new_score REAL
);
CREATE TABLE certificates (
  id INTEGER PRIMARY KEY, attempt_id INTEGER NOT NULL UNIQUE REFERENCES attempts(id), code TEXT NOT NULL UNIQUE, issued TEXT NOT NULL
);

CREATE TABLE live_sessions (
  id INTEGER PRIMARY KEY, course_id INTEGER NOT NULL REFERENCES courses(id), host_id INTEGER NOT NULL REFERENCES users(id), title TEXT NOT NULL,
  pin TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'lobby' CHECK (status IN ('lobby','running','finished')), current INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL
);
CREATE TABLE live_questions (
  id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL REFERENCES live_sessions(id), question_id INTEGER NOT NULL REFERENCES questions(id), pos INTEGER NOT NULL, seconds INTEGER NOT NULL DEFAULT 20
);
CREATE TABLE live_players (
  id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL REFERENCES live_sessions(id), student_id INTEGER NOT NULL REFERENCES users(id), nickname TEXT NOT NULL,
  score INTEGER NOT NULL DEFAULT 0, streak INTEGER NOT NULL DEFAULT 0, UNIQUE (session_id, student_id)
);
CREATE TABLE live_answers (
  id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL REFERENCES live_sessions(id), player_id INTEGER NOT NULL REFERENCES live_players(id),
  live_question_id INTEGER NOT NULL REFERENCES live_questions(id), option_id INTEGER, correct INTEGER NOT NULL, ms INTEGER NOT NULL, points INTEGER NOT NULL,
  UNIQUE (player_id, live_question_id)
);

CREATE TABLE announcements (
  id INTEGER PRIMARY KEY, course_id INTEGER REFERENCES courses(id), author_id INTEGER NOT NULL REFERENCES users(id), title TEXT NOT NULL, body TEXT NOT NULL, created TEXT NOT NULL
);
CREATE TABLE notifications (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), title TEXT NOT NULL, body TEXT NOT NULL DEFAULT '', link TEXT NOT NULL DEFAULT '',
  created TEXT NOT NULL, read INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE activity_log (
  id INTEGER PRIMARY KEY, at TEXT NOT NULL, actor_id INTEGER REFERENCES users(id), action TEXT NOT NULL, subject TEXT NOT NULL DEFAULT '', detail TEXT NOT NULL DEFAULT ''
);
CREATE INDEX ix_attempts_exam ON attempts(exam_id, student_id);
CREATE INDEX ix_answers_attempt ON answers(attempt_id);
CREATE INDEX ix_questions_course ON questions(course_id);
