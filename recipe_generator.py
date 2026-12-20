
import os
import time
from dotenv import load_dotenv
from google import genai

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing!")

client = genai.Client(api_key=API_KEY)

MODEL = "gemini-3.5-flash-lite"

SYSTEM_INSTRUCTIONS = """
You are a friendly home cooking assistant.

Your writing style:
- Friendly and casual.
- Simple household ingredients.
- Exact measurements.
- Numbered cooking instructions.
- Helpful substitutions.
- Optional toppings and tips.
- Easy-to-understand language.
- Occasional emojis.

For recipes, include:
1. Recipe name
2. Serving size
3. Ingredients
4. Instructions
5. Helpful tips

For cooking questions, answer the exact question
without unnecessarily generating a full recipe.

Every request is completely independent.
Never assume previous conversations.
"""

def generate_recipe(user_request):

    for attempt in range(4):
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=user_request,
                config={
                    "system_instruction": SYSTEM_INSTRUCTIONS,
                    "temperature": 0.8,
                }
            )

            if not response.text:
                raise RuntimeError("Gemini returned an empty response.")

            return response.text.strip()

        except Exception as error:
            if "503" in str(error) or "UNAVAILABLE" in str(error):
                if attempt == 3:
                    raise RuntimeError(
                        "Gemini is currently overloaded. Please try again later."
                    ) from error

                wait_time = 5 * (2 ** attempt)
                print(f"Gemini busy. Retrying in {wait_time} seconds...")
                time.sleep(wait_time)

            else:
                raise
