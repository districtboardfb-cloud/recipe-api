
import asyncio
from commands import process_message
from db import get_connection


async def fake_send_message(user_id, message):
    print("\n========== OUTGOING MESSAGE ==========")
    print("Recipient:", user_id)
    print("Message:", message)
    print("======================================\n")


async def main():
    await process_message(
        "!request_recipe chocolate milkshake",
        "TEST_USER_001",
        "JHP Database Test",
        fake_send_message
    )

    print("\nChecking Neon database...")

    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT request_text, status, response_text
            FROM recipe_requests
            WHERE user_id = (
                SELECT id FROM users
                WHERE messenger_user_id = 'TEST_USER_001'
            )
            ORDER BY id DESC
            LIMIT 1
            """
        ).fetchone()

        print(rows)


asyncio.run(main())
