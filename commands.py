import asyncio

from recipe_generator import generate_recipe
from reminders import start_reminder, stop_reminder
from db import (
    save_user,
    create_recipe_request,
    complete_recipe_request,
    fail_recipe_request
)


# ==========================================
# MESSAGES
# ==========================================

HELP_MESSAGE = """Did you want to request a recipe?

If so, follow the instructions below:

1. Focus on your message bar
2. Type !request_recipe [desired-recipe]
3. Hit enter or press the send button
4. Wait for a message "Working on it..."
5. After 15-20 seconds, you should receive your recipe here! You can copy it and paste it somewhere.

This is an example of a recipe request:

"!request_recipe chocolate cake", "!request_recipe steamed dumplings" etc."""


PROMPT_MESSAGE = """You may type your recipe now without syntax.

 Example: 'chocolate cake', 'steamed dumplings' etc."""


INVALID_MESSAGE = "Invalid syntax... Please try again!"


GEMINI_UNAVAILABLE_MESSAGE = """⚠️ Sorry! Gemini is currently unavailable right now.

This may be due to high server demand or a temporary connection issue.

Please try your request again in a few minutes.

Thank you for your patience!"""


DATABASE_ERROR_MESSAGE = """⚠️ Sorry! The recipe service is temporarily unavailable.

Please try again in a few minutes."""


# ==========================================
# COMMAND RECOGNITION
# ==========================================

def handle_command(message):

    message = message.rstrip("\r\n")

    if not message:
        return None

    if not message.startswith("!"):
        return None

    if message == "!request_recipe":
        return {"type": "help"}

    if message == "!recipe":
        return {"type": "prompt"}

    if message.startswith("!request_recipe"):

        remaining = message[len("!request_recipe"):]

        if remaining and remaining.isspace():
            return {"type": "prompt"}

        if remaining.startswith(" "):

            request = remaining.strip()

            if request:
                return {
                    "type": "generate",
                    "request": request
                }

            return {"type": "prompt"}

    return {"type": "invalid"}


# ==========================================
# MESSAGE PROCESSING
# ==========================================

async def process_message(
    message,
    user_id,
    user_name,
    send_message,
    thread_id=None
):

    result = handle_command(message)

    if result is None:
        return

    command_type = result["type"]

    # 1. !request_recipe -> start reminder + show help
    if command_type == "help":
        await start_reminder(
            user_id,
            user_name,
            send_message,
            thread_id
        )
        await send_message(user_id, HELP_MESSAGE)
        return

    # 2. !recipe (or !request_recipe<space>) -> send prompt only, no reminder
    if command_type == "prompt":
        await send_message(user_id, PROMPT_MESSAGE)
        return

    # Invalid syntax
    if command_type == "invalid":
        await send_message(user_id, INVALID_MESSAGE)
        return

    # 3. !request_recipe <description> -> stop reminder, acknowledge, generate, save, send
    if command_type == "generate":

        await stop_reminder(user_id)

        await send_message(user_id, "Working on it...")

        # Save user and request in Neon
        try:
            database_user_id = await asyncio.to_thread(
                save_user,
                user_id,
                user_name
            )

            request_id = await asyncio.to_thread(
                create_recipe_request,
                database_user_id,
                result["request"]
            )

        except Exception as error:
            print("Database Error:", error)
            await send_message(user_id, DATABASE_ERROR_MESSAGE)
            return

        # Generate recipe with Gemini
        try:
            answer = await asyncio.to_thread(
                generate_recipe,
                result["request"]
            )

            # Save generated response
            try:
                await asyncio.to_thread(
                    complete_recipe_request,
                    request_id,
                    answer
                )

            except Exception as error:
                print("Database Save Error:", error)

            await send_message(user_id, answer)

        except Exception as error:

            print("Gemini Error:", error)

            # Record failed request
            try:
                await asyncio.to_thread(
                    fail_recipe_request,
                    request_id,
                    str(error)
                )

            except Exception as db_error:
                print("Database Error:", db_error)

            await send_message(user_id, GEMINI_UNAVAILABLE_MESSAGE)
