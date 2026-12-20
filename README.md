# StudentPlanner

A Georgian-language task planner with a Python REST API, SQLite storage and an optional daily Telegram digest. Students can set deadlines and priorities, mark work complete and see their progress in the browser.

[Web interface](index.html) · [REST API](server.py) · [Telegram workflow](workflow.json) · [Tests](test_tasks.py)

```mermaid
flowchart LR
  UI[Browser] <-->|JSON| API[Python server]
  API <--> DB[(SQLite)]
  T[Manual or 09:00 Tbilisi] --> N[n8n]
  N -->|GET tasks| API
  N --> F[Open tasks only] --> TG[Telegram]
```

## Run locally

From the project directory, use Python 3.11 or newer. The app uses the standard library.

```powershell
python database.py
python server.py
```

Open [the planner](http://127.0.0.1:8000/) and create a sample task. The database lives in `tasks.db`. Keep the server local. It binds to loopback and has no user login.

## API

| Request | Purpose |
| --- | --- |
| `GET /api/tasks` | List tasks, newest ID first |
| `POST /api/tasks` | Create a task with a required title |
| `GET /api/tasks/{id}` | Read one task |
| `PUT /api/tasks/{id}` | Update selected fields |
| `DELETE /api/tasks/{id}` | Remove one task |

Example JSON request body for a new task

```json
{"title":"მათემატიკის გამეორება","priority":"high","due_date":"2030-05-01"}
```

Use `low`, `medium` or `high` for priority and a Boolean for `completed`. Dates use YYYY-MM-DD.

## Telegram digest

1. Import [workflow.json](workflow.json) in n8n. Keep it inactive while configuring.
2. In **Fetch Tasks**, check that n8n can reach `/api/tasks`. The template uses `host.docker.internal:8000` for Docker Desktop. Native n8n on the same host can use `127.0.0.1:8000`. If Docker cannot reach the loopback service, check host networking before changing the server binding.
3. Start a private conversation with your bot. Select a Telegram credential and replace the chat ID placeholder in **Send Telegram Digest**.
4. For a preview, execute only through **Format Georgian Digest**. A full manual run can send a real message. With one open task and one completed task, only the open task should appear. An empty result produces no message. Long digests show the newest tasks that fit and include a count of the remaining tasks. Titles are escaped for Telegram HTML.
5. Publish only when ready for daily delivery at 09:00 Asia/Tbilisi. Both the API and n8n must be running.

## Tests

```powershell
python -m unittest -v test_tasks
```

Tests use a temporary database to check creation, updates, listing, deletion, invalid input and missing records. Telegram delivery and the browser UI require separate checks.

## სწრაფი დაწყება

პროექტის საქაღალდეში გაუშვი `python database.py`, შემდეგ `python server.py` და გახსენი [დავალებების სია](http://127.0.0.1:8000/). Telegram-ის ანგარიშისთვის n8n-ში შემოიტანე `workflow.json` და მიუთითე შენი ბოტი და პირადი Chat ID.

For conversational planning, connect [Student AI Agent](https://github.com/ruxoruxo3-cell/Student-AI-Agent) to the same API.
