from abc import ABC, abstractmethod
from datetime import date

from core.schemas import AccountDTO, HoldingDTO, TransactionDTO


class AccountConnector(ABC):
    """Protocol for fetching normalized portfolio data from external sources."""

    @property
    @abstractmethod
    def name(self) -> str:
        ...

    @abstractmethod
    def fetch_accounts(self) -> list[AccountDTO]:
        ...

    @abstractmethod
    def fetch_holdings(self, account_id: str) -> list[HoldingDTO]:
        ...

    @abstractmethod
    def fetch_transactions(
        self, account_id: str, since: date | None = None
    ) -> list[TransactionDTO]:
        ...
