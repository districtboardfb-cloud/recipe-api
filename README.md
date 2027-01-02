# Recipe-API

Recipe-API is a Python-based recipe generation bot powered by Google Gemini and PostgreSQL. It allows users to request recipes through Facebook Messenger, generates detailed recipes with ingredients and step-by-step instructions, and includes automated reminders and request tracking.

## Tech Stack
- Python
- FastAPI
- PostgreSQL (Neon)
- Google Gemini API
- Facebook Messenger integration

## Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/districtboardfb-cloud/recipe-api.git
   cd recipe-api
   hed s
   ```

2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Configure your environment variables in a `.env` file. Add the required database connection and Gemini API configuration locally. Never commit secrets or session credentials.

5. Start the API:
   ```bash
   uvicorn server:app --host 0.0.0.0 --port 8000
   ```

## Deployment

The project is intended for deployment on **Render**.

1. Push the project to a private GitHub repository.
2. Create a new Web Service on Render and connect the repository.
3. Configure the build command:
   ```bash
   pip install -r requirements.txt
   ```
4. Configure the start command:
   ```bash
   uvicorn server:app --host 0.0.0.0 --port $PORT
   ```
5. Add the required environment variables through Render's environment settings.

**Deployment note:** Render's free web services can sleep after inactivity. Background tasks and persistent Messenger connections may stop while the service sleeps, so reliable always-on operation may require a paid hosting option.

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | API status |
| GET | `/health` | Health check |
| POST | `/generate` | Generate a recipe |

## Security
- Keep `.env` out of Git.
- Never upload `cookies.json`, Messenger session files, or API keys.
- Store sensitive configuration securely.

---

Built with Python and Google Gemini.
