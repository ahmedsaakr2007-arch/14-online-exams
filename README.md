# ExamHall

An online exam system: questions live in a bank with tags and difficulty, an examiner assembles an exam from the bank or from a random pool, students sit a timed attempt with the questions and options shuffled for them, and the paper is marked on submit with a breakdown per question and a mark per answer.

| Screenshot | What it shows |
| --- | --- |
| ![The question bank](docs/screenshots/01-question-bank.png) | The question bank: every question with its course, type, difficulty and tags, filtered the way an examiner works. |
| ![The exam builder](docs/screenshots/02-exam-builder.png) | The exam builder: the settings, the questions in order with their marks and the section each one sits in, and the sections of the paper with their own time and wrong-answer penalty. |
| ![A student sitting the exam](docs/screenshots/05-student-exam.png) | A student sitting the exam: the section the question belongs to, the countdown, one question at a time, and the navigator grouped by section with answered and flagged marks. |
| ![The results](docs/screenshots/03-results.png) | Results: the attempts for an exam with the score and the pass mark. |
| ![A result broken down by section](docs/screenshots/07-result-by-section.png) | A marked attempt: the score for each section of the paper, then every question with the right answer, the explanation and the regrade request. |
| ![The question bank at phone width](docs/screenshots/04-question-bank-phone.png) | The bank at 390 px wide: each question stacks as a block with its fields labelled. |
| ![A student on a phone](docs/screenshots/06-student-exam-phone.png) | The same exam at 390 px wide: the section heading, the question and the section-grouped navigator all fit the phone. |

The database that ships with the app is made-up sample data: invented courses, invented students and invented questions for a fictional institution. Nothing in it is a real exam or a real student.

---

## Desktop window

`python app.py` opens the app in a window of its own, never in a browser tab:

1. **pywebview** - a real desktop window (WebView2 on Windows). Install it once with
   `pip install pywebview`. The app still runs without it.
2. **Microsoft Edge or Google Chrome in app mode** - a window with no tabs and no
   address bar, used when pywebview is not installed.
3. **Your default browser** - the last resort, so the app always opens.

The server picks a free port every time, so all the projects can run at the same
time. Closing the window stops the server.

| Switch | What it does |
|---|---|
| `python app.py` | open the app window (the normal way) |
| `python app.py --browser` | use the default browser instead of a window |
| `python app.py --no-window` | serve only, open nothing (tests, servers) |
| `python app.py --check` | build everything and exit |

Building the .exe with auto-py-to-exe: **One File**, **Window Based**, Script
Location `app.py`, Additional Files `web` -> `web` and `data` -> `data`, an icon of your own
(this repository does not ship one), and in Advanced -> Hidden Imports add `webview`,
`webview.platforms.winforms`, `webview.platforms.edgechromium`, `clr` and
`clr_loader`. PyInstaller's bundled hooks then copy the WebView2 and .NET files
by themselves.

## Diagrams

The four design diagrams for the project, drawn before the build, are in `docs/`:

![Use case diagram](docs/01-use-case-diagram.png)
![Activity diagram](docs/02-activity-diagram.png)
![Sequence diagram](docs/03-sequence-diagram.png)
![Data flow diagram](docs/04-data-flow-diagram.png)

## Licence

MIT, in [LICENSE](LICENSE).
