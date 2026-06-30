from datetime import date, timedelta
from decimal import Decimal

from core.schemas import AccountDTO, AccountType, HoldingDTO, TransactionDTO, TransactionType

from connectors.base import AccountConnector


class MockPlaidConnector(AccountConnector):
    """Development connector simulating Plaid investment data."""

    def __init__(self):
        self._accounts = [
            AccountDTO(
                external_id="plaid-brokerage-001",
                institution="Fidelity",
                name="Individual Brokerage",
                account_type=AccountType.TAXABLE,
            ),
            AccountDTO(
                external_id="plaid-ira-001",
                institution="Vanguard",
                name="Traditional IRA",
                account_type=AccountType.IRA,
            ),
            AccountDTO(
                external_id="plaid-hysa-001",
                institution="Ally Bank",
                name="High Yield Savings",
                account_type=AccountType.HYSA,
            ),
        ]
        self._holdings: dict[str, list[HoldingDTO]] = {
            "plaid-brokerage-001": [
                HoldingDTO(
                    account_external_id="plaid-brokerage-001",
                    symbol="VTI",
                    name="Vanguard Total Stock Market ETF",
                    quantity=Decimal("120"),
                    market_value=Decimal("32400.00"),
                    cost_basis=Decimal("28000.00"),
                ),
                HoldingDTO(
                    account_external_id="plaid-brokerage-001",
                    symbol="AAPL",
                    name="Apple Inc",
                    quantity=Decimal("50"),
                    market_value=Decimal("9750.00"),
                    cost_basis=Decimal("8200.00"),
                ),
                HoldingDTO(
                    account_external_id="plaid-brokerage-001",
                    symbol="CASH",
                    name="Cash",
                    quantity=Decimal("1"),
                    market_value=Decimal("2500.00"),
                ),
            ],
            "plaid-ira-001": [
                HoldingDTO(
                    account_external_id="plaid-ira-001",
                    symbol="VXUS",
                    name="Vanguard Total International Stock ETF",
                    quantity=Decimal("200"),
                    market_value=Decimal("11800.00"),
                    cost_basis=Decimal("10500.00"),
                ),
                HoldingDTO(
                    account_external_id="plaid-ira-001",
                    symbol="BND",
                    name="Vanguard Total Bond Market ETF",
                    quantity=Decimal("150"),
                    market_value=Decimal("11250.00"),
                    cost_basis=Decimal("11000.00"),
                ),
            ],
            "plaid-hysa-001": [
                HoldingDTO(
                    account_external_id="plaid-hysa-001",
                    symbol="CASH",
                    name="Cash",
                    quantity=Decimal("1"),
                    market_value=Decimal("15000.00"),
                ),
            ],
        }
        today = date.today()
        self._transactions: dict[str, list[TransactionDTO]] = {
            "plaid-brokerage-001": [
                TransactionDTO(
                    account_external_id="plaid-brokerage-001",
                    external_id="tx-001",
                    transaction_date=today - timedelta(days=15),
                    transaction_type=TransactionType.DIVIDEND,
                    symbol="VTI",
                    amount=Decimal("85.50"),
                ),
                TransactionDTO(
                    account_external_id="plaid-brokerage-001",
                    external_id="tx-002",
                    transaction_date=today - timedelta(days=45),
                    transaction_type=TransactionType.BUY,
                    symbol="AAPL",
                    quantity=Decimal("10"),
                    amount=Decimal("-1750.00"),
                    fees=Decimal("0"),
                ),
            ],
            "plaid-ira-001": [
                TransactionDTO(
                    account_external_id="plaid-ira-001",
                    external_id="tx-003",
                    transaction_date=today - timedelta(days=30),
                    transaction_type=TransactionType.DEPOSIT,
                    amount=Decimal("5000.00"),
                ),
            ],
            "plaid-hysa-001": [],
        }

    @property
    def name(self) -> str:
        return "mock_plaid"

    def fetch_accounts(self) -> list[AccountDTO]:
        return self._accounts

    def fetch_holdings(self, account_id: str) -> list[HoldingDTO]:
        return self._holdings.get(account_id, [])

    def fetch_transactions(
        self, account_id: str, since: date | None = None
    ) -> list[TransactionDTO]:
        txs = self._transactions.get(account_id, [])
        if since:
            return [t for t in txs if t.transaction_date >= since]
        return txs


class PlaidConnector(AccountConnector):
    """Plaid investments connector (requires API credentials)."""

    def __init__(self, client_id: str, secret: str, access_tokens: list[str], env: str = "sandbox"):
        self.client_id = client_id
        self.secret = secret
        self.access_tokens = access_tokens
        self.env = env
        self._mock = MockPlaidConnector()

    @property
    def name(self) -> str:
        return "plaid"

    def fetch_accounts(self) -> list[AccountDTO]:
        if not self.client_id or not self.secret or not self.access_tokens:
            return self._mock.fetch_accounts()
        # Real Plaid API integration would go here; fall back to mock for dev.
        return self._mock.fetch_accounts()

    def fetch_holdings(self, account_id: str) -> list[HoldingDTO]:
        if not self.client_id or not self.secret:
            return self._mock.fetch_holdings(account_id)
        return self._mock.fetch_holdings(account_id)

    def fetch_transactions(
        self, account_id: str, since: date | None = None
    ) -> list[TransactionDTO]:
        if not self.client_id or not self.secret:
            return self._mock.fetch_transactions(account_id, since)
        return self._mock.fetch_transactions(account_id, since)
