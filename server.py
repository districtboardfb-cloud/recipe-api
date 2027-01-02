import sys
import asyncio
import os
import secrets
from db import test_connection, get_connection

if sys.platform.startswith("win"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel

from messenger import router as messenger_router
from recipe_generator import generate_recipe
from reminders import reminder_worker
from messenger_sender import send_message
from messenger_manager import messenger_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("JHP Recipe Bot starting...")
    await messenger_manager.start()
    worker_task = asyncio.create_task(reminder_worker(send_message))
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


def require_monitor_token(authorization: str | None):
    expected_token = os.getenv("AUTOPILOT_MONITOR_TOKEN", "")
    if not expected_token:
        raise HTTPException(status_code=503, detail="Autopilot monitoring is not configured.")
    supplied_token = ""
    if authorization and authorization.startswith("Bearer "):
        supplied_token = authorization[7:].strip()
    if not supplied_token or not secrets.compare_digest(supplied_token, expected_token):
        raise HTTPException(status_code=401, detail="Unauthorized.")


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
async def messenger_health(authorization: str | None = Header(default=None)):
    """Return Messenger listener state to an authenticated monitoring client."""
    require_monitor_token(authorization)
    state = messenger_manager.get_health()
    if state["status"] != "healthy":
        raise HTTPException(status_code=503, detail=state)
    return state


@app.get("/autopilot-stats")
async def autopilot_stats(authorization: str | None = Header(default=None)):
    """Return aggregate database statistics to the authenticated Autopilot monitor."""
    require_monitor_token(authorization)

    def load_stats():
        with get_connection() as conn:
            users = conn.execute("SELECT COUNT(*) AS total FROM users").fetchone()["total"]
            requests = conn.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    COUNT(*) FILTER (WHERE status = 'completed') AS completed,
                    COUNT(*) FILTER (WHERE status = 'failed') AS failed
                FROM recipe_requests
                """
            ).fetchone()
            active_reminders = conn.execute(
                "SELECT COUNT(*) AS total FROM reminders WHERE is_active = TRUE"
            ).fetchone()["total"]

            columns = conn.execute(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = current_schema()
                  AND table_name = 'recipe_requests'
                """
            ).fetchall()
            column_names = {row["column_name"] for row in columns}
            date_column = next(
                (name for name in ("created_at", "requested_at") if name in column_names),
                None
            )
            requests_today = None
            if date_column:
                # The column name comes only from the fixed allowlist above.
                today_row = conn.execute(
                    f"SELECT COUNT(*) AS total FROM recipe_requests WHERE {date_column} >= CURRENT_DATE"
                ).fetchone()
                requests_today = today_row["total"]

            return {
                "users": users,
                "requests": requests["total"],
                "completed": requests["completed"],
                "failed": requests["failed"],
                "active_reminders": active_reminders,
                "requests_today": requests_today,
            }

    try:
        return await asyncio.to_thread(load_stats)
    except Exception as error:
        print("Autopilot Stats Error:", error)
        raise HTTPException(status_code=503, detail="Database statistics are unavailable.")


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
        raise HTTPException(status_code=503, detail="Database connection failed.")


@app.post("/generate")
async def generate(data: RecipeRequest):
    if not data.request.strip():
        raise HTTPException(status_code=400, detail="Please provide a recipe request.")
    try:
        result = await asyncio.to_thread(generate_recipe, data.request)
        return {"status": "success", "recipe": result}
    except Exception as error:
        print("Gemini Error:", error)
        raise HTTPException(
            status_code=503,
            detail="Gemini is currently unavailable. Please try again later."
        )
