import enum
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class AccountTypeEnum(str, enum.Enum):
    TAXABLE = "taxable"
    IRA = "ira"
    ROTH_IRA = "roth_ira"
    K401 = "401k"
    HYSA = "hysa"
    BROKERAGE = "brokerage"
    OTHER = "other"


class TransactionTypeEnum(str, enum.Enum):
    BUY = "buy"
    SELL = "sell"
    DIVIDEND = "dividend"
    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    TRANSFER = "transfer"
    FEE = "fee"
    OTHER = "other"


class AssetClassEnum(str, enum.Enum):
    US_EQUITY = "us_equity"
    INTL_EQUITY = "intl_equity"
    BONDS = "bonds"
    CASH = "cash"
    REAL_ESTATE = "real_estate"
    OTHER = "other"


class AlertTypeEnum(str, enum.Enum):
    DRIFT = "drift"
    CONCENTRATION = "concentration"
    CASH_DRAG = "cash_drag"
    SYNC_FAILURE = "sync_failure"


class AlertSeverityEnum(str, enum.Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    external_id: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    institution: Mapped[str] = mapped_column(String(128))
    name: Mapped[str] = mapped_column(String(256))
    account_type: Mapped[AccountTypeEnum] = mapped_column(Enum(AccountTypeEnum))
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    raw_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    holdings: Mapped[list["Holding"]] = relationship(back_populates="account")
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="account")


class Holding(Base):
    __tablename__ = "holdings"
    __table_args__ = (UniqueConstraint("account_id", "symbol", name="uq_holding_account_symbol"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    name: Mapped[str] = mapped_column(String(256), default="")
    quantity: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    market_value: Mapped[Decimal] = mapped_column(Numeric(20, 2))
    cost_basis: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    asset_class: Mapped[AssetClassEnum | None] = mapped_column(Enum(AssetClassEnum), nullable=True)
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    raw_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    as_of: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    account: Mapped["Account"] = relationship(back_populates="holdings")


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (UniqueConstraint("external_id", name="uq_transaction_external_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    external_id: Mapped[str] = mapped_column(String(128))
    transaction_date: Mapped[date] = mapped_column(Date)
    transaction_type: Mapped[TransactionTypeEnum] = mapped_column(Enum(TransactionTypeEnum))
    symbol: Mapped[str | None] = mapped_column(String(32), nullable=True)
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(20, 2))
    fees: Mapped[Decimal] = mapped_column(Numeric(20, 2), default=Decimal("0"))
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    raw_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    account: Mapped["Account"] = relationship(back_populates="transactions")


class Snapshot(Base):
    __tablename__ = "snapshots"
    __table_args__ = (UniqueConstraint("snapshot_date", name="uq_snapshot_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    snapshot_date: Mapped[date] = mapped_column(Date, index=True)
    total_value: Mapped[Decimal] = mapped_column(Numeric(20, 2))
    allocation_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(primary_key=True)
    alert_type: Mapped[AlertTypeEnum] = mapped_column(Enum(AlertTypeEnum))
    severity: Mapped[AlertSeverityEnum] = mapped_column(Enum(AlertSeverityEnum))
    message: Mapped[str] = mapped_column(Text)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    acknowledged: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class RebalanceProposal(Base):
    __tablename__ = "rebalance_proposals"

    id: Mapped[int] = mapped_column(primary_key=True)
    trades_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    notes: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
