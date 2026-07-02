"""
Telegram webhook endpoints.

POST /webhooks/telegram           — every incoming update from Telegram
POST /webhooks/telegram/register  — one-time call to register the webhook URL with Telegram
"""
import logging
from fastapi import APIRouter, Request, BackgroundTasks

from app.modules.conversation.telegram import answer_callback, register_webhook

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


# ---------------------------------------------------------------------------
# One-time webhook registration (call this after each deploy)
# ---------------------------------------------------------------------------

@router.post("/telegram/register")
async def register(request: Request):
    """
    Tells Telegram to send all bot updates to this server.
    Call once after deploying: POST /webhooks/telegram/register
    Body: {"url": "https://your-railway-url.railway.app"}

    You can also call it from the terminal:
      curl -X POST https://your-app.railway.app/webhooks/telegram/register \
           -H "Content-Type: application/json" \
           -d '{"url": "https://your-app.railway.app/webhooks/telegram"}'
    """
    body = await request.json()
    webhook_url = body.get("url")
    if not webhook_url:
        return {"error": "url is required"}

    result = await register_webhook(webhook_url)
    logger.info("Telegram webhook registered: %s", result)
    return result


# ---------------------------------------------------------------------------
# POST — incoming Telegram updates
# ---------------------------------------------------------------------------

@router.post("/telegram", status_code=200)
async def receive_update(request: Request, background_tasks: BackgroundTasks):
    """
    Telegram delivers every bot update here.
    Must return 200 quickly — Telegram retries failed deliveries with back-off.
    """
    body = await request.json()
    background_tasks.add_task(_process_update, body)
    return {"ok": True}


# ---------------------------------------------------------------------------
# Background processing
# ---------------------------------------------------------------------------

def _extract_update(body: dict) -> dict | None:
    """
    Normalise a Telegram Update object into a simple dict.

    Handles:
      message         — user sent a text message
      callback_query  — user tapped an inline button
    """
    # Text message
    if "message" in body:
        msg     = body["message"]
        chat_id = msg["chat"]["id"]
        user    = msg.get("from", {})
        text    = msg.get("text", "")
        return {
            "type":       "message",
            "chat_id":    chat_id,
            "user_id":    user.get("id"),
            "username":   user.get("username"),
            "first_name": user.get("first_name", ""),
            "text":       text,
            "callback_query_id": None,
            "callback_data":     None,
        }

    # Button tap (inline keyboard)
    if "callback_query" in body:
        cq      = body["callback_query"]
        chat_id = cq["message"]["chat"]["id"]
        user    = cq.get("from", {})
        return {
            "type":              "callback_query",
            "chat_id":           chat_id,
            "user_id":           user.get("id"),
            "username":          user.get("username"),
            "first_name":        user.get("first_name", ""),
            "text":              cq.get("data", ""),   # callback_data string
            "callback_query_id": cq["id"],
            "callback_data":     cq.get("data"),
        }

    return None  # edited messages, channel posts, etc. — ignore


async def _process_update(body: dict) -> None:
    update = _extract_update(body)
    if update is None:
        return

    chat_id = update["chat_id"]
    text    = update["text"] or ""

    logger.info(
        "TG update | type=%s chat_id=%s text=%r",
        update["type"], chat_id, text,
    )

    # Dismiss the loading spinner on button taps
    if update["type"] == "callback_query" and update["callback_query_id"]:
        await answer_callback(update["callback_query_id"])

    # ── Phase 9 will replace this with the FSM dispatcher ──
    # For now just log so we can confirm messages arrive in Railway logs.
