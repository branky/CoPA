from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.analytics import (
    compute_allocation,
    compute_concentration,
    compute_drift,
    get_holdings_with_classification,
)
from core.asset_classifier import load_target_allocation
from core.models import (
    Alert,
    AlertSeverityEnum,
    AlertTypeEnum,
    RebalanceProposal,
    Snapshot,
)
from core.schemas import AssetClass
from core.settings import settings


def create_daily_snapshot(db: Session, config_dir: str = "config") -> Snapshot | None:
    holdings = get_holdings_with_classification(db, config_dir)
    allocation = compute_allocation(holdings)
    if allocation["total_value"] == 0:
        return None

    today = date.today()
    existing = db.execute(
        select(Snapshot).where(Snapshot.snapshot_date == today)
    ).scalar_one_or_none()
    if existing:
        existing.total_value = Decimal(str(allocation["total_value"]))
        existing.allocation_json = allocation
        db.commit()
        db.refresh(existing)
        return existing

    snapshot = Snapshot(
        snapshot_date=today,
        total_value=Decimal(str(allocation["total_value"])),
        allocation_json=allocation,
    )
    db.add(snapshot)
    db.commit()
    db.refresh(snapshot)
    return snapshot


def evaluate_alerts(db: Session, config_dir: str = "config") -> list[Alert]:
    holdings = get_holdings_with_classification(db, config_dir)
    allocation = compute_allocation(holdings)
    alerts: list[Alert] = []

    drift = compute_drift(
        allocation["percentages"],
        config_dir=config_dir,
        threshold_pct=settings.drift_threshold_pct,
    )
    if drift["needs_rebalance"]:
        alerts.append(
            Alert(
                alert_type=AlertTypeEnum.DRIFT,
                severity=AlertSeverityEnum.WARNING,
                message=f"Portfolio drift exceeds {settings.drift_threshold_pct}% threshold",
                details=drift,
            )
        )

    concentration = compute_concentration(
        holdings, threshold_pct=settings.concentration_threshold_pct
    )
    if concentration["breaches"]:
        alerts.append(
            Alert(
                alert_type=AlertTypeEnum.CONCENTRATION,
                severity=AlertSeverityEnum.WARNING,
                message="One or more positions exceed concentration threshold",
                details=concentration,
            )
        )

    cash_pct = allocation["percentages"].get(AssetClass.CASH.value, 0.0)
    if cash_pct > settings.cash_drag_threshold_pct:
        alerts.append(
            Alert(
                alert_type=AlertTypeEnum.CASH_DRAG,
                severity=AlertSeverityEnum.INFO,
                message=(
                    f"Cash allocation ({cash_pct:.1f}%) exceeds "
                    f"{settings.cash_drag_threshold_pct}%"
                ),
                details={"cash_pct": cash_pct, "threshold_pct": settings.cash_drag_threshold_pct},
            )
        )

    for alert in alerts:
        db.add(alert)
    if alerts:
        db.commit()
    return alerts


def propose_rebalance(db: Session, config_dir: str = "config") -> dict[str, Any]:
    holdings = get_holdings_with_classification(db, config_dir)
    allocation = compute_allocation(holdings)
    targets = load_target_allocation(config_dir)
    total = Decimal(str(allocation["total_value"]))
    if total == 0 or not targets:
        return {
            "trades": [],
            "estimated_total_trades": 0,
            "notes": "No holdings or targets configured",
        }

    current_breakdown = {k: Decimal(str(v)) for k, v in allocation["breakdown"].items()}
    trades: list[dict[str, Any]] = []

    for asset_class, target_weight in targets.items():
        target_value = total * Decimal(str(target_weight))
        current_value = current_breakdown.get(asset_class, Decimal("0"))
        delta = target_value - current_value
        if abs(delta) < total * Decimal("0.01"):
            continue
        action = "buy" if delta > 0 else "sell"
        trades.append(
            {
                "asset_class": asset_class,
                "action": action,
                "amount_usd": float(abs(delta)),
                "current_value": float(current_value),
                "target_value": float(target_value),
            }
        )

    proposal = RebalanceProposal(
        trades_json=trades,
        notes="Class-level rebalance proposal. Requires human approval before execution.",
        status="pending",
    )
    db.add(proposal)
    db.commit()
    db.refresh(proposal)

    return {
        "proposal_id": proposal.id,
        "trades": trades,
        "estimated_total_trades": len(trades),
        "notes": proposal.notes,
        "requires_approval": True,
        "status": proposal.status,
    }


def approve_rebalance(db: Session, proposal_id: int) -> dict[str, Any]:
    proposal = db.get(RebalanceProposal, proposal_id)
    if not proposal:
        return {"error": "Proposal not found"}
    if proposal.status != "pending":
        return {"error": f"Proposal already {proposal.status}"}
    proposal.status = "approved"
    proposal.approved_at = datetime.utcnow()
    db.commit()
    return {
        "proposal_id": proposal.id,
        "status": proposal.status,
        "message": "Approved. Execution not implemented in v1 — paper trade only.",
        "trades": proposal.trades_json,
    }


def list_alerts(
    db: Session,
    limit: int = 50,
    unacknowledged_only: bool = False,
) -> list[dict[str, Any]]:
    stmt = select(Alert).order_by(Alert.created_at.desc()).limit(limit)
    if unacknowledged_only:
        stmt = stmt.where(Alert.acknowledged.is_(False))
    alerts = db.execute(stmt).scalars().all()
    return [
        {
            "id": a.id,
            "alert_type": a.alert_type.value,
            "severity": a.severity.value,
            "message": a.message,
            "details": a.details,
            "acknowledged": a.acknowledged,
            "created_at": a.created_at.isoformat(),
        }
        for a in alerts
    ]
