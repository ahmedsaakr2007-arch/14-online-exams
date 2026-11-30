"""Pure business rules of ExamHall (no database here, so they are easy to test).

Rules E1-E20 live next to the code that enforces them:
  E1  an exam can be taken only between its open and close time, by an enrolled student, with the access code when it has one
  E2  a student has at most the allowed attempts (plus accommodation attempts); a second attempt cannot start while one is open
  E3  the timer is checked on the server: the deadline is start + minutes + extra time, never later than the close time
  E4  a late save or submit is refused; an attempt past its deadline is auto-submitted with what was saved
  E5  questions and options are shuffled per attempt with a fixed seed, so a reload shows the same order
  E6  a random pool picks questions by tag and difficulty without repeating a question already in the exam
  E7  single choice, true/false, numeric (with tolerance) and short text are marked automatically; multi choice gives credit for correct picks and removes it for wrong ones
  E8  negative marking removes a fraction of the points for a wrong single, true/false or numeric answer; the score of a question never goes below 0
  E9  essay answers wait for the examiner and are marked against a rubric; the attempt stays "submitted" until every essay is marked
  E10 the final score is the sum of question scores; pass mark compares the percentage with the exam pass mark
  E11 answers are saved as the student types (autosave) and a flagged question is remembered for review
  E12 accommodations add extra time in percent and extra attempts for one student on one exam
  E13 a proctor flag (tab switch, copy, paste, fullscreen exit) is logged; 3 open flags mark the attempt for review, 6 void it
  E14 results and correct answers are shown by the exam setting: never, after submit, after close
  E15 a regrade request needs a marked essay or short question, one per question and attempt, answered by the examiner
  E16 a question used by a published exam cannot be deleted, only retired; a published exam cannot lose questions
  E17 an exam is published only with a title, at least 1 question (or pool), points above 0 and a window that opens before it closes
  E18 a certificate with a unique code is issued for a passed attempt of a certificate exam, once per attempt
  E19 live quiz: points = 1000 x (1 - answer time / question time / 2) for a correct answer, plus a streak bonus of 100 per answer in a row (max 500)
  E20 live quiz: one answer per player and question, no answers after the question time, the PIN is 6 digits and unique among running sessions
"""

from __future__ import annotations

import hashlib
import random
from datetime import datetime, timedelta

KINDS = ["single", "multi", "truefalse", "numeric", "short", "essay"]
DIFFICULTY = ["easy", "medium", "hard"]
AUTO_KINDS = {"single", "multi", "truefalse", "numeric", "short"}
FLAG_KINDS = ["tab switch", "copy", "paste", "fullscreen exit", "right click", "long idle"]
FLAG_REVIEW = 3
FLAG_VOID = 6
SHOW_MODES = ["never", "after_submit", "after_close"]
GRADE_BANDS = [(90, "A"), (80, "B"), (70, "C"), (60, "D"), (0, "F")]
LIVE_COLORS = ["#E21B3C", "#1368CE", "#D89E00", "#26890C"]


def now() -> datetime:
    return datetime.now()


def stamp(dt: datetime | None = None) -> str:
    return (dt or now()).strftime("%Y-%m-%d %H:%M:%S")


def parse(text: str) -> datetime:
    return datetime.strptime(text[:19], "%Y-%m-%d %H:%M:%S") if len(text) > 16 else datetime.strptime(text[:16], "%Y-%m-%d %H:%M")


def letter(pct: float) -> str:
    for low, name in GRADE_BANDS:
        if pct >= low:
            return name
    return "F"


def split(text: str) -> list[str]:
    return [x.strip().lower() for x in str(text or "").replace(";", "|").replace("\n", "|").split("|") if x.strip()]


def deadline(start: datetime, minutes: int, extra_pct: int, closes: datetime) -> datetime:
    """E3 and E12: start + minutes + extra time, never after the close time."""
    total = minutes * (100 + max(0, extra_pct)) / 100
    return min(start + timedelta(minutes=total), closes + timedelta(minutes=0))


def seeded(attempt_id: int, question_id: int = 0) -> random.Random:
    """E5: the same attempt always gives the same order."""
    digest = hashlib.sha256(f"{attempt_id}:{question_id}".encode()).hexdigest()
    return random.Random(int(digest[:12], 16))


def shuffled(items: list, attempt_id: int, question_id: int = 0) -> list:
    out = list(items)
    seeded(attempt_id, question_id).shuffle(out)
    return out


def norm(text: str) -> str:
    return " ".join(str(text or "").lower().replace(".", " ").replace(",", " ").split())


def mark(kind: str, points: float, response: str, correct_ids: set[int], numeric: float | None, tol: float, shorts: list[str], negative: float) -> float | None:
    """E7 and E8: score of one answer, or None when an examiner must mark it (E9)."""
    if kind == "essay":
        return None
    resp = str(response or "").strip()
    if kind in ("single", "truefalse"):
        if not resp:
            return 0.0
        ok = {int(resp)} == correct_ids if resp.lstrip("-").isdigit() else False
        return points if ok else -points * negative
    if kind == "multi":
        picked = {int(x) for x in resp.split(",") if x.strip().isdigit()}
        if not picked or not correct_ids:
            return 0.0
        good = len(picked & correct_ids)
        bad = len(picked - correct_ids)
        return max(0.0, points * (good - bad) / len(correct_ids))
    if kind == "numeric":
        try:
            value = float(resp)
        except ValueError:
            return 0.0 if not resp else -points * negative
        ok = numeric is not None and abs(value - numeric) <= tol + 1e-9
        return points if ok else -points * negative
    if kind == "short":
        return points if norm(resp) in [norm(x) for x in shorts] and resp else 0.0
    return 0.0


def live_points(correct: bool, ms: int, seconds: int, streak: int) -> int:
    """E19."""
    if not correct:
        return 0
    frac = min(1.0, max(0.0, ms / (seconds * 1000)))
    base = round(1000 * (1 - frac / 2))
    return base + min(500, 100 * max(0, streak))
