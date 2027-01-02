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
- Recipe-API Autopilot health monitoring with Discord and email notifications.

## Tech Stack

| Technology | Purpose |
|---|---|
| Python | Core application |
| FastAPI | REST API framework |
| PostgreSQL (Neon) | Database |
| Google Gemini API | AI recipe generation |
| Facebook Messenger | User interaction |
| Render | Application hosting |
| GitHub Actions | Independent Autopilot monitoring |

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

The external Autopilot monitor runs through GitHub Actions, independently of the Render service, so it can detect when the API is unavailable. GitHub scheduled workflows can be delayed, so checks are not guaranteed to run at the exact minute.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Application status |
| GET | `/health` | Application health check |
| GET | `/db-health` | PostgreSQL connection check |
| GET | `/messenger-health` | Protected Messenger listener status |
| POST | `/generate` | Generate a recipe |

### Messenger Health Authentication

The `/messenger-health` endpoint requires an authorization header:

```http
Authorization: Bearer YOUR_AUTOPILOT_MONITOR_TOKEN
```

Set `AUTOPILOT_MONITOR_TOKEN` in Render's environment settings. The same value must be stored as a GitHub Actions repository secret. Do not put the token in source code or commit it.

## Recipe-API Autopilot

Autopilot is an independent monitoring workflow in `.github/workflows/`.

- Checks the API, PostgreSQL, and Messenger health endpoints every 30 minutes.
- Sends Discord and email alerts when a service goes down.
- Sends recovery notifications when a previously failing service becomes healthy.
- Avoids repeatedly alerting for an unchanged service state.
- Sends a daily health report at 07:15 Bangladesh time.
- Can also be started manually from the GitHub Actions tab.

### GitHub Actions Secrets

Add these repository secrets under **Settings → Secrets and variables → Actions**:

| Secret | Purpose |
|---|---|
| `RECIPE_API_URL` | Base URL, for example the deployed Render service URL |
| `AUTOPILOT_MONITOR_TOKEN` | Must match the Render environment variable |
| `DISCORD_WEBHOOK_URL` | Discord channel webhook URL |
| `SMTP_HOST` | Email provider's SMTP server |
| `SMTP_PORT` | Usually 587 for STARTTLS, depending on provider |
| `SMTP_USERNAME` | SMTP account username |
| `SMTP_PASSWORD` | SMTP credential or app password |
| `ALERT_EMAIL_FROM` | Sender email address |
| `ALERT_EMAIL_TO` | Recipient email address |

Use your email provider's official SMTP settings. Never commit webhook URLs, SMTP credentials, or monitoring tokens.

### Running Autopilot

After the secrets are configured and the workflow files are on the default branch:

1. Open the repository's **Actions** tab.
2. Select **Recipe-API Autopilot**.
3. Choose **Run workflow** to perform an initial check.
4. Check the workflow run logs to confirm the health checks and notification delivery.

The daily report workflow can also be run manually. A failed health check makes the monitoring workflow show a failure, while the notification step reports the detected issue.

Autopilot reports service status and does not attempt to log in to Messenger, replace session credentials, or bypass account security checks. Re-authentication must be completed through the approved login process.

The Messenger heartbeat confirms that the listener coroutine is still running. It cannot independently verify that Facebook's remote connection is still responsive if the client silently disconnects without ending the listener coroutine. Treat this as listener-process health, not a guarantee of end-to-end Messenger delivery.

## Security

- Never commit `.env` files.
- Never upload `cookies.json` or Messenger session credentials.
- Never expose API keys or database connection strings.
- Store sensitive configuration in environment variables or secure hosting secrets.
- Restrict access to administrative credentials.
- Keep the Messenger health endpoint token-protected.

## Project Information

**Project:** Recipe-API  
**Version:** 3.0  
**Language:** Python  
**AI Provider:** Google Gemini  
**Database:** PostgreSQL (Neon)  
**Hosting:** Render

---

Built with Python, FastAPI, Google Gemini, and PostgreSQL.
