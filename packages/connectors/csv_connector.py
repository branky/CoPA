import csv
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from core.schemas import AccountDTO, AccountType, HoldingDTO, TransactionDTO, TransactionType

from connectors.base import AccountConnector


class CSVConnector(AccountConnector):
    """Import holdings and transactions from CSV exports.

    Expected holdings CSV columns:
      account_id, institution, account_name, account_type, symbol, name,
      quantity, market_value, cost_basis (optional)

    Expected transactions CSV columns:
      account_id, transaction_id, date, type, symbol, quantity, amount, fees (optional)
    """

    def __init__(self, holdings_path: str | Path, transactions_path: str | Path | None = None):
        self.holdings_path = Path(holdings_path)
        self.transactions_path = Path(transactions_path) if transactions_path else None
        self._holdings_rows: list[dict[str, str]] = []
        self._transaction_rows: list[dict[str, str]] = []
        self._load()

    @property
    def name(self) -> str:
        return "csv"

    def _load(self) -> None:
        if self.holdings_path.exists():
            with self.holdings_path.open(newline="", encoding="utf-8") as f:
                self._holdings_rows = list(csv.DictReader(f))
        if self.transactions_path and self.transactions_path.exists():
            with self.transactions_path.open(newline="", encoding="utf-8") as f:
                self._transaction_rows = list(csv.DictReader(f))

    @staticmethod
    def _decimal(value: str | None, default: str = "0") -> Decimal:
        if not value or not value.strip():
            return Decimal(default)
        try:
            return Decimal(value.replace(",", "").replace("$", "").strip())
        except InvalidOperation:
            return Decimal(default)

    @staticmethod
    def _parse_account_type(value: str) -> AccountType:
        try:
            return AccountType(value.lower().strip())
        except ValueError:
            return AccountType.OTHER

    @staticmethod
    def _parse_tx_type(value: str) -> TransactionType:
        try:
            return TransactionType(value.lower().strip())
        except ValueError:
            return TransactionType.OTHER

    def fetch_accounts(self) -> list[AccountDTO]:
        seen: dict[str, AccountDTO] = {}
        for row in self._holdings_rows:
            account_id = row["account_id"].strip()
            if account_id in seen:
                continue
            seen[account_id] = AccountDTO(
                external_id=account_id,
                institution=row.get("institution", "unknown").strip(),
                name=row.get("account_name", account_id).strip(),
                account_type=self._parse_account_type(row.get("account_type", "other")),
                raw_payload=dict(row),
            )
        return list(seen.values())

    def fetch_holdings(self, account_id: str) -> list[HoldingDTO]:
        holdings = []
        for row in self._holdings_rows:
            if row["account_id"].strip() != account_id:
                continue
            cost_basis_raw = row.get("cost_basis")
            holdings.append(
                HoldingDTO(
                    account_external_id=account_id,
                    symbol=row["symbol"].strip().upper(),
                    name=row.get("name", "").strip(),
                    quantity=self._decimal(row.get("quantity")),
                    market_value=self._decimal(row.get("market_value")),
                    cost_basis=self._decimal(cost_basis_raw) if cost_basis_raw else None,
                    raw_payload=dict(row),
                )
            )
        return holdings

    def fetch_transactions(
        self, account_id: str, since: date | None = None
    ) -> list[TransactionDTO]:
        if not self._transaction_rows:
            return []
        result = []
        for row in self._transaction_rows:
            if row["account_id"].strip() != account_id:
                continue
            tx_date = date.fromisoformat(row["date"].strip())
            if since and tx_date < since:
                continue
            result.append(
                TransactionDTO(
                    account_external_id=account_id,
                    external_id=row["transaction_id"].strip(),
                    transaction_date=tx_date,
                    transaction_type=self._parse_tx_type(row.get("type", "other")),
                    symbol=row.get("symbol", "").strip().upper() or None,
                    quantity=self._decimal(row.get("quantity")) if row.get("quantity") else None,
                    amount=self._decimal(row.get("amount")),
                    fees=self._decimal(row.get("fees")),
                    raw_payload=dict(row),
                )
            )
        return result
