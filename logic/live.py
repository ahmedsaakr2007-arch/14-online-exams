"""Live quiz mode (Kahoot style): a host runs questions, players answer on coloured tiles, a leaderboard ranks them."""

from __future__ import annotations

import random
from typing import Any

from logic import core
from logic.base import BaseMixin


class LiveMixin(BaseMixin):
    def live_list(self, uid: int) -> list[dict[str, Any]]:
        if self.is_examiner(uid):
            sql = "SELECT s.*, c.code FROM live_sessions s JOIN courses c ON c.id = s.course_id"
            args: list[Any] = []
            if not self.is_admin(uid):
                sql += " WHERE s.host_id = ?"
                args.append(uid)
            rows = self.db.rows(sql + " ORDER BY s.id DESC LIMIT 40", args)
        else:
            rows = self.db.rows("SELECT s.*, c.code FROM live_sessions s JOIN courses c ON c.id = s.course_id JOIN enrollments en ON en.course_id = s.course_id WHERE en.student_id = ? ORDER BY s.id DESC LIMIT 40", [uid])
        for r in rows:
            r["players"] = int(self.db.value("SELECT COUNT(*) FROM live_players WHERE session_id = ?", [r["id"]]))
            r["questions"] = int(self.db.value("SELECT COUNT(*) FROM live_questions WHERE session_id = ?", [r["id"]]))
        return rows

    def create_live(self, uid: int, course_id: int, title: str, question_ids: list[int], seconds: int) -> dict[str, Any]:
        self.need(self.is_examiner(uid) and self.can_manage(uid, course_id), "Only the course examiner hosts a live quiz.")
        self.need(len(title.strip()) >= 4, "Give the quiz a title.")
        self.need(5 <= seconds <= 120, "Time per question is 5 to 120 seconds.")
        valid = [q["id"] for q in self.db.rows("SELECT id FROM questions WHERE course_id = ? AND status = 'active' AND kind IN ('single','truefalse')", [course_id]) if q["id"] in question_ids]
        self.need(len(valid) >= 2, "Pick at least 2 single choice or true/false questions.")
        pin = self.new_pin()
        sid = self.db.insert("live_sessions", {"course_id": course_id, "host_id": uid, "title": title.strip(), "pin": pin, "status": "lobby", "current": 0, "created": core.stamp()})
        for i, qid in enumerate(valid):
            self.db.insert("live_questions", {"session_id": sid, "question_id": qid, "pos": i + 1, "seconds": seconds})
        self.log(uid, "live.create", f"L{sid}", pin)
        return {"id": sid, "pin": pin}

    def new_pin(self) -> str:
        """E20: six digits, unique among sessions that are not finished."""
        while True:
            pin = f"{random.randint(0, 999999):06d}"
            if not self.db.value("SELECT 1 FROM live_sessions WHERE pin = ? AND status <> 'finished'", [pin], 0):
                return pin

    def live_session(self, sid: int) -> dict[str, Any]:
        s = self.db.row("SELECT s.*, c.code, c.title AS course_title FROM live_sessions s JOIN courses c ON c.id = s.course_id WHERE s.id = ?", [sid])
        self.need(s is not None, "Live quiz not found.")
        assert s is not None
        return s

    def join_live(self, uid: int, pin: str, nickname: str) -> dict[str, Any]:
        self.need(self.role(uid) == "student", "Only students join with a PIN.")
        s = self.db.row("SELECT * FROM live_sessions WHERE pin = ? AND status <> 'finished'", [pin.strip()])
        self.need(s is not None, "No live quiz with that PIN.", "E20")
        assert s is not None
        self.need(self.enrolled(uid, s["course_id"]), "You are not enrolled in this course.")
        nick = (nickname.strip() or self.user(uid)["name"].split()[0])[:16]
        self.db.run("INSERT OR IGNORE INTO live_players (session_id, student_id, nickname, score, streak) VALUES (?, ?, ?, 0, 0)", [s["id"], uid, nick])
        return {"session": s["id"]}

    def live_view(self, uid: int, sid: int) -> dict[str, Any]:
        s = self.live_session(sid)
        host = s["host_id"] == uid or self.is_admin(uid)
        lq = self.db.rows("SELECT * FROM live_questions WHERE session_id = ? ORDER BY pos", [sid])
        cur = lq[s["current"] - 1] if 1 <= s["current"] <= len(lq) else None
        out: dict[str, Any] = {"session": s, "host": host, "total": len(lq), "question": None, "board": self.board(sid), "me": None}
        me = self.db.row("SELECT * FROM live_players WHERE session_id = ? AND student_id = ?", [sid, uid])
        if me:
            rank = next((i + 1 for i, p in enumerate(out["board"]) if p["id"] == me["id"]), 0)
            out["me"] = {**me, "rank": rank}
        if cur and s["status"] == "running":
            q = self.db.row("SELECT prompt, kind FROM questions WHERE id = ?", [cur["question_id"]])
            assert q is not None
            opts = self.db.rows("SELECT id, text, correct FROM options WHERE question_id = ? ORDER BY pos", [cur["question_id"]])
            answered = int(self.db.value("SELECT COUNT(*) FROM live_answers WHERE live_question_id = ?", [cur["id"]]))
            mine = self.db.row("SELECT option_id, correct, points FROM live_answers WHERE live_question_id = ? AND player_id = ?", [cur["id"], me["id"]]) if me else None
            revealed = bool(mine) or host and False
            out["question"] = {"id": cur["id"], "pos": cur["pos"], "seconds": cur["seconds"], "prompt": q["prompt"], "answered": answered, "players": len(out["board"]), "mine": mine,
                               "options": [{"id": o["id"], "text": o["text"], "color": core.LIVE_COLORS[i % 4], **({"correct": o["correct"]} if host or revealed else {})} for i, o in enumerate(opts)],
                               "counts": {r["option_id"]: r["n"] for r in self.db.rows("SELECT option_id, COUNT(*) AS n FROM live_answers WHERE live_question_id = ? GROUP BY option_id", [cur["id"]])} if host or revealed else {}}
        return out

    def board(self, sid: int) -> list[dict[str, Any]]:
        return self.db.rows("SELECT id, nickname, score, streak FROM live_players WHERE session_id = ? ORDER BY score DESC, nickname LIMIT 50", [sid])

    def live_step(self, uid: int, sid: int, action: str) -> dict[str, Any]:
        s = self.live_session(sid)
        self.need(s["host_id"] == uid or self.is_admin(uid), "Only the host controls the quiz.")
        total = int(self.db.value("SELECT COUNT(*) FROM live_questions WHERE session_id = ?", [sid]))
        if action == "start":
            self.need(s["status"] == "lobby", "The quiz already started.")
            self.need(int(self.db.value("SELECT COUNT(*) FROM live_players WHERE session_id = ?", [sid])) >= 1, "Wait for at least one player.")
            self.db.update("live_sessions", sid, {"status": "running", "current": 1})
        elif action == "next":
            self.need(s["status"] == "running", "The quiz is not running.")
            if s["current"] >= total:
                self.db.update("live_sessions", sid, {"status": "finished"})
            else:
                self.db.update("live_sessions", sid, {"current": s["current"] + 1})
        elif action == "end":
            self.db.update("live_sessions", sid, {"status": "finished"})
        else:
            self.need(False, "Unknown action.")
        self.log(uid, "live." + action, f"L{sid}")
        return self.live_view(uid, sid)

    def live_answer(self, uid: int, sid: int, option_id: int, ms: int) -> dict[str, Any]:
        s = self.live_session(sid)
        self.need(s["status"] == "running", "The quiz is not running.", "E20")
        me = self.db.row("SELECT * FROM live_players WHERE session_id = ? AND student_id = ?", [sid, uid])
        self.need(me is not None, "Join the quiz first.")
        assert me is not None
        cur = self.db.row("SELECT * FROM live_questions WHERE session_id = ? AND pos = ?", [sid, s["current"]])
        assert cur is not None
        self.need(not self.db.value("SELECT 1 FROM live_answers WHERE player_id = ? AND live_question_id = ?", [me["id"], cur["id"]], 0), "You already answered.", "E20")
        self.need(0 <= ms <= cur["seconds"] * 1000 + 1500, "Time is up.", "E20")
        opt = self.db.row("SELECT * FROM options WHERE id = ? AND question_id = ?", [option_id, cur["question_id"]])
        self.need(opt is not None, "Unknown option.")
        assert opt is not None
        ok = bool(opt["correct"])
        streak = me["streak"] + 1 if ok else 0
        pts = core.live_points(ok, ms, cur["seconds"], me["streak"])
        self.db.insert("live_answers", {"session_id": sid, "player_id": me["id"], "live_question_id": cur["id"], "option_id": option_id, "correct": 1 if ok else 0, "ms": ms, "points": pts})
        self.db.run("UPDATE live_players SET score = score + ?, streak = ? WHERE id = ?", [pts, streak, me["id"]])
        return {"correct": ok, "points": pts, "streak": streak}
