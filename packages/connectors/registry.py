from pathlib import Path

from core.settings import settings

from connectors.base import AccountConnector
from connectors.csv_connector import CSVConnector
from connectors.plaid_connector import MockPlaidConnector, PlaidConnector


def get_default_connectors(fixtures_dir: str | Path | None = None) -> list[AccountConnector]:
    connectors: list[AccountConnector] = []
    fixtures = Path(fixtures_dir or "tests/fixtures")

    holdings_csv = fixtures / "holdings.csv"
    transactions_csv = fixtures / "transactions.csv"
    if holdings_csv.exists():
        connectors.append(
            CSVConnector(
                holdings_path=holdings_csv,
                transactions_path=transactions_csv if transactions_csv.exists() else None,
            )
        )

    if settings.plaid_client_id and settings.plaid_secret:
        connectors.append(
            PlaidConnector(
                client_id=settings.plaid_client_id,
                secret=settings.plaid_secret,
                access_tokens=[],
                env=settings.plaid_env,
            )
        )
    else:
        connectors.append(MockPlaidConnector())

    return connectors
