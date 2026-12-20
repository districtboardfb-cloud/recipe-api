
import asyncio

from recipe_generator import generate_recipe
from reminders import start_reminder, stop_reminder
from db import (
    save_user,
    create_recipe_request,
    complete_recipe_request,
    fail_recipe_request
)

# Stores prompt message IDs.
pending_recipe_prompts = {}

HELP_MESSAGE = """Did you want to request a recipe?

Type !recipe to start a recipe request.

You can also use:
!request_recipe chocolate cake
!request_recipe steamed dumplings"""


PROMPT_MESSAGE = """🍳 What recipe would you like?

Please REPLY directly to this message with your desired recipe.

Example: chocolate cake"""


INVALID_MESSAGE = "Invalid syntax... Please try again!"


GEMINI_UNAVAILABLE_MESSAGE = """⚠️ Sorry! Gemini is currently unavailable right now.

Please try your request again in a few minutes."""


DATABASE_ERROR_MESSAGE = """⚠️ Sorry! The recipe service is temporarily unavailable.

Please try again in a few minutes."""


def handle_command(message):
    message = message.strip()

    if not message:
        return None

    if message == "!request_recipe":
        return {"type": "help"}

    if message == "!recipe":
        return {"type": "prompt"}

    if message.startswith("!request_recipe "):
        request = message[len("!request_recipe "):].strip()

        if request:
            return {"type": "generate", "request": request}

        return {"type": "prompt"}

    if message.startswith("!"):
        return {"type": "invalid"}

    return None


async def process_message(
    message,
    user_id,
    user_name,
    send_message,
    thread_id=None,
    replied_to_message_id=None
):

    result = handle_command(message)

    # Check whether this is a reply to a pending recipe prompt.
    if result is None:
        prompt_key = (str(thread_id), str(user_id))
        expected_prompt_id = pending_recipe_prompts.get(prompt_key)

        if (
            expected_prompt_id
            and replied_to_message_id
            and str(replied_to_message_id) == str(expected_prompt_id)
        ):
            request = message.strip()

            if request:
                pending_recipe_prompts.pop(prompt_key, None)
                result = {"type": "generate", "request": request}

        if result is None:
            return

    command_type = result["type"]

    if command_type == "help":
        await start_reminder(user_id, user_name, send_message, thread_id)
        await send_message(thread_id, HELP_MESSAGE)
        return

    if command_type == "prompt":
        prompt_id = await send_message(thread_id, PROMPT_MESSAGE)

        if prompt_id:
            pending_recipe_prompts[(str(thread_id), str(user_id))] = str(prompt_id)
            print(f"[Recipe] Prompt registered for user {user_id}: {prompt_id}")
        else:
            print("[Recipe] ERROR: Could not obtain prompt message ID.")
        return

    if command_type == "invalid":
        await send_message(thread_id, INVALID_MESSAGE)
        return

    if command_type == "generate":
        await stop_reminder(user_id)

        await send_message(thread_id, "Working on it...")

        try:
            database_user_id = await asyncio.to_thread(
                save_user, user_id, user_name
            )

            request_id = await asyncio.to_thread(
                create_recipe_request, database_user_id, result["request"]
            )

        except Exception as error:
            print("Database Error:", error)
            await send_message(thread_id, DATABASE_ERROR_MESSAGE)
            return

        try:
            answer = await asyncio.to_thread(
                generate_recipe, result["request"]
            )

            try:
                await asyncio.to_thread(
                    complete_recipe_request, request_id, answer
                )
            except Exception as error:
                print("Database Save Error:", error)

            await send_message(thread_id, answer)

        except Exception as error:
            print("Gemini Error:", error)

            try:
                await asyncio.to_thread(
                    fail_recipe_request, request_id, str(error)
                )
            except Exception as db_error:
                print("Database Error:", db_error)

            await send_message(thread_id, GEMINI_UNAVAILABLE_MESSAGE)
