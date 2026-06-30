
import pytest
from connectors.plaid_connector import MockPlaidConnector
from core.alerts import approve_rebalance, evaluate_alerts, propose_rebalance
from core.models import Base
from core.sync import run_connector_sync
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def test_evaluate_alerts(db_session):
    run_connector_sync(db_session, MockPlaidConnector(), config_dir="config")
    alerts = evaluate_alerts(db_session, config_dir="config")
    assert isinstance(alerts, list)


def test_propose_and_approve_rebalance(db_session):
    run_connector_sync(db_session, MockPlaidConnector(), config_dir="config")
    proposal = propose_rebalance(db_session, config_dir="config")
    assert proposal["requires_approval"] is True
    assert proposal["estimated_total_trades"] >= 0

    if proposal.get("proposal_id"):
        result = approve_rebalance(db_session, proposal["proposal_id"])
        assert result["status"] == "approved"


def test_agent_tools(db_session):
    from agent.tools import execute_tool, get_drift, get_portfolio_summary

    run_connector_sync(db_session, MockPlaidConnector(), config_dir="config")
    summary = get_portfolio_summary(db_session)
    assert summary["total_value"] > 0

    drift = get_drift(db_session)
    assert "items" in drift

    tool_result = execute_tool(db_session, "get_portfolio_summary", "{}")
    assert "total_value" in tool_result


def test_agent_fallback_chat(db_session):
    from agent.orchestrator import run_agent_chat

    run_connector_sync(db_session, MockPlaidConnector(), config_dir="config")
    response = run_agent_chat(
        db_session,
        [{"role": "user", "content": "What is my portfolio allocation?"}],
    )
    assert response["mode"] == "fallback"
    assert "Portfolio" in response["reply"] or "Allocation" in response["reply"]
