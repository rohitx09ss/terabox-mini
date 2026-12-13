import os
import time
import hmac
import json
import secrets
import hashlib
import urllib.parse
from pathlib import Path
from urllib.parse import urlparse

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import Application, CommandHandler

# ---------------- CONFIG ----------------
BOT_TOKEN = "8734509433:AAGegJrcv_X3dZsVbll4GgdgLZuAjgGgtTQ"
WEBAPP_URL = "https://terabox-mini.onrender.com"
RESOLVER_URL = os.getenv("RESOLVER_URL", "")

SESSION_SECONDS = 60 * 60
BASE_DIR = Path(__file__).parent
sessions = {}

api = FastAPI()
bot_app = Application.builder().token(BOT_TOKEN).build()


# ---------------- TELEGRAM WEB APP AUTH ----------------
def validate_init_data(init_data: str):
    if not init_data:
        return None

    try:
        values = dict(urllib.parse.parse_qsl(init_data, keep_blank_values=True))
        received_hash = values.pop("hash")
        auth_date = int(values["auth_date"])

        if time.time() - auth_date > 3600:
            return None

        data_check_string = "\n".join(
            f"{key}={value}" for key, value in sorted(values.items())
        )

        secret_key = hmac.new(
            b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256
        ).digest()

        calculated_hash = hmac.new(
            secret_key, data_check_string.encode(), hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(calculated_hash, received_hash):
            return None

        user = json.loads(values["user"])
        return user
    except Exception:
        return None


def authenticated_user(init_data: str):
    user = validate_init_data(init_data)
    if not user or not user.get("id"):
        raise HTTPException(status_code=401, detail="Open this Mini App from Telegram.")
    return user


# ---------------- TELEGRAM BOT ----------------
async def start(update: Update, context):
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton(
            "▶ Open TeraBox Player",
            web_app=WebAppInfo(url=WEBAPP_URL)
        )
    ]])

    await update.message.reply_text(
        "Welcome to TeraBox Player!\n\n"
        "Open the Mini App, paste a publicly shared video link, "
        "then stream or save it where supported.\n"
        "Sessions expire after 60 minutes.",
        reply_markup=keyboard
    )


bot_app.add_handler(CommandHandler("start", start))


# ---------------- API MODELS ----------------
class ResolveRequest(BaseModel):
    initData: str
    link: str


class StreamRequest(BaseModel):
    initData: str
    session_id: str


def get_session(user_id: int, session_id: str):
    session = sessions.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found or expired.")
    if session["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Not your session.")
    if time.time() >= session["expires"]:
        sessions.pop(session_id, None)
        raise HTTPException(status_code=410, detail="Session expired.")
    return session


# ---------------- MINI APP ----------------
@api.get("/")
async def index():
    return FileResponse(BASE_DIR / "static" / "index.html")


@api.post("/api/resolve")
async def resolve_video(data: ResolveRequest):
    user = authenticated_user(data.initData)

    try:
        parsed = urlparse(data.link.strip())
        host = (parsed.hostname or "").lower()
        allowed = (
            host == "terabox.com"
            or host.endswith(".terabox.com")
            or host == "1024tera.com"
            or host.endswith(".1024tera.com")
            or host == "teraboxapp.com"
            or host.endswith(".teraboxapp.com")
        )
        if parsed.scheme != "https" or not allowed:
            raise HTTPException(status_code=400, detail="Enter a valid HTTPS TeraBox share link.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid link.")

    if not RESOLVER_URL:
        raise HTTPException(
            status_code=503,
            detail="TeraBox resolver is not configured. The player UI works, but a compatible resolver is required for playback."
        )

    try:
        async with httpx.AsyncClient(timeout=60, follow_redirects=False) as client:
            response = await client.post(RESOLVER_URL, json={"url": data.link.strip()})
            response.raise_for_status()
            result = response.json()

        media_url = result.get("url")
        media_parsed = urlparse(media_url or "")
        if media_parsed.scheme != "https" or not media_parsed.hostname:
            raise ValueError("Resolver returned an invalid media URL.")

        # Production deployments should additionally allowlist trusted media hosts.
        session_id = secrets.token_urlsafe(32)
        sessions[session_id] = {
            "user_id": user["id"],
            "url": media_url,
            "expires": time.time() + SESSION_SECONDS,
        }
        return {"session_id": session_id, "expires_in": SESSION_SECONDS}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=502, detail="Could not resolve this shared video.")


@api.post("/api/stream")
async def get_stream(data: StreamRequest):
    user = authenticated_user(data.initData)
    session = get_session(user["id"], data.session_id)
    return {
        "url": session["url"],
        "expires_in": max(0, int(session["expires"] - time.time()))
    }


# ---------------- START / STOP BOT POLLING WITH WEB SERVER ----------------
@api.on_event("startup")
async def startup():
    if BOT_TOKEN == "PASTE_YOUR_BOT_TOKEN_HERE":
        raise RuntimeError("Add your BotFather token to BOT_TOKEN in main.py.")
    if WEBAPP_URL == "https://YOUR_PUBLIC_HTTPS_DOMAIN":
        raise RuntimeError("Set WEBAPP_URL in main.py to your public HTTPS URL.")
    await bot_app.initialize()
    await bot_app.start()
    await bot_app.updater.start_polling()


@api.on_event("shutdown")
async def shutdown():
    if bot_app.updater and bot_app.updater.running:
        await bot_app.updater.stop()
    if bot_app.running:
        await bot_app.stop()
    await bot_app.shutdown()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(api, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
