"""
Thin wrapper around the Telegram Bot API.
All outbound messages go through these helpers.

Docs: https://core.telegram.org/bots/api
"""
import httpx
from app.core.config import settings


def _url(method: str) -> str:
    return f"https://api.telegram.org/bot{settings.telegram_bot_token}/{method}"


async def send_text(chat_id: int | str, text: str, parse_mode: str = "HTML") -> None:
    payload = {"chat_id": chat_id, "text": text, "parse_mode": parse_mode}
    async with httpx.AsyncClient() as client:
        r = await client.post(_url("sendMessage"), json=payload)
        r.raise_for_status()


async def send_buttons(
    chat_id: int | str,
    text: str,
    buttons: list[dict],
    parse_mode: str = "HTML",
) -> None:
    """
    Send a message with inline keyboard buttons (equivalent to WhatsApp reply buttons).

    buttons format: [{"text": "Label", "data": "callback_id"}, ...]
    Rendered as one button per row. Max ~10 before it gets unwieldy.

    Example:
        await send_buttons(chat_id, "Choose an option:", [
            {"text": "📅 Book appointment", "data": "action_book"},
            {"text": "📋 My appointments",  "data": "action_list"},
        ])
    """
    keyboard = [[{"text": b["text"], "callback_data": b["data"]}] for b in buttons]
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": parse_mode,
        "reply_markup": {"inline_keyboard": keyboard},
    }
    async with httpx.AsyncClient() as client:
        r = await client.post(_url("sendMessage"), json=payload)
        r.raise_for_status()


async def send_list(
    chat_id: int | str,
    text: str,
    items: list[dict],
    parse_mode: str = "HTML",
) -> None:
    """
    Send a message with a list of options as inline buttons (equivalent to WhatsApp list message).

    items format: [{"text": "Label", "data": "callback_id", "description": "optional"}, ...]
    Description (if given) is appended to the button label in parentheses since Telegram
    inline buttons are single-line only.
    """
    keyboard = []
    for item in items:
        label = item["text"]
        if item.get("description"):
            label += f"  ({item['description']})"
        keyboard.append([{"text": label, "callback_data": item["data"]}])

    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": parse_mode,
        "reply_markup": {"inline_keyboard": keyboard},
    }
    async with httpx.AsyncClient() as client:
        r = await client.post(_url("sendMessage"), json=payload)
        r.raise_for_status()


async def answer_callback(callback_query_id: str, text: str = "") -> None:
    """
    Must be called after every callback_query to dismiss the loading spinner on the button.
    """
    payload = {"callback_query_id": callback_query_id, "text": text}
    async with httpx.AsyncClient() as client:
        r = await client.post(_url("answerCallbackQuery"), json=payload)
        r.raise_for_status()


async def register_webhook(webhook_url: str) -> dict:
    """
    Tell Telegram where to deliver updates.
    Call this once after deployment: POST /webhooks/telegram/register
    """
    async with httpx.AsyncClient() as client:
        r = await client.post(_url("setWebhook"), json={"url": webhook_url})
        r.raise_for_status()
        return r.json()
