import enum
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


class AccountType(str, enum.Enum):
    TAXABLE = "taxable"
    IRA = "ira"
    ROTH_IRA = "roth_ira"
    K401 = "401k"
    HYSA = "hysa"
    BROKERAGE = "brokerage"
    OTHER = "other"


class TransactionType(str, enum.Enum):
    BUY = "buy"
    SELL = "sell"
    DIVIDEND = "dividend"
    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    TRANSFER = "transfer"
    FEE = "fee"
    OTHER = "other"


class AssetClass(str, enum.Enum):
    US_EQUITY = "us_equity"
    INTL_EQUITY = "intl_equity"
    BONDS = "bonds"
    CASH = "cash"
    REAL_ESTATE = "real_estate"
    OTHER = "other"


class AccountDTO(BaseModel):
    external_id: str
    institution: str
    name: str
    account_type: AccountType
    currency: str = "USD"
    raw_payload: dict[str, Any] = Field(default_factory=dict)


class HoldingDTO(BaseModel):
    account_external_id: str
    symbol: str
    name: str = ""
    quantity: Decimal
    market_value: Decimal
    cost_basis: Decimal | None = None
    asset_class: AssetClass | None = None
    currency: str = "USD"
    raw_payload: dict[str, Any] = Field(default_factory=dict)


class TransactionDTO(BaseModel):
    account_external_id: str
    external_id: str
    transaction_date: date
    transaction_type: TransactionType
    symbol: str | None = None
    quantity: Decimal | None = None
    amount: Decimal
    fees: Decimal = Decimal("0")
    currency: str = "USD"
    raw_payload: dict[str, Any] = Field(default_factory=dict)


class SnapshotHoldingDTO(BaseModel):
    symbol: str
    market_value: Decimal
    asset_class: AssetClass


class PortfolioSnapshotDTO(BaseModel):
    snapshot_date: date
    total_value: Decimal
    holdings: list[SnapshotHoldingDTO]


class AlertSeverity(str, enum.Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class AlertType(str, enum.Enum):
    DRIFT = "drift"
    CONCENTRATION = "concentration"
    CASH_DRAG = "cash_drag"
    SYNC_FAILURE = "sync_failure"


class AlertDTO(BaseModel):
    alert_type: AlertType
    severity: AlertSeverity
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class RebalanceProposalDTO(BaseModel):
    trades: list[dict[str, Any]]
    estimated_total_trades: int
    notes: str = ""
    requires_approval: bool = True
