"""Shared helpers for the ExamHall logic mixins."""

from __future__ import annotations

from typing import Any

from data.database import Database
from logic import core
from logic.exceptions import ValidationError


class BaseMixin:
    db: Database

    def need(self, ok: bool, message: str, rule: str | None = None) -> None:
        if not ok:
            raise ValidationError(message, rule)

    def log(self, actor: int | None, action: str, subject: str = "", detail: str = "") -> None:
        self.db.insert("activity_log", {"at": core.stamp(), "actor_id": actor, "action": action, "subject": subject, "detail": detail})

    def notify(self, user_id: int, title: str, body: str = "", link: str = "") -> None:
        self.db.insert("notifications", {"user_id": user_id, "title": title, "body": body, "link": link, "created": core.stamp(), "read": 0})

    def setting(self, key: str, default: str = "") -> str:
        return str(self.db.value("SELECT value FROM settings WHERE key = ?", [key], default))

    def user(self, uid: int) -> dict[str, Any]:
        row = self.db.row("SELECT * FROM users WHERE id = ?", [uid])
        self.need(row is not None, "Person not found.")
        assert row is not None
        return row

    def role(self, uid: int) -> str:
        return str(self.db.value("SELECT role FROM users WHERE id = ?", [uid], ""))

    def is_examiner(self, uid: int) -> bool:
        return self.role(uid) in ("examiner", "admin")

    def is_admin(self, uid: int) -> bool:
        return self.role(uid) == "admin"

    def exam(self, eid: int) -> dict[str, Any]:
        row = self.db.row("SELECT e.*, c.code AS course_code, c.title AS course_title, c.color, c.examiner_id FROM exams e JOIN courses c ON c.id = e.course_id WHERE e.id = ?", [eid])
        self.need(row is not None, "Exam not found.")
        assert row is not None
        return row

    def can_manage(self, uid: int, course_id: int) -> bool:
        if self.is_admin(uid):
            return True
        return bool(self.db.value("SELECT 1 FROM courses WHERE id = ? AND examiner_id = ?", [course_id, uid], 0))

    def enrolled(self, uid: int, course_id: int) -> bool:
        return bool(self.db.value("SELECT 1 FROM enrollments WHERE student_id = ? AND course_id = ?", [uid, course_id], 0))
