# Plan (ExamHall, online exam system)

## Users
| User | What they do |
| --- | --- |
| Student | Takes timed exams, reviews results, asks for regrades, gets certificates, plays live quizzes |
| Examiner | Writes questions, builds exams and pools, marks essays, answers regrades, reviews proctor flags, hosts live quizzes |
| Admin | Dashboard and reports, people and roles, activity log, settings |

## Look
Layout and colours follow real systems. Canvas quiz taking (question navigator panel, flag, countdown timer, one at a time or all on one page); Moodle quiz and question bank (orange #F98012 with a charcoal bar #333333); Kahoot live games (purple #46178F, answer tiles red #E21B3C, blue #1368CE, gold #D89E00, green #26890C, PIN and leaderboard). Canvas red #E72429 is used as the admin accent (buttons use the darker #C81E22 so white text passes contrast). Student face purple, examiner face Moodle orange on charcoal, admin face Canvas red on slate. Dark mode lifts every accent and keeps light text on dark surfaces.

## Rules (E1-E20)
- E1  an exam can be taken only between its open and close time, by an enrolled student, with the access code when it has one
- E2  a student has at most the allowed attempts (plus accommodation attempts); a second attempt cannot start while one is open
- E3  the timer is checked on the server: the deadline is start + minutes + extra time, never later than the close time
- E4  a late save or submit is refused; an attempt past its deadline is auto-submitted with what was saved
- E5  questions and options are shuffled per attempt with a fixed seed, so a reload shows the same order
- E6  a random pool picks questions by tag and difficulty without repeating a question already in the exam
- E7  single choice, true/false, numeric (with tolerance) and short text are marked automatically; multi choice gives credit for correct picks and removes it for wrong ones
- E8  negative marking removes a fraction of the points for a wrong single, true/false or numeric answer; the score of a question never goes below 0
- E9  essay answers wait for the examiner and are marked against a rubric; the attempt stays "submitted" until every essay is marked
- E10 the final score is the sum of question scores; pass mark compares the percentage with the exam pass mark
- E11 answers are saved as the student types (autosave) and a flagged question is remembered for review
- E12 accommodations add extra time in percent and extra attempts for one student on one exam
- E13 a proctor flag (tab switch, copy, paste, fullscreen exit) is logged; 3 open flags mark the attempt for review, 6 void it
- E14 results and correct answers are shown by the exam setting: never, after submit, after close
- E15 a regrade request needs a marked essay or short question, one per question and attempt, answered by the examiner
- E16 a question used by a published exam cannot be deleted, only retired; a published exam cannot lose questions
- E17 an exam is published only with a title, at least 1 question (or pool), points above 0 and a window that opens before it closes
- E18 a certificate with a unique code is issued for a passed attempt of a certificate exam, once per attempt
- E19 live quiz: points = 1000 x (1 - answer time / question time / 2) for a correct answer, plus a streak bonus of 100 per answer in a row (max 500)
- E20 live quiz: one answer per player and question, no answers after the question time, the PIN is 6 digits and unique among running sessions

## Data (26 tables)
accommodations, activity_log, announcements, answers, attempt_questions, attempts, certificates, courses, enrollments, exam_pools, exam_questions, exams, live_answers, live_players, live_questions, live_sessions, notifications, options, proctor_flags, question_tags, questions, regrades, rubrics, settings, tags, users

## Demo data
First run builds 107 people (1 admin, 6 examiners, 100 students), 10 courses, 170 questions, 70 exams, about 1,800 attempts, 184 proctor flags, 11 regrades, 163 certificates and 3 live games.

## Pages
Student: Home, My exams, Exam details, Take exam, Result, Results, Live quiz, Courses, Alerts. Examiner: Console, Question bank, Exams, Builder, Results and item analysis, Marking, Regrades, Proctor flags, Live quiz host, Courses and roster. Admin: Dashboard, Reports, People, Activity, Settings.
