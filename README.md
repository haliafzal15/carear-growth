# CareerCoach

CareerCoach is a study-abroad mentoring website: students can build a profile, browse universities and scholarships, track applications, and chat with an AI career assistant.

This guide walks you through running the app on your own computer, step by step. No programming experience required — just follow the steps in order and copy-paste the commands exactly as shown.

> These instructions are written for **Windows**. If you're on a Mac, the same steps apply but the commands look slightly different — ask whoever gave you this project for the Mac version of the commands if needed.

---

## 1. What you need installed first

Install these two programs before doing anything else. Both are free.

### Python 3.13
1. Go to https://www.python.org/downloads/ and download Python 3.13.
2. Run the installer.
3. **Important:** on the first install screen, check the box that says **"Add python.exe to PATH"** before clicking Install.

To check it worked, open **PowerShell** (search for it in the Start menu) and type:
```powershell
python --version
```
It should print something like `Python 3.13.x`.

### PostgreSQL (the database)
1. Go to https://www.postgresql.org/download/windows/ and download the installer.
2. Run it. When asked for a password for the `postgres` user, pick one and **write it down** — you'll need it in a few minutes.
3. Keep the default port (`5432`).
4. You can leave "Stack Builder" unchecked at the end.

That's it for installs.

---

## 2. Get the project files

If you were given this project as a folder or a ZIP file, unzip it and place it somewhere easy to find, e.g. `C:\CareerCoach`.

Open **PowerShell**, then move into that folder (adjust the path to match where you put it):
```powershell
cd C:\CareerCoach
```

Every command below assumes you're standing in this project folder.

---

## 3. Create a database

You need to create an empty database for the app to store its data in.

1. Open **pgAdmin** (it was installed alongside PostgreSQL — search for it in the Start menu).
2. Enter the password you set during install if prompted.
3. Right-click **Databases** → **Create** → **Database...**
4. Name it `careercoach` and click **Save**.

That's all — the app will create all the tables for you in a later step.

---

## 4. Set up the project

Back in PowerShell, run these commands one at a time. Each one is explained below it.

```powershell
python -m venv .venv
```
Creates an isolated Python environment just for this project, so it doesn't interfere with anything else on your computer.

```powershell
.venv\Scripts\Activate.ps1
```
Switches PowerShell into that isolated environment. You'll see `(.venv)` appear at the start of the prompt. **You need to run this every time you open a new PowerShell window to work on the project.**

> If you see a red error mentioning "running scripts is disabled", run this once, then try the `Activate.ps1` line again:
> ```powershell
> Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
> ```

```powershell
pip install -r requirements.txt
```
Downloads and installs everything the app needs. This can take a minute or two.

```powershell
copy .env.example .env
```
Creates your personal configuration file from the template.

---

## 5. Configure the `.env` file

Open the new `.env` file in Notepad (or any text editor) and fill in the settings that matter:

| Setting | What to put |
|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://postgres:YOUR_PASSWORD@localhost:5432/careercoach` — replace `YOUR_PASSWORD` with the PostgreSQL password from step 1 |
| `SECRET_KEY` | Any long random string, e.g. mash your keyboard for 40 characters. This secures login sessions. |

Everything else in the file (SMTP email settings, Gemini AI settings) is **optional** — leave the defaults as they are unless configuring email or AI features (see section 9 below).

Save the file.

---

## 6. Build the database tables

Still in the same PowerShell window (with `(.venv)` showing), run:

```powershell
alembic upgrade head
```

This reads your `.env` file and creates all the tables the app needs inside the `careercoach` database you made earlier. You should see a few lines of output ending without any red "error" text.

**(Optional)** If you want the site to already have some sample universities, programs, and scholarships to look at instead of empty pages, run:
```powershell
python -m backend.seed_catalog
```

---

## 7. Run the app

```powershell
uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
```

You should see output ending with something like `Application startup complete.` Leave this window open — closing it stops the app.

Open your web browser and go to:

**http://localhost:8000/**

You should see the CareerCoach homepage. From there you can register an account and explore:

- Homepage — http://localhost:8000/
- Login / sign up — http://localhost:8000/html/login2.html
- Profile — http://localhost:8000/app/profile
- Universities — http://localhost:8000/app/universities
- Scholarships — http://localhost:8000/app/scholarships
- Applications — http://localhost:8000/app/applications
- Skill verification — http://localhost:8000/app/skill-verification
- Career Clarity (AI chat) — http://localhost:8000/app/career-clarity

---

## 8. Stopping and restarting

- **To stop the app:** click in the PowerShell window and press `Ctrl + C`.
- **To run it again later:** open PowerShell, `cd` into the project folder, then run:
  ```powershell
  .venv\Scripts\Activate.ps1
  uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
  ```
  (You don't need to repeat steps 4-6 — those only run once.)

---

## 9. Optional: Gemini AI features (Career Clarity, Skill Quiz, Recommendations)

The AI features (Career Clarity chat, career path matching, skill verification quizzes, and AI university recommendations) use **Google Gemini AI Studio** (`generateContent`) with automatic fallback models.

1. Set `GEMINI_AI_STUDIO_KEY` in `.env` to your Google AI Studio API key.
2. Optionally configure `GEMINI_MODEL` (default: `gemini-3.6-flash`) and `GEMINI_FALLBACK_MODELS` (comma-separated list of fallback models used automatically if the primary model is unavailable or rate-limited).

---

## Troubleshooting

**"python is not recognized..."**
Python wasn't added to PATH during install. Reinstall Python and make sure to check "Add python.exe to PATH".

**"'.venv\Scripts\Activate.ps1' cannot be loaded because running scripts is disabled"**
Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` in PowerShell, then try again.

**The app can't connect to the database / errors mentioning `asyncpg` or `password authentication failed`**
Double-check `DATABASE_URL` in your `.env` file — the password must match what you set during PostgreSQL install, and the database name must match what you created in pgAdmin.

**"port 8000 already in use" (or the page won't load)**
Something is already using that port — either you have another copy of the app running, or another program is using it. Close other PowerShell windows running the app, or change `--port 8000` to `--port 8001` in the run command and use `http://localhost:8001/` instead.

**Still stuck?**
Copy the exact error text from PowerShell and send it to your developer — it usually points straight at the fix.

---

## For developers

Project conventions, architecture notes, and pitfalls to avoid: see [CLAUDE.md](CLAUDE.md) and [AGENTS.md](AGENTS.md).
