"""
Telegram webhook router — /webhook/telegram.

Receives incoming Telegram updates via webhook and
delegates to the Telegram bot handler.
"""

from fastapi import APIRouter, Request

router = APIRouter()


@router.post("/telegram")
async def telegram_webhook(request: Request):
    """
    Receive and process Telegram webhook updates.
    This endpoint is called by Telegram when a user sends a message
    to the bot. It delegates processing to the bot handler.
    Returns: empty 200 OK (Telegram expects fast acknowledgement).
    """
    # Implementation in Step 10
    return {"ok": True}
