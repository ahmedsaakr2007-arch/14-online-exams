"""Regenerate the four ExamHall diagrams (needs Graphviz `dot` and matplotlib).

    python docs/make_diagrams.py
"""

from __future__ import annotations

import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = "DejaVu Sans"
HEAD = f'bgcolor="white"; node [fontname="{FONT}", fontsize=11]; edge [fontname="{FONT}", fontsize=9, color="#54657a"];'

USE_CASE = f"""digraph usecase {{ rankdir=LR; {HEAD}
  st [label="Student", shape=box, style="rounded,filled", fillcolor="#E6D9F7"];
  ex [label="Examiner", shape=box, style="rounded,filled", fillcolor="#FFE2C2"];
  adm [label="Admin", shape=box, style="rounded,filled", fillcolor="#FAD0D1"];
  node [shape=ellipse, style=filled, fillcolor="white", color="#46178F"];
  a1 [label="Take a timed exam"]; a2 [label="Review result, ask regrade"]; a3 [label="Play live quiz"]; a4 [label="Get certificate"];
  node [color="#F98012"];
  b1 [label="Question bank and pools"]; b2 [label="Build and publish exam"]; b3 [label="Mark essays, regrades"]; b4 [label="Review proctor flags"]; b5 [label="Host live quiz"];
  node [color="#C81E22"];
  c1 [label="Dashboard and reports"]; c2 [label="People and roles"]; c3 [label="Activity and settings"];
  st -> a1; st -> a2; st -> a3; st -> a4; ex -> b1; ex -> b2; ex -> b3; ex -> b4; ex -> b5; adm -> c1; adm -> c2; adm -> c3;
}}"""

DATA_FLOW = f"""digraph dfd {{ rankdir=LR; {HEAD}
  user [label="Student, examiner or admin", shape=box];
  web [label="Browser app\\n(HTML, CSS, JS)", shape=ellipse, style=filled, fillcolor="#DCE8FF"];
  api [label="JSON API", shape=ellipse, style=filled, fillcolor="#E6E6E6"];
  hub [label="ExamHallHub\\nrules E1-E20", shape=ellipse, style=filled, fillcolor="#E6D9F7"];
  db [label="SQLite\\n26 tables", shape=cylinder, style=filled, fillcolor="#FFF1CC"];
  user -> web [label="clicks"]; web -> api [label="fetch"]; api -> hub [label="call"]; hub -> db [label="SQL"]; db -> hub; hub -> api; api -> web [label="JSON"];
}}"""

ACTIVITY = f"""digraph act {{ rankdir=TB; {HEAD} node [shape=box, style="rounded,filled", fillcolor="white", color="#46178F"];
  subgraph cluster_u {{ label="Student"; style=filled; fillcolor="#F4F4F4"; a1 [label="Open exam, enter code"]; a2 [label="Answer, flag, autosave"]; a3 [label="Submit or time runs out"]; a4 [label="See result, ask regrade"]; }}
  subgraph cluster_s {{ label="System"; style=filled; fillcolor="#E6D9F7"; b1 [label="E1, E2: window, enrolment, attempts"]; b2 [label="E3, E5: server deadline, shuffled order"]; b3 [label="E4, E7-E10: auto-mark, essays wait"]; b4 [label="E14, E15, E18: review, regrade, certificate"]; }}
  a1 -> b1 -> a2 -> b2 -> a3 -> b3 -> a4 -> b4;
}}"""

def render_dot(name: str, src: str) -> None:
    path = os.path.join(HERE, name + ".dot")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(src)
    subprocess.run(["dot", "-Tpng", "-Gdpi=130", path, "-o", os.path.join(HERE, name + ".png")], check=True)


def sequence() -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    actors = ["Student", "Browser", "API", "ExamHallHub", "SQLite"]
    msgs = [(0, 1, "click Submit exam"), (1, 2, "POST /api/attempt/submit"), (2, 3, "submit_attempt()"), (3, 4, "read answers, options, key"), (4, 3, "rows"), (3, 4, "UPDATE answers.score (E7, E8)"), (3, 4, "UPDATE attempts, certificate (E10, E18)"), (3, 2, "score, grade, waiting essays"), (2, 1, "JSON"), (1, 0, "result page opens")]
    fig, ax = plt.subplots(figsize=(11, 7))
    for i, a in enumerate(actors):
        ax.text(i, 0.3, a, ha="center", fontsize=11, bbox=dict(boxstyle="round", fc="#DCE8FF", ec="#46178F"))
        ax.plot([i, i], [0, -len(msgs) - 0.5], color="#9ca3af", lw=1, ls="--")
    for n, (a, b, t) in enumerate(msgs):
        y = -n - 0.5
        ax.annotate("", xy=(b, y), xytext=(a, y), arrowprops=dict(arrowstyle="->", color="#46178F"))
        ax.text((a + b) / 2, y + 0.1, t, ha="center", fontsize=9)
    ax.set_xlim(-0.5, 4.5)
    ax.set_ylim(-len(msgs) - 1, 1)
    ax.axis("off")
    fig.savefig(os.path.join(HERE, "03-sequence-diagram.png"), dpi=130, bbox_inches="tight")


if __name__ == "__main__":
    render_dot("01-use-case-diagram", USE_CASE)
    render_dot("02-activity-diagram", ACTIVITY)
    render_dot("04-data-flow-diagram", DATA_FLOW)
    sequence()
