# Setup Guide — IT Support Command Center

This guide explains how to install, configure, run and verify the IT Support Command Center on **Windows, Linux and macOS**, including Python 3.13 setup and Groq API configuration.

> **Recommended Python version: 3.13.** Use a fresh virtual environment inside the project directory. Do not install project dependencies globally.

## 1. Prerequisites

- Git or a ZIP copy of this repository.
- Python 3.13.
- Internet access to install Python packages and (when enabled) call Groq.
- A terminal: PowerShell on Windows, Terminal on macOS, or a shell on Linux.
- Optional: a Groq account and API key. The application can also start in mock mode without a Groq key.

### Why Python 3.13?

During setup, a Python 3.14 environment encountered a PyO3 / `pydantic-core` build compatibility error: the installed build path reported support only through Python 3.13. Using Python 3.13 avoids that specific compatibility problem and is the tested setup choice for this project. This is why the commands below explicitly select Python 3.13.

## 2. Install Python 3.13

### Windows

1. Open the official Python downloads page: <https://www.python.org/downloads/>.
2. Download the Python 3.13 Windows installer (64-bit for most modern Windows PCs).
3. Run the installer. Enable **Add Python to PATH** if the installer offers that option.
4. Complete the installation.
5. Open a new PowerShell window and list installed Python interpreters:

```powershell
py -0p
```

The command `py -0p` lists installed Python versions and their executable paths. It is not `python -m v0`.

6. Confirm Python 3.13 is available:

```powershell
py -3.13 --version
```

Expected output resembles `Python 3.13.x`.

### Linux

Install Python 3.13 and its virtual-environment support using your distribution's supported package manager or Python installation method. Package names and availability vary by distribution and release. After installation, verify:

```bash
python3.13 --version
```

On Debian/Ubuntu-based systems, make sure the matching `venv` package for that Python version is installed if the virtual-environment command reports that `ensurepip` or `venv` is unavailable.

### macOS

Install Python 3.13 from the official Python downloads page (<https://www.python.org/downloads/>) or through a package manager such as Homebrew. Open a new Terminal window and verify:

```bash
python3.13 --version
```

If your system has multiple Python versions, use the explicit `python3.13` command when creating the environment.

## 3. Get the project files

Either download and extract the project ZIP, or clone your repository if it has been published to Git hosting:

```bash
git clone <YOUR_REPOSITORY_URL>
cd IT-Support-Command-Center-main
```

If you are using a ZIP, extract it and open a terminal in the folder that contains `requirements.txt`, `app/`, `config/` and `data/`.

Confirm you are in the project root:

```text
IT-Support-Command-Center-main/
  app/
  config/
  data/
  requirements.txt
  .env.example
```

## 4. Create and activate a virtual environment

### Windows PowerShell

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation for the current session, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

This changes the execution policy only for the current PowerShell process. Alternatively, use Command Prompt activation:

```bat
.venv\Scripts\activate.bat
```

### Linux

```bash
python3.13 -m venv .venv
source .venv/bin/activate
```

### macOS

```bash
python3.13 -m venv .venv
source .venv/bin/activate
```

When activated, the terminal prompt normally begins with `(.venv)`.

Verify the interpreter used by the environment:

```bash
python --version
```

It should report Python 3.13.x.

## 5. Install Python dependencies

With `.venv` activated, run:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The project's dependencies are pinned in `requirements.txt`. If installation fails, read the first package-specific error carefully and confirm that the active interpreter is Python 3.13:

```bash
python --version
python -m pip --version
```

Do not try to fix a compiler error by randomly changing Pydantic or PyO3 versions. First confirm that the correct virtual environment and Python version are active.

## 6. Create the environment file

The application reads `.env` from the repository root.

### Windows PowerShell

```powershell
Copy-Item .env.example .env
```

### Linux / macOS

```bash
cp .env.example .env
```

Open `.env` in VS Code or a text editor. Never commit the real `.env` file; it is listed in `.gitignore`.

### Option A — Run without Groq (mock mode)

The example file defaults to mock mode. You can start the app without an API key:

```dotenv
LLM_PROVIDER=mock
GROQ_API_KEY=
LLM_MODEL=openai/gpt-oss-20b
LLM_BASE_URL=
```

### Option B — Configure Groq

Set the following values in `.env`:

```dotenv
LLM_PROVIDER=groq
GROQ_API_KEY=your_actual_groq_api_key
LLM_MODEL=openai/gpt-oss-20b
LLM_BASE_URL=
```

- `LLM_PROVIDER=groq` selects the Groq provider.
- `GROQ_API_KEY` contains the key generated in your Groq Console.
- `LLM_MODEL` is the model ID sent to Groq. The repository's configured default is `openai/gpt-oss-20b`; confirm it is currently available to your account in the Groq Console.
- `LLM_BASE_URL` can remain blank. The code defaults to `https://api.groq.com/openai/v1`.
- `LLM_API_KEY` can remain blank for Groq when `GROQ_API_KEY` is set.

Do not add quotation marks around the values unless they are actually part of the value. Do not paste the key into source code, frontend JavaScript, screenshots, chat messages or Git commits.

## 7. Create a Groq API key

1. Open the Groq Console: <https://console.groq.com/>.
2. Sign in or create an account.
3. Open the API Keys section: <https://console.groq.com/keys>.
4. Create a new API key. Give it a recognizable label, such as `it-support-command-center-dev`.
5. Copy the key when it is displayed and store it securely. Treat it like a password.
6. Open the project's root `.env` file.
7. Set `LLM_PROVIDER=groq`.
8. Paste the key after `GROQ_API_KEY=`.
9. Keep `LLM_BASE_URL=` blank to use the code's Groq default endpoint.
10. Set `LLM_MODEL` to a model ID currently available to your account. The repository default is `openai/gpt-oss-20b`; model availability and account access can change.
11. Save `.env` and restart the backend. Environment variables are loaded when the application process starts.

Example (replace the placeholder locally; do not publish a real key):

```dotenv
LLM_PROVIDER=groq
GROQ_API_KEY=gsk_REPLACE_WITH_YOUR_OWN_KEY
LLM_MODEL=openai/gpt-oss-20b
LLM_BASE_URL=
```

The backend calls Groq using the OpenAI-compatible endpoint:

```text
https://api.groq.com/openai/v1/chat/completions
```

The API key is sent from the backend in the Authorization header. It must never be sent to the browser.

## 8. Start the application

Make sure the virtual environment is activated and the terminal is in the project root.

```bash
uvicorn app.main:app --reload
```

Expected startup output includes a message similar to:

```text
Uvicorn running on http://127.0.0.1:8000
Application startup complete.
```

Open the application:

- Web UI: <http://127.0.0.1:8000>
- API health: <http://127.0.0.1:8000/health>
- Interactive API docs: <http://127.0.0.1:8000/docs>

To stop the server, focus the terminal and press `Ctrl+C`.

## 9. Verify that the application and API are running

### Health endpoint

Open:

```text
http://127.0.0.1:8000/health
```

Example response when Groq is configured:

```json
{
  "status": "ok",
  "mode": "groq",
  "llm_configured": true,
  "database": "sqlite"
}
```

This endpoint confirms that the application is running, reports the selected provider and checks whether a key is configured. **It does not send a live request to Groq**, so it is not by itself proof that the API key or model is accepted by Groq.

### Dashboard data endpoint

Open:

```text
http://127.0.0.1:8000/api/dashboard
```

It returns persisted conversations, tickets, metrics, security events, flagged knowledge-base articles, outbox records, audit records and L4 metrics.

### Interactive API documentation

Open:

```text
http://127.0.0.1:8000/docs
```

Use this page to inspect the available endpoints and send test requests. It is also the easiest way to confirm that the FastAPI routes are registered.

## 10. Verify a live Groq response

1. Confirm `.env` contains `LLM_PROVIDER=groq` and your key is present.
2. Restart Uvicorn after saving `.env`.
3. Open the web UI at <http://127.0.0.1:8000>.
4. Select employee `amit.s` in the employee selector.
5. Send this knowledge-base-supported message:

```text
My VPN keeps disconnecting every 10 minutes on my MacBook.
```

6. Inspect the chat response and Decision overview.
7. When Groq returns a valid answer and the app validates its citations, the answer trace should report `answer_mode` as `llm_grounded`.
8. If the provider request fails or the model output fails validation, the application may use the safe extractive fallback. That is a functioning fallback, but it is **not** a successful live-Groq test.

You can also open browser Developer Tools → Network → select the `/api/chat` request → inspect the response JSON. Do not copy, expose or share the API key.

## 11. Test the chat API directly

The chat endpoint is `POST /api/chat`. It expects `user_id` and `message`.

### Windows PowerShell

```powershell
$body = @{
  user_id = "amit.s"
  message = "My VPN keeps disconnecting every 10 minutes on my MacBook."
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/api/chat" `
  -ContentType "application/json" `
  -Body $body
```

### Linux / macOS

```bash
curl -X POST http://127.0.0.1:8000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"user_id":"amit.s","message":"My VPN keeps disconnecting every 10 minutes on my MacBook."}'
```

The response includes the conversation ID, answer, category, priority, outcome, article ID, ticket ID when applicable, confidence, reason and trace information.

## 12. Other useful API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Application/provider configuration health |
| GET | `/api/dashboard` | Dashboard data including ticket register and outbox |
| GET | `/api/audit` | Audit log |
| POST | `/api/chat` | Submit a chat request |
| POST | `/api/conversations/{conversation_id}/override` | Record a human override |
| POST | `/api/outbox/retry` | Retry pending ticket outbox records |

### Example human override request

Use an existing conversation ID. The allowed fields are `category`, `priority` and `outcome`. The reason must contain at least 10 characters and the new value must be one of the application's allowed values.

Windows PowerShell example:

```powershell
$body = @{
  actor = "helpdesk.lead"
  field = "priority"
  value = "High"
  reason = "Human review confirms that the business impact requires urgent investigation."
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/api/conversations/1/override" `
  -ContentType "application/json" `
  -Body $body
```

Linux / macOS example:

```bash
curl -X POST http://127.0.0.1:8000/api/conversations/1/override \
  -H 'Content-Type: application/json' \
  -d '{"actor":"helpdesk.lead","field":"priority","value":"High","reason":"Human review confirms that the business impact requires urgent investigation."}'
```

The override is stored separately. It does not rewrite the original AI decision.

## 13. Run automated tests and evaluation

With the virtual environment active:

```bash
python -m unittest discover -s tests -v
python eval/run_eval.py
```

The evaluation runner exercises the assignment's 11 scenarios and additional safety/operations checks. Read the latest output in `eval/results.md` after running it.

For manual testing, see:

- [EXAMPLES.md](EXAMPLES.md) — copy/paste messages for demonstrations.
- [MANUAL_TEST_PLAN.md](MANUAL_TEST_PLAN.md) — step-by-step manual test plan.

## 14. Troubleshooting

### `py -3.13` is not recognized (Windows)

- Reopen PowerShell after installing Python.
- Run `py -0p` to list installed interpreters.
- If Python 3.13 is missing, rerun the Python 3.13 installer and ensure the Python Launcher is installed, or use the full Python 3.13 executable path to create the environment.

### `python3.13` is not found (Linux/macOS)

- Confirm Python 3.13 is installed and available on PATH.
- Use the full executable path if necessary.
- Do not accidentally create the environment with a different Python version.

### PowerShell refuses to activate `.venv`

Run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, then activate again, or use `.venv\Scripts\activate.bat` from Command Prompt.

### PyO3 / `pydantic-core` build error mentioning Python 3.14

The project environment is using Python 3.14 or a build toolchain incompatible with the package version. Recreate the virtual environment with Python 3.13:

```powershell
# Windows PowerShell
Remove-Item -Recurse -Force .venv
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Linux/macOS equivalent:

```bash
rm -rf .venv
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Health reports `mode: mock`

- Check `.env` is in the same directory as `requirements.txt` and `app/`.
- Set `LLM_PROVIDER=groq`.
- Save the file and restart Uvicorn.

### Health reports `llm_configured: false`

- Confirm `GROQ_API_KEY` is set in `.env` and contains the full key.
- Check for accidental spaces around the key.
- Restart Uvicorn after editing `.env`.
- Never paste the key into a support request or screenshot.

### Groq request fails although health is configured

- Confirm the key is active in Groq Console.
- Confirm the model ID is currently available to your account.
- Check internet access and the backend terminal for the provider error.
- Confirm no proxy or firewall is blocking the Groq API endpoint.
- The health endpoint only checks configuration; the live chat test is needed to validate the request.

### Port 8000 is already in use

Stop the other process using port 8000, or start this app on another port:

```bash
uvicorn app.main:app --reload --port 8001
```

Then use `http://127.0.0.1:8001` for the UI and API URLs.

### API returns 401 for chat

Select a valid mock employee ID from `data/directory.json`. The `user_id` must be a directory key, for example `amit.s` or `divya.n`.

## 15. Security reminders

- Never commit `.env` or share your Groq API key.
- Do not put the API key in frontend code.
- Do not send real passwords, OTPs or production secrets in demo messages.
- Use the mock employee directory and sample data for recruiter demonstrations.
- This project is an assessment/demo application, not a production deployment blueprint.
