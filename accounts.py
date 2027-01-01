# Everything about accounts: signing up, logging in, and knowing who is asking.
# Supabase keeps the emails and passwords. We never save a password ourselves.
import secrets

import httpx
from fastapi import HTTPException, Request

import settings


# Send an email and password to Supabase. Gives back its answer and whether it said yes.
def ask_supabase(path, details):
    url = settings.get("SUPABASE_URL")
    key = settings.get("SUPABASE_SECRET_KEY")
    if not url or not key:
        raise HTTPException(500, "Supabase is not set up yet. Add its address and key to the .env file.")

    try:
        response = httpx.post(
            f"{url.rstrip('/')}/auth/v1/{path}",
            headers={"apikey": key},
            json=details,
            timeout=20,
        )
        answer = response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "Could not reach Supabase. Check your internet, and that your project is not paused.")

    if response.status_code == 429:
        raise HTTPException(429, "Too many tries. Wait a few minutes and try again.")
    if response.status_code >= 500:
        raise HTTPException(502, "Supabase could not do that right now. Try again in a moment.")
    return answer, response.is_success


# Make a new account and give back its id. Only people with the invite code can.
def sign_up(email, password, code):
    invite = settings.get("INVITE_CODE")
    if not invite:
        raise HTTPException(500, "There is no invite code yet. Add INVITE_CODE to the .env file.")
    if not secrets.compare_digest(code.strip().encode(), invite.encode()):
        raise HTTPException(403, "That invite code is not right.")
    if len(password) < 8:
        raise HTTPException(400, "Use a password with at least 8 characters.")

    answer, worked = ask_supabase("admin/users", {"email": email, "password": password, "email_confirm": True})
    if not worked:
        if answer.get("error_code") == "email_exists":
            raise HTTPException(400, "This email already has an account. Log in instead.")
        raise HTTPException(400, answer.get("msg") or "Could not make this account.")
    return answer["id"]


# Check an email and password. If they are right, give back the account's id.
def log_in(email, password):
    answer, worked = ask_supabase("token?grant_type=password", {"email": email, "password": password})
    if not worked:
        raise HTTPException(401, "Wrong email or password.")
    return answer["user"]["id"]


# Who is asking? After logging in, the browser sends a signed cookie each time, and this reads it.
def current_user(request: Request):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(401, "Please log in first.")
    return user_id
