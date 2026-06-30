import json
from typing import Any

from core.alerts import list_alerts
from core.analytics import (
    compute_concentration,
    compute_drift,
    compute_performance,
    get_holdings_with_classification,
    portfolio_summary,
)
from core.settings import settings
from sqlalchemy.orm import Session


def get_portfolio_summary(db: Session) -> dict[str, Any]:
    return portfolio_summary(db, settings.config_dir)


def get_holdings(
    db: Session,
    account_name: str | None = None,
    symbol: str | None = None,
    asset_class: str | None = None,
) -> dict[str, Any]:
    holdings = get_holdings_with_classification(db, settings.config_dir)
    if account_name:
        holdings = [h for h in holdings if account_name.lower() in h["account_name"].lower()]
    if symbol:
        holdings = [h for h in holdings if h["symbol"].upper() == symbol.upper()]
    if asset_class:
        holdings = [h for h in holdings if h["asset_class"] == asset_class.lower()]
    return {"count": len(holdings), "holdings": holdings}


def get_drift(db: Session) -> dict[str, Any]:
    summary = portfolio_summary(db, settings.config_dir)
    return compute_drift(
        summary["allocation_by_asset_class"]["percentages"],
        config_dir=settings.config_dir,
        threshold_pct=settings.drift_threshold_pct,
    )


def get_performance(db: Session) -> dict[str, Any]:
    return compute_performance(db)


def get_concentration_risk(db: Session) -> dict[str, Any]:
    holdings = get_holdings_with_classification(db, settings.config_dir)
    return compute_concentration(holdings, threshold_pct=settings.concentration_threshold_pct)


def get_recent_transactions(db: Session, limit: int = 20) -> dict[str, Any]:
    from core.models import Account, Transaction
    from sqlalchemy import select

    stmt = (
        select(Transaction, Account)
        .join(Account, Transaction.account_id == Account.id)
        .order_by(Transaction.transaction_date.desc())
        .limit(limit)
    )
    rows = db.execute(stmt).all()
    txs = [
        {
            "date": tx.transaction_date.isoformat(),
            "type": tx.transaction_type.value,
            "symbol": tx.symbol,
            "amount": float(tx.amount),
            "account": account.name,
        }
        for tx, account in rows
    ]
    return {"count": len(txs), "transactions": txs}


def get_active_alerts(db: Session) -> dict[str, Any]:
    return {"alerts": list_alerts(db, unacknowledged_only=True)}


TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "get_portfolio_summary",
            "description": (
                "Get total portfolio value and allocation breakdown "
                "by asset class and account."
            ),
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_holdings",
            "description": (
                "List holdings, optionally filtered by account name, symbol, or asset class."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "account_name": {"type": "string"},
                    "symbol": {"type": "string"},
                    "asset_class": {"type": "string"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_drift",
            "description": "Compare current allocation vs target and report drift.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_performance",
            "description": "Get portfolio performance returns over 1M, 3M, 1Y, and YTD.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_concentration_risk",
            "description": "Identify top positions and concentration risk breaches.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_recent_transactions",
            "description": "Get recent transactions across all accounts.",
            "parameters": {
                "type": "object",
                "properties": {"limit": {"type": "integer", "default": 20}},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_active_alerts",
            "description": "Get unacknowledged portfolio alerts (drift, concentration, cash drag).",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
]

TOOL_HANDLERS = {
    "get_portfolio_summary": lambda db, args: get_portfolio_summary(db),
    "get_holdings": lambda db, args: get_holdings(
        db,
        account_name=args.get("account_name"),
        symbol=args.get("symbol"),
        asset_class=args.get("asset_class"),
    ),
    "get_drift": lambda db, args: get_drift(db),
    "get_performance": lambda db, args: get_performance(db),
    "get_concentration_risk": lambda db, args: get_concentration_risk(db),
    "get_recent_transactions": lambda db, args: get_recent_transactions(db, args.get("limit", 20)),
    "get_active_alerts": lambda db, args: get_active_alerts(db),
}


def execute_tool(db: Session, name: str, arguments: str | dict[str, Any]) -> str:
    if name not in TOOL_HANDLERS:
        return json.dumps({"error": f"Unknown tool: {name}"})
    args = json.loads(arguments) if isinstance(arguments, str) else arguments
    result = TOOL_HANDLERS[name](db, args)
    return json.dumps(result, default=str)


SYSTEM_PROMPT = """You are a portfolio management assistant. \
You help users understand their investments across multiple accounts.

CRITICAL RULES:
- NEVER invent or estimate portfolio numbers. Always use the provided tools to fetch real data.
- If a tool returns no data, say so clearly.
- You provide information only, not fiduciary financial advice.
- For rebalancing or trades, remind the user that execution requires explicit approval.
- When discussing allocation, cite specific percentages from tool results.
"""
