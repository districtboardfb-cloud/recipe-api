import sys
import asyncio
from db import test_connection

if sys.platform.startswith("win"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import asyncio

from messenger import router as messenger_router
from recipe_generator import generate_recipe
from reminders import reminder_worker
from messenger_sender import send_message
from messenger_manager import messenger_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("JHP Recipe Bot starting...")

    await messenger_manager.start()

    worker_task = asyncio.create_task(
        reminder_worker(send_message)
    )

    try:
        yield
    finally:
        print("JHP Recipe Bot shutting down...")

        worker_task.cancel()
        try:
            await worker_task
        except asyncio.CancelledError:
            pass

        await messenger_manager.stop()


app = FastAPI(
    title="Recipe-API v3.0",
    description="JHP Recipe API",
    version="3.0",
    lifespan=lifespan
)

app.include_router(messenger_router)


class RecipeRequest(BaseModel):
    request: str


@app.get("/")
async def home():
    return {
        "status": "online",
        "application": "Recipe-API",
        "version": "3.0"
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}


@app.get("/messenger-health")
async def messenger_health():
    """Report the Messenger listener state without attempting a login."""
    state = messenger_manager.get_health()
    status_code = 200 if state["status"] == "healthy" else 503
    if status_code == 503:
        raise HTTPException(status_code=503, detail=state)
    return state

@app.get("/db-health")
async def db_health():
    try:
        result = await asyncio.to_thread(test_connection)

        return {
            "status": "connected",
            "database": "PostgreSQL",
            "version": result["version"]
        }

    except Exception as error:
        print("Database Error:", error)

        raise HTTPException(
            status_code=503,
            detail="Database connection failed."
        )


@app.post("/generate")
async def generate(data: RecipeRequest):
    if not data.request.strip():
        raise HTTPException(
            status_code=400,
            detail="Please provide a recipe request."
        )

    try:
        result = await asyncio.to_thread(
            generate_recipe,
            data.request
        )

        return {
            "status": "success",
            "recipe": result
        }

    except Exception as error:
        print("Gemini Error:", error)

        raise HTTPException(
            status_code=503,
            detail="Gemini is currently unavailable. Please try again later."
        )
