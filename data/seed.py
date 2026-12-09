"""Fills a new database with demo data: people, courses, a question bank, exams, attempts, flags, live quizzes."""

from __future__ import annotations

import os
import random
from datetime import timedelta

from data.database import Database
from data import seed_catalog as cat
from logic import core
from logic.hub import ExamHallHub


def seed(path: str) -> None:
    if os.path.exists(path):
        os.remove(path)
    db = Database(path)
    db.init_schema()
    db.connect().execute("PRAGMA synchronous = OFF")
    db.connect().execute("PRAGMA journal_mode = MEMORY")
    rnd = random.Random(14)
    hub = ExamHallHub(db)
    now = core.now()

    def ts(days: float = 0, hours: float = 0) -> str:
        return core.stamp(now + timedelta(days=days, hours=hours))

    for k, v in (("app_name", "ExamHall"), ("institution", "Nile Valley University"), ("default_minutes", "45"), ("default_pass", "60")):
        db.insert("settings", {"key": k, "value": v})

    # ---- people: admin 1, examiners 2-7, students 8+
    db.insert("users", {"name": "Layla Haddad", "email": "layla.haddad@nvu.edu", "role": "admin", "dept": "Registrar", "created": ts(-300)})
    exam_names = ["Dr. Samir Fahmy", "Prof. Rania Aziz", "Dr. Omar Khalil", "Dr. Heba Mansour", "Prof. Tarek Nasser", "Dr. Dalia Saleh"]
    for i, n in enumerate(exam_names):
        db.insert("users", {"name": n, "email": n.lower().replace("dr. ", "").replace("prof. ", "").replace(" ", ".") + "@nvu.edu", "role": "examiner", "dept": cat.DEPTS[i % 5], "created": ts(-280)})
    used = set()
    n_students = 100
    for i in range(n_students):
        while True:
            name = f"{rnd.choice(cat.FIRST)} {rnd.choice(cat.LAST)}"
            if name not in used:
                used.add(name)
                break
        extra = 25 if i in (4, 17, 33) else 0
        db.insert("users", {"name": name, "email": f"s{2400 + i}@students.nvu.edu", "role": "student", "dept": rnd.choice(cat.DEPTS), "created": ts(-rnd.randint(30, 250)), "extra_time_pct": extra})
    students = [r["id"] for r in db.rows("SELECT id FROM users WHERE role = 'student' ORDER BY id")]

    # ---- courses, enrollments
    course_ids: dict[str, int] = {}
    tag_ids: dict[str, int] = {}
    for i, (code, title, color, tags) in enumerate(cat.COURSES):
        cid = db.insert("courses", {"code": code, "title": title, "examiner_id": 2 + i % 6, "color": color, "term": "Fall 2026", "active": 1})
        course_ids[code] = cid
        for t in tags:
            if t not in tag_ids:
                tag_ids[t] = db.insert("tags", {"name": t})
    for sid in students:
        for code in rnd.sample(list(course_ids), rnd.choice([3, 4, 4, 5])):
            db.run("INSERT OR IGNORE INTO enrollments (course_id, student_id) VALUES (?, ?)", [course_ids[code], sid])
    # the demo student is in the first four courses so the home page is full
    for code in list(course_ids)[:4]:
        db.run("INSERT OR IGNORE INTO enrollments (course_id, student_id) VALUES (?, ?)", [course_ids[code], students[0]])

    # ---- question bank
    def add_q(code: str, kind: str, prompt: str, tag: str, diff: str, expl: str, options: list[tuple[str, bool]] | None = None, **kw) -> int:
        cid = course_ids[code]
        qid = db.insert("questions", {"course_id": cid, "author_id": 2 + list(course_ids).index(code) % 6, "kind": kind, "prompt": prompt, "explanation": expl, "points": kw.get("points", 1),
                                      "difficulty": diff, "numeric_answer": kw.get("num"), "numeric_tol": kw.get("tol", 0), "short_answers": kw.get("short", ""), "status": "active", "created": ts(-rnd.randint(20, 200)), "used": 0})
        for i, (text, ok) in enumerate(options or []):
            db.insert("options", {"question_id": qid, "pos": i + 1, "text": text, "correct": 1 if ok else 0})
        db.run("INSERT OR IGNORE INTO question_tags (question_id, tag_id) VALUES (?, ?)", [qid, tag_ids[tag]])
        return qid

    bank: dict[str, dict[str, list[int]]] = {}
    for code, *_ in cat.COURSES:
        ids: dict[str, list[int]] = {"single": [], "truefalse": [], "numeric": [], "short": [], "essay": [], "multi": []}
        for tag, prompt, right, wrong, diff, expl in cat.MCQ[code]:
            opts = [(right, True)] + [(w, False) for w in wrong]
            rnd.shuffle(opts)
            ids["single"].append(add_q(code, "single", prompt, tag, diff, expl, opts))
        for tag, stmt, truth, expl in cat.TF[code]:
            ids["truefalse"].append(add_q(code, "truefalse", stmt, tag, "easy", expl, [("True", truth), ("False", not truth)]))
        tag0 = cat.COURSES[[c[0] for c in cat.COURSES].index(code)][3][0]
        for i in range(3):
            a, b = rnd.randint(12, 90), rnd.randint(2, 9)
            ids["numeric"].append(add_q(code, "numeric", f"Compute {a} x {b} - {b}. Give the number only.", tag0, "easy" if i == 0 else "medium", f"{a} x {b} = {a * b}, minus {b} is {a * b - b}.", num=a * b - b, tol=0))
        for tag, prompt, answers, diff in cat.SHORT[code]:
            ids["short"].append(add_q(code, "short", prompt, tag, diff, "Accepted answers: " + answers.replace("|", ", "), short=answers))
        tag, prompt = cat.ESSAY[code]
        qid = add_q(code, "essay", prompt, tag, "hard", "Marked against the rubric.", points=5)
        for crit, mx in (("Accuracy", 2), ("Clear explanation", 2), ("Example", 1)):
            db.insert("rubrics", {"question_id": qid, "criterion": crit, "max_points": mx})
        ids["essay"].append(qid)
        multi_tag = cat.COURSES[[c[0] for c in cat.COURSES].index(code)][3][1]
        ids["multi"].append(add_q(code, "multi", "Select all statements that are correct for this course topic: " + multi_tag + ".", multi_tag, "hard", "Two of the four are correct.",
                                  [("A statement that is true", True), ("Another true statement", True), ("A common misconception", False), ("A statement from another subject", False)], points=2))
        bank[code] = ids

    # ---- exams per course
    exam_defs = [("Quiz 1", -40, -38, 20, 1, 40, "closed"), ("Midterm", -20, -18, 40, 1, 50, "closed"), ("Final exam", -2, 6, 45, 2, 60, "open"),
                 ("Certificate exam", -12, -6, 30, 2, 70, "closed"), ("Practice test", -1, 30, 20, 3, 40, "open"), ("Retake quiz", 3, 6, 25, 1, 50, "upcoming"), ("Draft: next term", 20, 22, 30, 1, 50, "draft")]
    exam_ids: list[tuple[int, str, str]] = []
    for code, cid in course_ids.items():
        owner = 2 + list(course_ids).index(code) % 6
        ids = bank[code]
        for title, o, c_, minutes, tries, pass_pct, phase in exam_defs:
            pool = list(ids["single"]) + list(ids["truefalse"]) + list(ids["numeric"]) + list(ids["short"]) + list(ids["multi"])
            rnd.shuffle(pool)
            fixed = pool[:10 if "quiz" in title.lower() or "Practice" in title else 12] + (ids["essay"] if title in ("Midterm", "Final exam", "Certificate exam") else [])
            eid = db.insert("exams", {"course_id": cid, "title": f"{code} {title}", "description": "Certificate exam: a pass earns a certificate." if title == "Certificate exam" else f"{title} for {cat.COURSES[[c[0] for c in cat.COURSES].index(code)][1]}.",
                                      "status": "draft" if phase == "draft" else "published", "opens": ts(o), "closes": ts(c_), "minutes": minutes, "attempts_allowed": tries, "pass_pct": pass_pct,
                                      "shuffle_questions": 1, "shuffle_options": 1, "negative_marking": 0.25 if title == "Midterm" or (title == "Practice test" and code == "MATH101") else 0, "one_at_a_time": 1 if title != "Quiz 1" else 0,
                                      "show_answers": "after_submit" if title in ("Practice test", "Quiz 1") else "after_close", "access_code": "NVU2026" if title == "Final exam" and code == "CS101" else "",
                                      "created_by": owner, "created": ts(o - 10)})
            # One seeded exam ships with two sections, so the section screen and the
            # per-section result are reproducible from the seed alone (E18): MATH101's
            # practice test. The written answer sits in Part A with its own 10 minutes
            # and a 0.5 wrong-answer penalty; the objective questions sit in Part B on
            # the exam clock and inherit the exam's 0.25.
            split = title == "Practice test" and code == "MATH101"
            if split:
                sec_a = db.insert("exam_sections", {"exam_id": eid, "pos": 1, "title": "Part A - short answers", "minutes": 10, "negative_marking": 0.5})
                sec_b = db.insert("exam_sections", {"exam_id": eid, "pos": 2, "title": "Part B - multiple choice and calculations", "minutes": 0, "negative_marking": -1})
            else:
                sec = db.insert("exam_sections", {"exam_id": eid, "pos": 1, "title": "All questions", "minutes": 0, "negative_marking": -1})
            for pos, qid in enumerate(fixed):
                pts = 5.0 if qid in ids["essay"] else (2.0 if qid in ids["multi"] else 1.0)
                where = (sec_a if qid in ids["short"] else sec_b) if split else sec
                db.insert("exam_questions", {"exam_id": eid, "question_id": qid, "pos": pos + 1, "points": pts, "section_id": where})
                db.run("UPDATE questions SET used = used + 1 WHERE id = ?", [qid])
            if title == "Practice test":                                      # a random pool example (E6)
                rest = [t for t in cat.COURSES[[c[0] for c in cat.COURSES].index(code)][3]]
                db.insert("exam_pools", {"exam_id": eid, "tag_id": tag_ids[rest[0]], "difficulty": "", "picks": 2, "points": 1})
            exam_ids.append((eid, phase, code))

    # ---- attempts for exams that already started
    skill = {sid: rnd.uniform(0.35, 0.97) for sid in students}
    skill[students[0]] = 0.86                                           # the demo student does well
    for eid, phase, code in exam_ids:
        if phase in ("draft", "upcoming"):
            continue
        e = hub.exam(eid)
        enrolled = [r["student_id"] for r in db.rows("SELECT student_id FROM enrollments WHERE course_id = ?", [e["course_id"]])]
        takers = enrolled if phase == "closed" else rnd.sample(enrolled, max(1, int(len(enrolled) * 0.5)))
        for sid in takers:
            if rnd.random() < 0.06:
                continue
            tries = rnd.choice([1, 1, 2]) if e["attempts_allowed"] > 1 else 1
            for n in range(1, tries + 1):
                start = core.parse(e["opens"]) + timedelta(hours=rnd.randint(1, 40), minutes=rnd.randint(0, 59))
                if start > now - timedelta(minutes=e["minutes"] + 1):
                    start = now - timedelta(hours=rnd.randint(2, 30))
                dl = start + timedelta(minutes=e["minutes"])
                aid = db.insert("attempts", {"exam_id": eid, "student_id": sid, "number": n, "started": core.stamp(start), "deadline": core.stamp(dl), "status": "in_progress", "flags": 0, "auto_submitted": 0})
                for i, (qid, pts) in enumerate(hub.pick_questions(e, aid)):
                    opts = [o["id"] for o in db.rows("SELECT id FROM options WHERE question_id = ? ORDER BY pos", [qid])]
                    order = core.shuffled(opts, aid, qid)
                    db.insert("attempt_questions", {"attempt_id": aid, "question_id": qid, "pos": i + 1, "points": pts, "option_order": ",".join(str(x) for x in order)})
                    q = db.row("SELECT * FROM questions WHERE id = ?", [qid])
                    assert q is not None
                    good = rnd.random() < skill[sid] - 0.05 * n * 0 + (0.05 if n > 1 else 0)
                    resp = ""
                    correct = [o["id"] for o in db.rows("SELECT id FROM options WHERE question_id = ? AND correct = 1", [qid])]
                    if q["kind"] in ("single", "truefalse"):
                        wrong = [o for o in opts if o not in correct]
                        resp = str(rnd.choice(correct) if good else rnd.choice(wrong))
                    elif q["kind"] == "multi":
                        resp = ",".join(str(x) for x in (correct if good else correct[:1] + [o for o in opts if o not in correct][:1]))
                    elif q["kind"] == "numeric":
                        resp = str(q["numeric_answer"] if good else q["numeric_answer"] + rnd.randint(1, 9))
                    elif q["kind"] == "short":
                        resp = q["short_answers"].split("|")[0] if good else "not sure"
                    else:
                        resp = "A derivative or an effect depends on the system. For example, " + rnd.choice(["a car speeding up", "a population growing", "prices rising", "a loop running"]) + ", which shows the idea in practice."
                    if rnd.random() < 0.03:
                        resp = ""
                    db.insert("answers", {"attempt_id": aid, "question_id": qid, "response": resp, "flagged": 1 if rnd.random() < 0.05 else 0, "saved": core.stamp(start + timedelta(minutes=rnd.randint(1, e["minutes"] - 1)))})
                hub.finish(aid, auto=rnd.random() < 0.04)
                sub = start + timedelta(minutes=rnd.randint(max(5, e["minutes"] // 2), e["minutes"]))
                db.update("attempts", aid, {"submitted": core.stamp(sub)})
                # mark most essays, leave some waiting for the examiner (E9)
                essays = db.rows("SELECT a.id, aq.points FROM answers a JOIN attempt_questions aq ON aq.attempt_id = a.attempt_id AND aq.question_id = a.question_id JOIN questions q ON q.id = a.question_id WHERE a.attempt_id = ? AND q.kind = 'essay' AND a.score IS NULL", [aid])
                waiting = rnd.random() < (0.15 if phase == "closed" else 0.6)
                for a in essays:
                    if not waiting:
                        sc = round(a["points"] * min(1, max(0.2, skill[sid] + rnd.uniform(-0.2, 0.1))) * 2) / 2
                        db.run("UPDATE answers SET score = ?, graded_by = ?, feedback = ? WHERE id = ?", [sc, e["examiner_id"], rnd.choice(["Clear and on topic.", "Good example, add more detail.", "Partly correct.", "Well argued."]), a["id"]])
                hub.total(aid)
                if rnd.random() < 0.05 and phase == "closed":                  # proctor flags (E13)
                    for _ in range(rnd.randint(1, 4)):
                        db.insert("proctor_flags", {"attempt_id": aid, "kind": rnd.choice(core.FLAG_KINDS), "at": core.stamp(start + timedelta(minutes=rnd.randint(2, 20))), "detail": "", "status": "open"})
                    db.update("attempts", aid, {"flags": int(db.value("SELECT COUNT(*) FROM proctor_flags WHERE attempt_id = ?", [aid]))})

    # ---- a few attempts still running (live monitor)
    for eid, phase, code in exam_ids:
        if phase == "open" and code in ("MATH101", "PHY110", "ECO101"):
            e = hub.exam(eid)
            for sid in rnd.sample([r["student_id"] for r in db.rows("SELECT student_id FROM enrollments WHERE course_id = ?", [e["course_id"]]) if not db.value("SELECT 1 FROM attempts WHERE exam_id = ? AND student_id = ?", [eid, r["student_id"]], 0)], 2):
                start = now - timedelta(minutes=rnd.randint(3, 12))
                aid = db.insert("attempts", {"exam_id": eid, "student_id": sid, "number": 1, "started": core.stamp(start), "deadline": core.stamp(start + timedelta(minutes=e["minutes"])), "status": "in_progress", "flags": 0, "auto_submitted": 0})
                for i, (qid, pts) in enumerate(hub.pick_questions(e, aid)):
                    opts = [o["id"] for o in db.rows("SELECT id FROM options WHERE question_id = ? ORDER BY pos", [qid])]
                    db.insert("attempt_questions", {"attempt_id": aid, "question_id": qid, "pos": i + 1, "points": pts, "option_order": ",".join(str(x) for x in core.shuffled(opts, aid, qid))})
                if rnd.random() < 0.6:
                    db.insert("proctor_flags", {"attempt_id": aid, "kind": "tab switch", "at": core.stamp(), "detail": "", "status": "open"})
                    db.update("attempts", aid, {"flags": 1})

    # ---- accommodations, regrades, certificates already issued by hub.after_graded, announcements, notifications
    for eid, phase, code in exam_ids[:30:5]:
        for sid in rnd.sample([r["student_id"] for r in db.rows("SELECT student_id FROM enrollments WHERE course_id = ?", [hub.exam(eid)["course_id"]])], 2):
            db.insert("accommodations", {"exam_id": eid, "student_id": sid, "extra_pct": rnd.choice([25, 50]), "extra_attempts": rnd.choice([0, 1]), "note": "Approved by student services"})
    for a in db.rows("SELECT a.attempt_id, a.question_id FROM answers a JOIN attempts t ON t.id = a.attempt_id JOIN questions q ON q.id = a.question_id WHERE t.status = 'graded' AND q.kind IN ('essay','short') AND a.score IS NOT NULL LIMIT 40"):
        if rnd.random() < 0.2:
            st = rnd.choice(["open", "open", "accepted", "rejected"])
            db.insert("regrades", {"attempt_id": a["attempt_id"], "question_id": a["question_id"], "reason": rnd.choice(["I think my example answers the question fully.", "The accepted answer should include my wording.", "Please check the rubric, I covered each point."]),
                                   "status": st, "reply": "" if st == "open" else "Reviewed again.", "created": ts(-rnd.randint(1, 8)), "new_score": None})
    for code, cid in course_ids.items():
        owner = 2 + list(course_ids).index(code) % 6
        db.insert("announcements", {"course_id": cid, "author_id": owner, "title": "Exam week guide", "body": "Bring a charged laptop. The timer starts when you press Start and cannot be paused.", "created": ts(-3)})
        db.insert("announcements", {"course_id": cid, "author_id": owner, "title": "Practice test is open", "body": "Try the practice test to see the exam interface. It does not count toward your grade.", "created": ts(-1)})
    demo = students[0]
    hub.notify(demo, "Welcome to ExamHall", "Your exams and results appear here.", "s/home")
    hub.notify(demo, "Final exam is open", "Check your exam list.", "s/exams")
    for r in db.rows("SELECT id FROM exams WHERE status = 'published' AND closes > ? LIMIT 4", [ts()]):
        pass

    # ---- live quizzes: two finished, one waiting for players
    for i, code in enumerate(["CS101", "BIO101", "MATH101"]):
        cid = course_ids[code]
        owner = 2 + list(course_ids).index(code) % 6
        sid_ = db.insert("live_sessions", {"course_id": cid, "host_id": owner, "title": f"{code} review game", "pin": f"{rnd.randint(100000, 999999)}", "status": "finished" if i < 2 else "lobby", "current": 0, "created": ts(-i)})
        qids = bank[code]["single"][:6]
        lqs = [db.insert("live_questions", {"session_id": sid_, "question_id": q, "pos": p + 1, "seconds": 20}) for p, q in enumerate(qids)]
        if i < 2:
            db.update("live_sessions", sid_, {"current": len(lqs)})
        players = rnd.sample([r["student_id"] for r in db.rows("SELECT student_id FROM enrollments WHERE course_id = ? AND student_id <> ?", [cid, demo])], 10 if i < 2 else 3)
        for stu in players:
            pid = db.insert("live_players", {"session_id": sid_, "student_id": stu, "nickname": " ".join(w[:1] if k else w for k, w in enumerate(db.value("SELECT name FROM users WHERE id = ?", [stu], "").split()[:2])), "score": 0, "streak": 0})
            if i == 2:
                continue
            streak, total = 0, 0
            for lq, q in zip(lqs, qids):
                opts = db.rows("SELECT id, correct FROM options WHERE question_id = ?", [q])
                ok = rnd.random() < skill[stu]
                pick = next(o for o in opts if bool(o["correct"]) == ok) if any(bool(o["correct"]) == ok for o in opts) else opts[0]
                ms = rnd.randint(1500, 17000)
                pts = core.live_points(bool(pick["correct"]), ms, 20, streak)
                streak = streak + 1 if pick["correct"] else 0
                total += pts
                db.insert("live_answers", {"session_id": sid_, "player_id": pid, "live_question_id": lq, "option_id": pick["id"], "correct": int(pick["correct"]), "ms": ms, "points": pts})
            db.update("live_players", pid, {"score": total, "streak": streak})

    # ---- activity log
    for i in range(60):
        actor = 2 + i % 6
        db.insert("activity_log", {"at": ts(-i / 3), "actor_id": actor, "action": rnd.choice(["exam.publish", "question.save", "exam.save", "answer.mark", "accommodation.save", "flags.cleared"]), "subject": f"EX{rnd.randint(1, 60)}", "detail": ""})
    db.close()
