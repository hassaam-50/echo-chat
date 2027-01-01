import json
import secrets
import time
from pathlib import Path

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.middleware.sessions import SessionMiddleware

import accounts
import database
import settings

# FastAPI makes a test page at /docs. It is only there on your own computer.
app = FastAPI(title="EchoChat", openapi_url=None if settings.ONLINE else "/openapi.json")

# The folder this file is in. index.html and style.css are here too.
FOLDER = Path(__file__).parent

# Remembers who is logged in for 30 days, with a cookie in their browser.
# The cookie is signed with SESSION_SECRET, so nobody can fake one.
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.get("SESSION_SECRET") or secrets.token_hex(32),
    max_age=30 * 24 * 60 * 60,
    same_site="lax",
    https_only=settings.ONLINE,  # online, only send it over a secure connection
)

# First choice: OpenRouter, with free models.
# The first model answers. If it is busy, the next one is tried.
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODELS = [
    "google/gemma-4-31b-it:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "openrouter/free",
]

# Backup: Google's Gemini, used when OpenRouter can't answer.
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
GEMINI_MODELS = [
    "gemini-4-hydrogen",
    "gemini-3.5-flash-lite",
]

# How many messages the AI gets to see. Older ones are left out, so long chats stay quick.
MEMORY = 21

# How many seconds one service gets to answer before we try the next one.
MAX_WAIT = 40

# Names the chats. It uses the Gemini key, so it doesn't use up OpenRouter's daily messages.
TITLE_MODEL = "gemini-3.5-flash-lite"
TITLE_REQUEST = (
    "Write a short title for the conversation below, 2 to 5 words, in the language it is in. "
    "Say what it is about. Reply with only the title.\n\n"
)

# This is sent along with every message. It tells the AI how to behave.
INSTRUCTIONS = (
    "You are EchoChat, a friendly assistant. Keep answers short and clear. "
    "Write in plain text, without Markdown symbols like ** or #."
)


# When someone opens the main address, give them the chat page, or the login page if they are not logged in.
@app.get("/")
def home(request: Request):
    page = "index.html" if request.session.get("user_id") else "login.html"
    return FileResponse(FOLDER / page, headers={"Cache-Control": "no-cache"})


# The page asks for its styles here. "no-cache" makes a refresh show your latest changes.
@app.get("/style.css")
def style():
    return FileResponse(FOLDER / "style.css", headers={"Cache-Control": "no-cache"})


# The logo works the same way.
@app.get("/logo.svg")
def logo():
    return FileResponse(FOLDER / "logo.svg", headers={"Cache-Control": "no-cache"})


# What the login page sends us. The invite code is only needed to sign up.
class LoginRequest(BaseModel):
    email: str
    password: str
    code: str = ""


@app.post("/signup")
def signup(details: LoginRequest, request: Request):
    request.session["user_id"] = accounts.sign_up(details.email, details.password, details.code)
    request.session["email"] = details.email
    return {"ok": True}


@app.post("/login")
def login(details: LoginRequest, request: Request):
    request.session["user_id"] = accounts.log_in(details.email, details.password)
    request.session["email"] = details.email
    return {"ok": True}


@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}


# The page asks who is logged in, to show the email in the column.
@app.get("/me")
def me(request: Request, user_id: str = Depends(accounts.current_user)):
    return {"email": request.session["email"]}


# The shape of what the page must send us: {"chat_id": 3, "message": "hi"}
# A new chat has no id yet, so then chat_id is null.
class ChatRequest(BaseModel):
    chat_id: int | None = None
    message: str


# Try OpenRouter first. If it can't answer, try Gemini.
def ask_ai(messages):
    # The keys are kept private (see settings.py), never in this code.
    openrouter_key = settings.get("OPENROUTER_API_KEY")
    gemini_key = settings.get("GEMINI_API_KEY")

    if not openrouter_key and not gemini_key:
        raise HTTPException(500, "There is no API key yet. Add one to the .env file.")

    if openrouter_key:
        try:
            return send("OpenRouter", OPENROUTER_URL, openrouter_key, {"models": OPENROUTER_MODELS}, messages)
        except HTTPException:
            if not gemini_key:
                raise  # there is no backup, so show what went wrong
            print("OpenRouter could not answer, trying Gemini")

    # Gemini takes one model at a time, so go through the list ourselves.
    for model in GEMINI_MODELS:
        try:
            return send("Gemini", GEMINI_URL, gemini_key, {"model": model}, messages)
        except HTTPException as error:
            problem = error  # remember it, then try the next model
    raise problem


# Send the conversation to one service and give back the answer.
def send(service, url, key, model, messages):
    question = {
        **model,
        "messages": [
            {"role": "system", "content": INSTRUCTIONS},
            *messages,
        ],
    }
    started = time.monotonic()
    try:
        # The answer comes in small pieces. Collect them, but stop if it takes too long.
        with httpx.stream(
            "POST", url, headers={"Authorization": f"Bearer {key}"}, json=question, timeout=MAX_WAIT
        ) as response:
            answer_text = b""
            for piece in response.iter_bytes():
                answer_text += piece
                if time.monotonic() - started > MAX_WAIT:
                    raise httpx.ReadTimeout("took too long")
        data = json.loads(answer_text)
    except httpx.TimeoutException:
        raise HTTPException(504, f"{service} took too long to answer. Try again.")
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, f"Could not reach {service}. Check your internet and try again.")

    # Gemini puts its errors inside a list, so take the first one out.
    if isinstance(data, list):
        data = data[0]

    # If something went wrong, we get an "error" instead of an answer.
    if "error" in data:
        code = data["error"].get("code")
        reason = data["error"].get("message") or ""
        print(f"{service} error:", code, reason)
        if code == 401 or "api key" in reason.lower():
            raise HTTPException(502, f"{service} did not accept the API key. Check the .env file.")
        if code == 429:
            raise HTTPException(429, f"The free limit for {service} was reached. Wait a minute and try again. If it keeps happening, try tomorrow.")
        raise HTTPException(502, f"{service} could not answer right now. Try again in a moment.")

    answer = data["choices"][0]["message"].get("content")
    if not answer:
        raise HTTPException(502, f"{service} sent back an empty answer. Try again.")

    print(f"Answered by {service}:", data.get("model"))
    return answer.strip()


# From here on, Depends(accounts.current_user) means: only if you are logged in.
# It also tells the function who you are, so you only ever get your own chats.

# The list of chats for the column on the left.
@app.get("/chats")
def chats(user_id: str = Depends(accounts.current_user)):
    return database.get_chats(user_id)


# All the messages of one chat, for when you click on it.
@app.get("/chats/{chat_id}")
def open_chat(chat_id: int, user_id: str = Depends(accounts.current_user)):
    database.check_owner(chat_id, user_id)
    return database.get_messages(chat_id)


# When someone sends a message to /chat, run this function.
@app.post("/chat")
def chat(request: ChatRequest, user_id: str = Depends(accounts.current_user)):
    chat_id = request.chat_id
    if chat_id:
        database.check_owner(chat_id, user_id)

    # The memory: get what was said before, and put the new message at the end.
    earlier = database.get_messages(chat_id, limit=MEMORY - 1) if chat_id else []
    reply = ask_ai(earlier + [{"role": "user", "content": request.message}])

    # A new chat is named after its first message, until name_chat below gives it a better name.
    if not chat_id:
        chat_id = database.add_chat(request.message[:60], user_id)
    database.add_messages(chat_id, request.message, reply)

    return {"chat_id": chat_id, "reply": reply}


# The page asks for this after the first answer, so you never wait for the name.
@app.post("/chats/{chat_id}/title")
def name_chat(chat_id: int, user_id: str = Depends(accounts.current_user)):
    database.check_owner(chat_id, user_id)
    messages = database.get_messages(chat_id, limit=2)
    key = settings.get("GEMINI_API_KEY")
    if not messages or not key:
        raise HTTPException(404, "This chat can't be named.")

    # Long messages are cut short. The start is enough to see what it is about.
    text = "\n".join(f"{message['role']}: {message['content'][:1000]}" for message in messages)
    answer = send("Gemini", GEMINI_URL, key, {"model": TITLE_MODEL}, [{"role": "user", "content": TITLE_REQUEST + text}])

    # Tidy it up: only the first line, without quotes, stars or a full stop.
    title = answer.splitlines()[0].strip(" \"'*#.")[:60]
    if not title:
        raise HTTPException(502, "The AI did not give a name.")
    database.rename_chat(chat_id, title)
    return {"title": title}
