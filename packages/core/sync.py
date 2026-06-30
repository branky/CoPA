from datetime import datetime

from connectors.base import AccountConnector
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.asset_classifier import classify_symbol
from core.models import (
    Account,
    AccountTypeEnum,
    AssetClassEnum,
    Holding,
    Transaction,
    TransactionTypeEnum,
)
from core.schemas import AccountDTO, HoldingDTO, TransactionDTO


def _map_account_type(account_type: str) -> AccountTypeEnum:
    mapping = {e.value: e for e in AccountTypeEnum}
    return mapping.get(account_type, AccountTypeEnum.OTHER)


def _map_transaction_type(tx_type: str) -> TransactionTypeEnum:
    mapping = {e.value: e for e in TransactionTypeEnum}
    return mapping.get(tx_type, TransactionTypeEnum.OTHER)


def _map_asset_class(asset_class: str | None) -> AssetClassEnum | None:
    if not asset_class:
        return None
    mapping = {e.value: e for e in AssetClassEnum}
    return mapping.get(asset_class.value if hasattr(asset_class, "value") else asset_class)


def upsert_account(db: Session, account: AccountDTO) -> Account:
    existing = db.execute(
        select(Account).where(Account.external_id == account.external_id)
    ).scalar_one_or_none()
    if existing:
        existing.institution = account.institution
        existing.name = account.name
        existing.account_type = _map_account_type(account.account_type.value)
        existing.currency = account.currency
        existing.raw_payload = account.raw_payload
        existing.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(existing)
        return existing

    row = Account(
        external_id=account.external_id,
        institution=account.institution,
        name=account.name,
        account_type=_map_account_type(account.account_type.value),
        currency=account.currency,
        raw_payload=account.raw_payload,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def sync_holdings(
    db: Session, account: Account, holdings: list[HoldingDTO], config_dir: str = "config"
) -> int:
    existing = db.execute(select(Holding).where(Holding.account_id == account.id)).scalars().all()
    for h in existing:
        db.delete(h)
    db.flush()

    now = datetime.utcnow()
    for dto in holdings:
        asset_class = dto.asset_class or classify_symbol(dto.symbol, config_dir)
        holding = Holding(
            account_id=account.id,
            symbol=dto.symbol.upper(),
            name=dto.name,
            quantity=dto.quantity,
            market_value=dto.market_value,
            cost_basis=dto.cost_basis,
            asset_class=_map_asset_class(asset_class),
            currency=dto.currency,
            raw_payload=dto.raw_payload,
            as_of=now,
        )
        db.add(holding)
    db.commit()
    return len(holdings)


def sync_transactions(db: Session, account: Account, transactions: list[TransactionDTO]) -> int:
    count = 0
    for dto in transactions:
        existing = db.execute(
            select(Transaction).where(Transaction.external_id == dto.external_id)
        ).scalar_one_or_none()
        if existing:
            continue
        tx = Transaction(
            account_id=account.id,
            external_id=dto.external_id,
            transaction_date=dto.transaction_date,
            transaction_type=_map_transaction_type(dto.transaction_type.value),
            symbol=dto.symbol.upper() if dto.symbol else None,
            quantity=dto.quantity,
            amount=dto.amount,
            fees=dto.fees,
            currency=dto.currency,
            raw_payload=dto.raw_payload,
        )
        db.add(tx)
        count += 1
    db.commit()
    return count


def run_connector_sync(
    db: Session, connector: AccountConnector, config_dir: str = "config"
) -> dict[str, int | str]:
    accounts_synced = 0
    holdings_synced = 0
    transactions_synced = 0

    for account_dto in connector.fetch_accounts():
        account = upsert_account(db, account_dto)
        accounts_synced += 1
        holdings = connector.fetch_holdings(account_dto.external_id)
        holdings_synced += sync_holdings(db, account, holdings, config_dir)
        transactions = connector.fetch_transactions(account_dto.external_id)
        transactions_synced += sync_transactions(db, account, transactions)

    return {
        "connector": connector.name,
        "accounts_synced": accounts_synced,
        "holdings_synced": holdings_synced,
        "transactions_synced": transactions_synced,
    }
