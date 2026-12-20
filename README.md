# AI customer support

A human-supervised Gmail support demo built with FastAPI, Supabase/PostgreSQL, and Pydantic AI. It labels handled mail, saves tickets and events, drafts replies from a small knowledge base, and escalates sensitive or uncertain cases to a person. The included browser dashboard is served by FastAPI.

## Requirements

- Python 3.13 and `uv`
- A dedicated demo Gmail account and Google Cloud OAuth desktop credentials
- A Supabase PostgreSQL database
- An AgentRouter API key with access to the configured OpenAI models
- Docker Compose is optional for deployment

Do not connect a personal inbox or add real customer data until you have reviewed the privacy, security, and escalation behavior. Keep the application in Gmail OAuth testing mode while validating it.

## Local setup

1. Copy `.env.example` to `.env`. On Windows PowerShell:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Create a Google Cloud project, enable Gmail API, add your dedicated mailbox as a test user, and create OAuth Desktop credentials. Save the downloaded file as `credentials.json` in this folder. It is ignored by Git.
3. Generate a refresh token with `uv run python -m scripts.get_refresh_token`, then put the printed values in `.env`. OAuth testing-mode refresh tokens can expire; generate a replacement if Gmail reports `invalid_grant`.
4. Create a Supabase project. Apply `supabase/migrations/20261210000000_create_tables.sql` using the Supabase SQL editor or the Supabase CLI. Set `DATABASE_URL` to the PostgreSQL session-pooler connection string.
5. Set `AGENTROUTER_API_KEY` and a long random `DASHBOARD_PASSWORD` in `.env`. The default AgentRouter URL is `https://agentrouter.org/v1`; set `AGENTROUTER_BASE_URL` if your account uses another compatible endpoint. Set `CLASSIFIER_MODEL` and `AGENT_MODEL` to model IDs available in your AgentRouter account. Do not commit `.env` or `credentials.json`.
6. Install the project and run focused tests:

   ```powershell
   uv sync
   uv run pytest
   ```

7. Seed the knowledge base, start the API and poller in separate terminals:

   ```powershell
   uv run python -m scripts.seed_knowledge_base
   uv run fastapi dev app/main.py
   uv run python -m app.poller
   ```

8. Open `http://127.0.0.1:8000` and sign in using `DASHBOARD_USERNAME` and `DASHBOARD_PASSWORD`. The health endpoint is `http://127.0.0.1:8000/health`.

The health endpoint works without external credentials; Gmail polling, database-backed pages, and AI responses require their corresponding setup values. The test suite uses mocked/local helpers and does not send email or make AI API calls.

## Prompt evaluation

After the database has been migrated and seeded and the AgentRouter key and model IDs are configured, run the small golden-email evaluation set:

```powershell
uv run python -m evals.run_evals
```

Each case calls the live classifier and reply agent and checks its section and action. This makes real model/API calls and can incur usage charges; run it deliberately after prompt or knowledge-base changes.

## Safety and operations

- The system escalates refund requests, delivery-status questions, attachments, safety issues, unsupported questions, and fulfillment actions.
- Python rules—not generated text—decide whether the reply can be sent. A colleague must carry out every refund, replacement, exchange, or shipment.
- The poller and API are separate processes. Run only one poller per inbox.
- The Docker Compose API binds to `127.0.0.1:8080`; access a remote dashboard through an SSH tunnel, not by opening the port publicly.
- Change `POLL_INTERVAL_SECONDS` to a longer interval after testing. Gmail OAuth testing-mode refresh tokens may expire after seven days.
