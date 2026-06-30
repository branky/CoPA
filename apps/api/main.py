from contextlib import asynccontextmanager
from typing import Any

from agent.orchestrator import run_agent_chat
from connectors.registry import get_default_connectors
from core.alerts import approve_rebalance, evaluate_alerts, list_alerts, propose_rebalance
from core.analytics import (
    compute_drift,
    compute_performance,
    get_holdings_with_classification,
    portfolio_summary,
)
from core.database import get_db
from core.settings import settings
from core.sync import run_connector_sync
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session


@asynccontextmanager
async def lifespan(app: FastAPI):
    from alembic.config import Config

    from alembic import command

    alembic_cfg = Config("alembic.ini")
    command.upgrade(alembic_cfg, "head")
    yield


app = FastAPI(
    title="Portfolio Agent API",
    description=(
        "Multi-account portfolio management agent "
        "(informational only, not financial advice)."
    ),
    version="0.1.0",
    lifespan=lifespan,
)


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(default_factory=list)


class SyncRequest(BaseModel):
    source: str | None = None


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/sync")
def sync_portfolio(
    db: Session = Depends(get_db),
    body: SyncRequest | None = None,
) -> dict[str, Any]:
    from core.alerts import create_daily_snapshot

    results = []
    for connector in get_default_connectors():
        if body and body.source and connector.name != body.source:
            continue
        results.append(run_connector_sync(db, connector, settings.config_dir))

    create_daily_snapshot(db, settings.config_dir)
    alerts = evaluate_alerts(db, settings.config_dir)
    return {
        "sync_results": results,
        "alerts_created": len(alerts),
    }


@app.get("/portfolio/summary")
def get_summary(db: Session = Depends(get_db)) -> dict[str, Any]:
    return portfolio_summary(db, settings.config_dir)


@app.get("/portfolio/allocation")
def get_allocation(db: Session = Depends(get_db)) -> dict[str, Any]:
    summary = portfolio_summary(db, settings.config_dir)
    return summary["allocation_by_asset_class"]


@app.get("/portfolio/holdings")
def get_holdings_endpoint(db: Session = Depends(get_db)) -> dict[str, Any]:
    holdings = get_holdings_with_classification(db, settings.config_dir)
    return {"count": len(holdings), "holdings": holdings}


@app.get("/portfolio/drift")
def get_drift_endpoint(db: Session = Depends(get_db)) -> dict[str, Any]:
    summary = portfolio_summary(db, settings.config_dir)
    return compute_drift(
        summary["allocation_by_asset_class"]["percentages"],
        config_dir=settings.config_dir,
        threshold_pct=settings.drift_threshold_pct,
    )


@app.get("/portfolio/performance")
def get_performance_endpoint(db: Session = Depends(get_db)) -> dict[str, Any]:
    return compute_performance(db)


@app.get("/alerts")
def get_alerts(
    db: Session = Depends(get_db),
    unacknowledged_only: bool = False,
    limit: int = 50,
) -> dict[str, Any]:
    return {"alerts": list_alerts(db, limit=limit, unacknowledged_only=unacknowledged_only)}


@app.post("/alerts/evaluate")
def evaluate_alerts_endpoint(db: Session = Depends(get_db)) -> dict[str, Any]:
    alerts = evaluate_alerts(db, settings.config_dir)
    return {"alerts_created": len(alerts), "alerts": list_alerts(db, limit=10)}


@app.post("/rebalance/propose")
def propose_rebalance_endpoint(db: Session = Depends(get_db)) -> dict[str, Any]:
    return propose_rebalance(db, settings.config_dir)


@app.post("/rebalance/{proposal_id}/approve")
def approve_rebalance_endpoint(proposal_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    result = approve_rebalance(db, proposal_id)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@app.post("/agent/chat")
def agent_chat(body: ChatRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    messages = [m.model_dump() for m in body.messages]
    if not messages:
        raise HTTPException(status_code=400, detail="At least one message is required")
    return run_agent_chat(db, messages)
