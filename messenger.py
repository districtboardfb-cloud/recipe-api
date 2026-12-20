
from fastapi import APIRouter, Request, Query, Body
from fastapi.responses import PlainTextResponse
import os
import hmac
import hashlib

router = APIRouter()

from dotenv import load_dotenv

load_dotenv()
VERIFY_TOKEN = os.getenv("MESSENGER_VERIFY_TOKEN", "")



@router.get("/webhook")
async def verify_webhook(
    mode: str = Query(None, alias="hub.mode"),
    token: str = Query(None, alias="hub.verify_token"),
    challenge: str = Query(None, alias="hub.challenge")
):
    if mode == "subscribe" and token == VERIFY_TOKEN and VERIFY_TOKEN:
        return PlainTextResponse(challenge or "")

    return PlainTextResponse("Verification failed", status_code=403)




@router.post("/webhook")
async def receive_webhook(payload: dict = Body(...)):

    messages_received = []

    for entry in payload.get("entry", []):
        for event in entry.get("messaging", []):

            sender_id = event.get("sender", {}).get("id")
            message = event.get("message", {})

            # Ignore delivery receipts and read receipts
            if not message:
                continue

            message_text = message.get("text", "")

            if not sender_id or not message_text:
                continue

            messages_received.append({
                "sender_id": sender_id,
                "message": message_text
            })

            print("\n========== INCOMING MESSAGE ==========")
            print("Sender ID:", sender_id)
            print("Message:", message_text)
            print("======================================")

    return {
        "status": "received",
        "messages_received": len(messages_received),
        "messages": messages_received
    }

