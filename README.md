# A1

A multi-agent voice and chat assistant. Plan and requirements: [docs/FRD.md](docs/FRD.md)

**Try it live:** https://a1-vcej.onrender.com (free server: the first visit after a quiet spell can take about a minute)

**How to use A1:** [docs/HOW-TO-USE.md](docs/HOW-TO-USE.md)

## Set up (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
copy .env.example .env        # then fill in .env
.venv\Scripts\python scripts\check_setup.py
.venv\Scripts\python -m app.db.migrate

cd ..\frontend
npm install
```

## Run

Double-click **Start A1** in this folder. It opens http://localhost:8000 by itself. Keep the window open; close it to stop A1.

It also builds the page again after a change and updates the database tables.

To work on the code, use two terminals and http://localhost:5173 instead. Changes to the page then show at once.

```powershell
cd backend
.venv\Scripts\python -m uvicorn app.main:app --reload
```

```powershell
cd frontend
npm run dev
```

The first start downloads the memory search model (about 240 MB) into `data/models`.

Uploaded files are kept in `data/files`. After an update, run `.venv\Scripts\python -m pip install -e .` again in `backend` to get new packages.

## Accounts

Everyone who uses this A1 clicks **Sign up** and makes their own account with an email and a password. Chats, files, memory, connections and the linked laptop belong to one account, and other people cannot see them. The free AI allowance is shared by everybody on this A1.

You stay logged in for 30 days. After 5 wrong passwords an account waits for a minute.

**Forgot password?** sends a code by email if you set it up once. With Gmail: turn on 2-Step Verification, make an app password at https://myaccount.google.com/apppasswords, and fill in `SMTP_USER` (the Gmail address) and `SMTP_PASSWORD` (the app password) in `backend/.env`. Until then the code goes to the file `data/reset-code.txt`.

Do not give `backend/.env` to other people: it opens the whole database. People on other computers need the hosted version, see section 14.2 of the FRD.

## Voice mode

**Normal mode** is a chat: type, or click the mic, speak, and click it again. Your words appear in the box; check them and press Enter. **Read aloud** also speaks the answers.

**Voice mode** replaces searching the internet yourself: A1 says the short answer and shows the result with a photo and the websites. It says the search answer directly, without asking the AI a second time, unless you asked for something more. It does not go into the chat. Click **Voice mode**, allow the microphone, and say "A1, find a café near me". After a short pause A1 answers aloud. "A1, stop" interrupts it. If A1 asks you something, just answer.

The name is recognised on this laptop by a small model in `data/models/wake` (downloaded once, about 240 MB). Only what you say after "A1" goes to Groq, to become text. Use Edge or Chrome and keep the page open.

## Connect Google (Gmail, Calendar, Drive)

Free. Google sometimes changes the names of its menus.

1. Open https://console.cloud.google.com and create a project named `A1`.
2. Search for and enable three APIs: **Gmail API**, **Google Calendar API** and **Google Drive API**.
3. Open **Google Auth Platform** and choose **Get started**. App name: `A1`. Audience: **External**.
4. Open **Audience**, then under **Test users** add your own Gmail address.
5. Open **Clients**, then **Create client**. Type: **Desktop app**. Name: `A1 laptop`. Tick **Use this client for an AI-powered agent**.
6. Copy the client ID and the client secret into `backend/.env`. Google shows the secret only once.
7. Restart the backend. In A1, open **Connections** and choose **Connect Google**. Use Edge or Chrome.
8. Google warns that it has not verified the app. That is normal for your own app: choose **Continue**, then tick every permission.

While the app is in testing, Google ends the sign-in after 7 days. Choose **Connect again** when that happens.
The sign-in is stored encrypted in Supabase. Its key is `data/connection.key`, which stays on this computer.

## Connect Figma and other apps

Open **Connections** in A1.

- **Figma:** make a personal access token in Figma (Settings > Security) and paste it on that page, not in the chat.
- **More apps (MCP):** switch on Microsoft Learn or DeepWiki. To add another MCP server, edit `backend/app/connectors/mcp/servers.yaml` and restart the backend.

## Laptop control

1. Once: `backend\.venv\Scripts\python -m pip install -r companions\windows\requirements.txt`
2. Start A1, then double-click `companions\windows\start.cmd`. Keep that window open (you can minimise it).
3. In A1, open **Connections**, choose **Link this laptop**, and type the code in the laptop window.
4. Say or type "A1, open YouTube", "A1, open Chrome", "A1, show me the settings of this computer" or "A1, open Downloads". Every app can be opened by its name, except risky ones such as banking, passwords and Command Prompt. To keep A1 from opening an app, choose it in the laptop window and click **Not allowed**. To let A1 also click and type in an app, choose **Open and control**. Stop at any time with **Stop** or Ctrl+Alt+Esc.

On the computer where A1 runs, A1 opens websites, apps, Settings and folders itself, without the laptop program. The laptop program is needed for this only when you use A1 from another device. Apps set to **Not allowed** in the laptop program are not opened either way.

## Test

```powershell
cd backend
.venv\Scripts\python -m pytest

# The rules of laptop control (opens a small window off-screen)
cd ..\companions\windows; ..\..\backend\.venv\Scripts\python -m pytest; cd ..\..\backend

# Test with the real AI. Uses your daily allowance; small batches, and it continues where it stopped
.venv\Scripts\python -m evals.run routing --calls 25
.venv\Scripts\python -m evals.run report

# Also test approvals, memory and files on the real database (3 to 8 minutes)
$env:A1_DB_TESTS = "1"; .venv\Scripts\python -m pytest; $env:A1_DB_TESTS = $null
```

## Where things are

| Folder | Contents |
|---|---|
| `backend/app/agents` | One folder per agent |
| `backend/app/guardrails/policy.yaml` | Risk level of every tool |
| `backend/app/tools/gateway.py` | The one route every action must take |
| `backend/migrations` | Database changes |
| `frontend/src` | Screens and cards |
| `companions/windows` | Laptop control program (step 8) |
| `mobile` | Phone apps (version 2) |
