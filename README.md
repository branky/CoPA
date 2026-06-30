# Portfolio Agent

Multi-account portfolio management agent that aggregates holdings across financial accounts, analyzes allocation and risk, and provides a read-only LLM agent for natural-language Q&A.

**Disclaimer:** This software provides informational tools only. It is not financial advice. Trade execution requires explicit human approval.

**Repository:** [github.com/branky/map](https://github.com/branky/map)

## Publish to GitHub

If `branky/map` is a new empty repo, push this project:

```bash
git remote add map git@github.com:branky/map.git   # skip if already added
git push -u map cursor/portfolio-agent-e2a4:main
```

Then open the repo in Cursor and use `main` as the default branch.

## Features

- **Multi-source ingestion:** CSV import, mock Plaid connector (dev), Plaid API stub
- **Unified portfolio view:** Holdings, allocation by asset class and account
- **Analytics:** Drift vs target allocation, concentration risk, performance snapshots
- **Agent:** Tool-calling LLM (OpenAI) with deterministic fallback when no API key is set
- **Alerts:** Drift, concentration, and cash-drag monitoring
- **Rebalance proposals:** Class-level trade suggestions with human approval workflow

## Quick Start

### Prerequisites

- Docker and Docker Compose
- Python 3.12+ (for local development without Docker)

### Run with Docker

```bash
cp .env.example .env
docker compose up --build
```

API: http://localhost:8000  
Docs: http://localhost:8000/docs

### Run migrations

```bash
pip install -e ".[dev]"
export PYTHONPATH=packages:apps
alembic upgrade head
```

### Sync sample data

```bash
curl -X POST http://localhost:8000/sync
curl http://localhost:8000/portfolio/summary
curl http://localhost:8000/portfolio/drift
```

### Agent chat

```bash
curl -X POST http://localhost:8000/agent/chat \
  -H "Content-Type: application/json" \
  -d '{"messages":[{"role":"user","content":"What is my bond allocation?"}]}'
```

Set `OPENAI_API_KEY` in `.env` for full conversational agent behavior.

## Project Layout

```
apps/api/           FastAPI REST + agent endpoints
apps/worker/        Scheduled sync and alert evaluation
packages/core/      Models, analytics, sync, alerts
packages/connectors/ CSV, mock Plaid, Plaid stub
packages/agent/     Tool definitions and orchestrator
config/             Target allocation and asset class maps
tests/fixtures/     Sample CSV holdings and transactions
```

## Configuration

- `config/target_allocation.yaml` — target weights by asset class
- `config/asset_class_map.yaml` — symbol → asset class mapping
- `.env` — database URL, API keys, alert thresholds

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| POST | `/sync` | Sync all connectors, snapshot, evaluate alerts |
| GET | `/portfolio/summary` | Total value and allocation |
| GET | `/portfolio/allocation` | Asset class breakdown |
| GET | `/portfolio/holdings` | All holdings |
| GET | `/portfolio/drift` | Drift vs targets |
| GET | `/portfolio/performance` | Historical returns |
| GET | `/alerts` | List alerts |
| POST | `/alerts/evaluate` | Run alert rules |
| POST | `/rebalance/propose` | Generate rebalance proposal |
| POST | `/rebalance/{id}/approve` | Approve proposal (no execution in v1) |
| POST | `/agent/chat` | Natural-language portfolio Q&A |

## Development

```bash
pip install -e ".[dev]"
export PYTHONPATH=packages:apps
pytest
ruff check packages apps tests
```

## Security

- Store credentials in environment variables, never in code
- Use a private repository for real financial data
- All trade proposals require explicit approval; v1 does not execute trades

## License

Apache 2.0
