from decimal import Decimal
from pathlib import Path

import pytest
from connectors.csv_connector import CSVConnector
from connectors.plaid_connector import MockPlaidConnector
from core.analytics import compute_allocation, compute_drift, portfolio_summary
from core.asset_classifier import classify_symbol
from core.models import Base
from core.sync import run_connector_sync
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def test_classify_symbol():
    assert classify_symbol("VTI").value == "us_equity"
    assert classify_symbol("BND").value == "bonds"
    assert classify_symbol("CASH").value == "cash"


def test_csv_connector_parses_accounts():
    connector = CSVConnector(
        holdings_path=FIXTURES / "holdings.csv",
        transactions_path=FIXTURES / "transactions.csv",
    )
    accounts = connector.fetch_accounts()
    assert len(accounts) == 3
    assert {a.external_id for a in accounts} == {
        "csv-brokerage-001",
        "csv-401k-001",
        "csv-hysa-001",
    }


def test_csv_connector_parses_holdings():
    connector = CSVConnector(holdings_path=FIXTURES / "holdings.csv")
    holdings = connector.fetch_holdings("csv-brokerage-001")
    assert len(holdings) == 2
    assert holdings[0].symbol == "VTI"
    assert holdings[0].market_value == Decimal("21600.00")


def test_mock_plaid_connector():
    connector = MockPlaidConnector()
    accounts = connector.fetch_accounts()
    assert len(accounts) == 3
    holdings = connector.fetch_holdings("plaid-brokerage-001")
    assert any(h.symbol == "AAPL" for h in holdings)


def test_sync_and_summary(db_session):
    connector = CSVConnector(
        holdings_path=FIXTURES / "holdings.csv",
        transactions_path=FIXTURES / "transactions.csv",
    )
    result = run_connector_sync(db_session, connector, config_dir="config")
    assert result["accounts_synced"] == 3
    assert result["holdings_synced"] == 5

    summary = portfolio_summary(db_session, config_dir="config")
    assert summary["holdings_count"] == 5
    assert summary["total_value"] > 0


def test_allocation_and_drift(db_session):
    connector = MockPlaidConnector()
    run_connector_sync(db_session, connector, config_dir="config")
    summary = portfolio_summary(db_session, config_dir="config")
    allocation = summary["allocation_by_asset_class"]
    drift = compute_drift(allocation["percentages"], config_dir="config", threshold_pct=5.0)
    assert "items" in drift
    assert drift["max_drift_pct"] >= 0


def test_compute_allocation_empty():
    result = compute_allocation([])
    assert result["total_value"] == 0.0
