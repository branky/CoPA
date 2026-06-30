from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.asset_classifier import classify_symbol, load_target_allocation
from core.models import Account, Holding, Snapshot
from core.schemas import AssetClass


def _decimal(value: Decimal | float | int) -> Decimal:
    return Decimal(str(value))


def get_holdings_with_classification(
    db: Session, config_dir: str = "config"
) -> list[dict[str, Any]]:
    stmt = (
        select(Holding, Account)
        .join(Account, Holding.account_id == Account.id)
        .order_by(Holding.market_value.desc())
    )
    rows = db.execute(stmt).all()
    result = []
    for holding, account in rows:
        asset_class = holding.asset_class or classify_symbol(holding.symbol, config_dir)
        result.append(
            {
                "account_id": account.id,
                "account_name": account.name,
                "institution": account.institution,
                "account_type": account.account_type.value,
                "symbol": holding.symbol,
                "name": holding.name,
                "quantity": float(holding.quantity),
                "market_value": float(holding.market_value),
                "cost_basis": float(holding.cost_basis) if holding.cost_basis else None,
                "asset_class": asset_class.value
                if isinstance(asset_class, AssetClass)
                else asset_class,
                "as_of": holding.as_of.isoformat() if holding.as_of else None,
            }
        )
    return result


def compute_allocation(
    holdings: list[dict[str, Any]], group_by: str = "asset_class"
) -> dict[str, Any]:
    totals: dict[str, Decimal] = {}
    total_value = Decimal("0")
    for h in holdings:
        value = _decimal(h["market_value"])
        total_value += value
        key = h.get(group_by, "unknown")
        totals[key] = totals.get(key, Decimal("0")) + value

    if total_value == 0:
        return {"total_value": 0.0, "breakdown": {}, "percentages": {}}

    breakdown = {k: float(v) for k, v in totals.items()}
    percentages = {k: float(v / total_value * 100) for k, v in totals.items()}
    return {
        "total_value": float(total_value),
        "breakdown": breakdown,
        "percentages": percentages,
    }


def compute_drift(
    current_percentages: dict[str, float],
    config_dir: str = "config",
    threshold_pct: float = 5.0,
) -> dict[str, Any]:
    targets = load_target_allocation(config_dir)
    target_pct = {k: v * 100 for k, v in targets.items()}
    all_keys = set(current_percentages) | set(target_pct)
    drift_items = []
    for key in sorted(all_keys):
        current = current_percentages.get(key, 0.0)
        target = target_pct.get(key, 0.0)
        delta = current - target
        drift_items.append(
            {
                "asset_class": key,
                "current_pct": round(current, 2),
                "target_pct": round(target, 2),
                "delta_pct": round(delta, 2),
                "overweight": delta > threshold_pct,
                "underweight": delta < -threshold_pct,
            }
        )
    max_drift = max((abs(d["delta_pct"]) for d in drift_items), default=0.0)
    return {
        "threshold_pct": threshold_pct,
        "max_drift_pct": round(max_drift, 2),
        "needs_rebalance": max_drift > threshold_pct,
        "items": drift_items,
    }


def compute_concentration(
    holdings: list[dict[str, Any]], threshold_pct: float = 15.0
) -> dict[str, Any]:
    allocation = compute_allocation(holdings)
    total = _decimal(allocation["total_value"])
    if total == 0:
        return {"threshold_pct": threshold_pct, "positions": [], "breaches": []}

    positions = []
    breaches = []
    for h in holdings:
        pct = float(_decimal(h["market_value"]) / total * 100)
        item = {
            "symbol": h["symbol"],
            "account_name": h["account_name"],
            "market_value": h["market_value"],
            "pct_of_portfolio": round(pct, 2),
        }
        positions.append(item)
        if pct > threshold_pct:
            breaches.append(item)

    positions.sort(key=lambda x: x["pct_of_portfolio"], reverse=True)
    return {
        "threshold_pct": threshold_pct,
        "top_positions": positions[:10],
        "breaches": breaches,
    }


def compute_performance(db: Session) -> dict[str, Any]:
    stmt = select(Snapshot).order_by(Snapshot.snapshot_date.asc())
    snapshots = db.execute(stmt).scalars().all()
    if not snapshots:
        return {"available": False, "message": "No snapshots yet. Run sync to create history."}

    values = [(s.snapshot_date, float(s.total_value)) for s in snapshots]
    latest = values[-1]
    result: dict[str, Any] = {
        "available": True,
        "latest_date": latest[0].isoformat(),
        "latest_value": latest[1],
        "history": [{"date": d.isoformat(), "value": v} for d, v in values],
    }

    def period_return(days: int) -> float | None:
        if len(values) < 2:
            return None
        target_date = latest[0].toordinal() - days
        past = [v for d, v in values if d.toordinal() <= target_date]
        if not past:
            return None
        start_val = past[-1]
        if start_val == 0:
            return None
        return round((latest[1] - start_val) / start_val * 100, 2)

    result["returns"] = {
        "1m_pct": period_return(30),
        "3m_pct": period_return(90),
        "1y_pct": period_return(365),
        "ytd_pct": _ytd_return(values),
    }
    return result


def _ytd_return(values: list[tuple[date, float]]) -> float | None:
    if not values:
        return None
    latest_date, latest_val = values[-1]
    ytd_start = date(latest_date.year, 1, 1)
    past = [v for d, v in values if d <= ytd_start]
    if not past:
        past = [values[0][1]]
    start_val = past[-1]
    if start_val == 0:
        return None
    return round((latest_val - start_val) / start_val * 100, 2)


def portfolio_summary(db: Session, config_dir: str = "config") -> dict[str, Any]:
    holdings = get_holdings_with_classification(db, config_dir)
    allocation = compute_allocation(holdings)
    by_account = compute_allocation(holdings, group_by="account_name")
    return {
        "holdings_count": len(holdings),
        "total_value": allocation["total_value"],
        "allocation_by_asset_class": allocation,
        "allocation_by_account": by_account,
        "as_of": max((h["as_of"] for h in holdings if h["as_of"]), default=None),
    }
