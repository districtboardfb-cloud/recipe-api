# Recipe-API

Recipe-API is a Python-based recipe generation API and Facebook Messenger bot powered by Google Gemini and PostgreSQL.

It allows users to request recipes directly through Facebook Messenger, generating detailed recipes with ingredients, measurements, and step-by-step instructions. The application also includes automated reminders and recipe request tracking.

## Features

- AI-powered recipe generation using Google Gemini.
- Facebook Messenger integration.
- Detailed ingredients and cooking instructions.
- Automated reminders.
- Recipe request tracking.
- PostgreSQL database integration.
- REST API powered by FastAPI.

## Tech Stack

| Technology | Purpose |
|---|---|
| Python | Core application |
| FastAPI | REST API framework |
| PostgreSQL (Neon) | Database |
| Google Gemini API | AI recipe generation |
| Facebook Messenger | User interaction |
| Render | Application hosting |

## Getting Started

### Prerequisites

- Python 3.10 or newer
- Git
- Required API credentials and database configuration

### Installation

1. Clone the repository:

   ```bash
   git clone https://github.com/districtboardfb-cloud/recipe-api.git
   cd recipe-api
   ```

2. Create a virtual environment:

   ```bash
   python -m venv venv
   ```

3. Activate the virtual environment.

   **Windows:**
   ```powershell
   venv\Scripts\activate
   ```

   **Linux/macOS:**
   ```bash
   source venv/bin/activate
   ```

4. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

5. Configure your environment variables using a local `.env` file. Add the required database connection, Gemini API configuration, and other application credentials.

6. Start the API:

   ```bash
   uvicorn server:app --host 0.0.0.0 --port 8000
   ```

The API should now be available at `http://localhost:8000`. Interactive API documentation is available at `http://localhost:8000/docs`.

## Deployment

Recipe-API is designed to be deployed on **Render**.

1. Push the project to GitHub.
2. Create a new Web Service on Render.
3. Connect your GitHub repository.
4. Configure the build command:

   ```bash
   pip install -r requirements.txt
   ```

5. Configure the start command:

   ```bash
   uvicorn server:app --host 0.0.0.0 --port $PORT
   ```

6. Add the required environment variables through Render's environment settings.

### Deployment Notes

Render's free web services may sleep after periods of inactivity. This can interrupt background tasks and persistent Messenger connections.

For more reliable operation, consider hosting options that support continuously running services. The external monitoring service should run independently of this Render service so it can still detect an outage.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Application status |
| GET | `/health` | Application health check |
| POST | `/generate` | Generate a recipe |

## Security

- Never commit `.env` files.
- Never upload `cookies.json` or Messenger session credentials.
- Never expose API keys or database connection strings.
- Store sensitive configuration in environment variables or secure hosting secrets.
- Restrict access to administrative credentials.

## Project Information

**Project:** Recipe-API  
**Version:** 3.0  
**Language:** Python  
**AI Provider:** Google Gemini  
**Database:** PostgreSQL (Neon)  
**Hosting:** Render

---

Built with Python, FastAPI, Google Gemini, and PostgreSQL.
