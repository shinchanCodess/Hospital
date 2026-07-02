"""
Thin wrapper around the Meta WhatsApp Cloud API.
All outbound messages go through these helpers.
"""
import httpx
from app.core.config import settings

_BASE = "https://graph.facebook.com/v19.0"


def _headers() -> dict:
    return {"Authorization": f"Bearer {settings.whatsapp_token}"}


def _url() -> str:
    return f"{_BASE}/{settings.whatsapp_phone_number_id}/messages"


async def send_text(phone: str, text: str) -> None:
    payload = {
        "messaging_product": "whatsapp",
        "to": phone,
        "type": "text",
        "text": {"body": text},
    }
    async with httpx.AsyncClient() as client:
        r = await client.post(_url(), json=payload, headers=_headers())
        r.raise_for_status()


async def send_list_message(phone: str, body: str, button_label: str, sections: list[dict]) -> None:
    """
    sections format:
    [{"title": "...", "rows": [{"id": "...", "title": "...", "description": "..."}]}]
    """
    payload = {
        "messaging_product": "whatsapp",
        "to": phone,
        "type": "interactive",
        "interactive": {
            "type": "list",
            "body": {"text": body},
            "action": {"button": button_label, "sections": sections},
        },
    }
    async with httpx.AsyncClient() as client:
        r = await client.post(_url(), json=payload, headers=_headers())
        r.raise_for_status()


async def send_reply_buttons(phone: str, body: str, buttons: list[dict]) -> None:
    """
    buttons format: [{"id": "...", "title": "..."}]  — max 3
    """
    payload = {
        "messaging_product": "whatsapp",
        "to": phone,
        "type": "interactive",
        "interactive": {
            "type": "button",
            "body": {"text": body},
            "action": {
                "buttons": [
                    {"type": "reply", "reply": {"id": b["id"], "title": b["title"]}}
                    for b in buttons
                ]
            },
        },
    }
    async with httpx.AsyncClient() as client:
        r = await client.post(_url(), json=payload, headers=_headers())
        r.raise_for_status()
