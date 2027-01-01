# EchoChat

A small AI chat app I'm building to learn how apps like ChatGPT and Claude work. It runs on your own computer and uses free AI models.

## What it does

- Chats with real AI models through OpenRouter, and switches to Google Gemini if that fails
- Remembers the recent messages in a conversation
- Saves your chats, so you can open them again later
- Gives each chat a short name by itself
- Has accounts, with an invite code for signing up

## Built with

- **Backend:** Python and FastAPI
- **Pages:** plain HTML, CSS and JavaScript
- **Database and logins:** Supabase

## Run it yourself

These steps are for Windows. You need Python 3.13, a free [Supabase](https://supabase.com) project and free API keys from [OpenRouter](https://openrouter.ai) and [Google AI Studio](https://aistudio.google.com).

1. Download this repository and open a terminal in its folder.

2. Install the libraries:

   ```
   py -3.13 -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. In Supabase, open the SQL Editor. Run `tables.sql` first, then `logins.sql`.

4. Make a file called `.env` in the folder and fill in your own values:

   ```
   OPENROUTER_API_KEY=
   GEMINI_API_KEY=
   SUPABASE_URL=
   SUPABASE_SECRET_KEY=
   SESSION_SECRET=any long random text
   INVITE_CODE=a code you choose
   ```

   Keep this file private. Never upload it.

5. Double-click `start.bat`. EchoChat opens at http://127.0.0.1:8000.

## The files

| File | What it does |
|---|---|
| `main.py` | The backend: serves the pages and talks to the AI |
| `accounts.py` | Signing up and logging in |
| `database.py` | Saves and loads chats |
| `settings.py` | Finds the private keys |
| `index.html`, `login.html`, `style.css` | What you see in the browser |
| `render.yaml` | Optional settings for hosting it on Render |
