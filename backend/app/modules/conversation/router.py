"""
WhatsApp webhook endpoints.

GET  /webhooks/whatsapp  — one-time verification handshake Meta requires
POST /webhooks/whatsapp  — every incoming message from patients
"""
import logging
from fastapi import APIRouter, Request, Response, HTTPException, BackgroundTasks

from app.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


# ---------------------------------------------------------------------------
# GET — Meta webhook verification
# ---------------------------------------------------------------------------

@router.get("/whatsapp")
async def verify_webhook(request: Request):
    """
    Meta calls this once when you paste the webhook URL in the developer console.
    It sends three query params:
      hub.mode         = "subscribe"
      hub.verify_token = whatever you put in WHATSAPP_VERIFY_TOKEN
      hub.challenge    = a random number Meta wants echoed back
    """
    params = request.query_params
    mode      = params.get("hub.mode")
    token     = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")

    if mode == "subscribe" and token == settings.whatsapp_verify_token:
        logger.info("WhatsApp webhook verified successfully")
        # Return the challenge as plain text — Meta checks it matches
        return Response(content=challenge, media_type="text/plain")

    logger.warning("Webhook verification failed: bad token or mode")
    raise HTTPException(status_code=403, detail="Verification failed")


# ---------------------------------------------------------------------------
# POST — incoming messages
# ---------------------------------------------------------------------------

@router.post("/whatsapp", status_code=200)
async def receive_message(request: Request, background_tasks: BackgroundTasks):
    """
    Meta sends every incoming message here.
    IMPORTANT: always return 200 immediately — if Meta doesn't get 200 within
    a few seconds it retries, which causes duplicate processing.
    """
    body = await request.json()

    # Queue the actual processing in the background so we return 200 fast
    background_tasks.add_task(_process_webhook, body)

    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Background processing
# ---------------------------------------------------------------------------

def _extract_message(body: dict) -> dict | None:
    """
    Pull the first message out of the Meta webhook payload.
    Returns a normalised dict or None if the payload has no messages
    (Meta also sends delivery receipts and read events — we ignore those).
    """
    try:
        entry   = body["entry"][0]
        changes = entry["changes"][0]
        value   = changes["value"]

        # Delivery receipts / read receipts — no "messages" key
        if "messages" not in value:
            return None

        msg   = value["messages"][0]
        phone = msg["from"]          # sender's WhatsApp number (E.164, e.g. "919876543210")
        msg_id = msg["id"]

        # Plain text message
        if msg["type"] == "text":
            return {"phone": phone, "msg_id": msg_id, "type": "text", "text": msg["text"]["body"]}

        # Interactive reply (list selection or button tap)
        if msg["type"] == "interactive":
            interactive = msg["interactive"]
            if interactive["type"] == "list_reply":
                reply = interactive["list_reply"]
                return {"phone": phone, "msg_id": msg_id, "type": "list_reply",
                        "id": reply["id"], "title": reply["title"]}
            if interactive["type"] == "button_reply":
                reply = interactive["button_reply"]
                return {"phone": phone, "msg_id": msg_id, "type": "button_reply",
                        "id": reply["id"], "title": reply["title"]}

        # Ignore other types (image, audio, location, etc.) for now
        return {"phone": phone, "msg_id": msg_id, "type": msg["type"], "text": None}

    except (KeyError, IndexError):
        return None


async def _process_webhook(body: dict) -> None:
    msg = _extract_message(body)
    if msg is None:
        return  # delivery receipt or unhandled event

    phone = msg["phone"]
    text  = msg.get("text") or msg.get("title") or ""

    logger.info("WA message | from=%s type=%s text=%r", phone, msg["type"], text)

    # ── Phase 9 will replace this with the FSM dispatcher ──
    # For now just log so we can confirm messages arrive in Railway logs.
