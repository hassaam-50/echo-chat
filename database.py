# Everything that talks to the database (Supabase) is in this file.
import httpx
from fastapi import HTTPException

import settings


# Send one request to a table. GET reads rows, POST adds rows, PATCH changes rows.
def ask_table(method, table, params=None, rows=None):
    url = settings.get("SUPABASE_URL")
    key = settings.get("SUPABASE_SECRET_KEY")
    if not url or not key:
        raise HTTPException(500, "Supabase is not set up yet. Add its address and key to the .env file.")

    try:
        response = httpx.request(
            method,
            f"{url.rstrip('/')}/rest/v1/{table}",
            headers={"apikey": key, "Prefer": "return=representation"},
            params=params,
            json=rows,
            timeout=20,
        )
        response.raise_for_status()
        return response.json()
    except httpx.HTTPStatusError as error:
        print("Supabase error:", error.response.status_code, error.response.text)
        raise HTTPException(502, "The database could not do that. Try again in a moment.")
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "Could not reach the database. Check your internet, and that your Supabase project is not paused.")


# All the chats of one person, newest first.
def get_chats(user_id):
    return ask_table("GET", "chats", {
        "select": "id,title",
        "user_id": f"eq.{user_id}",
        "order": "id.desc",
    })


# Stop here if this chat doesn't belong to this person.
def check_owner(chat_id, user_id):
    found = ask_table("GET", "chats", {
        "select": "id",
        "id": f"eq.{chat_id}",
        "user_id": f"eq.{user_id}",
    })
    if not found:
        raise HTTPException(404, "This chat does not exist.")


# The latest messages of one chat, in the order they were said.
def get_messages(chat_id, limit=1000):
    newest_first = ask_table("GET", "messages", {
        "select": "role,content",
        "chat_id": f"eq.{chat_id}",
        "order": "id.desc",
        "limit": limit,
    })
    return newest_first[::-1]


# Start a new chat and give back its id.
def add_chat(title, user_id):
    return ask_table("POST", "chats", rows={"title": title, "user_id": user_id})[0]["id"]


# Give a chat a new name.
def rename_chat(chat_id, title):
    ask_table("PATCH", "chats", {"id": f"eq.{chat_id}"}, {"title": title})


# Save a question and its answer together.
def add_messages(chat_id, question, answer):
    ask_table("POST", "messages", rows=[
        {"chat_id": chat_id, "role": "user", "content": question},
        {"chat_id": chat_id, "role": "assistant", "content": answer},
    ])
