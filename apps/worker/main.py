import logging
import time

from apscheduler.schedulers.blocking import BlockingScheduler
from connectors.registry import get_default_connectors
from core.alerts import create_daily_snapshot, evaluate_alerts
from core.database import SessionLocal
from core.settings import settings
from core.sync import run_connector_sync

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def run_sync_job() -> None:
    logger.info("Starting scheduled portfolio sync")
    db = SessionLocal()
    try:
        for connector in get_default_connectors():
            result = run_connector_sync(db, connector, settings.config_dir)
            logger.info("Sync result: %s", result)
        create_daily_snapshot(db, settings.config_dir)
        alerts = evaluate_alerts(db, settings.config_dir)
        logger.info("Created %d alerts", len(alerts))
    except Exception:
        logger.exception("Sync job failed")
    finally:
        db.close()


def main() -> None:
    logger.info("Worker starting; sync interval=%d minutes", settings.sync_interval_minutes)
    run_sync_job()

    scheduler = BlockingScheduler()
    scheduler.add_job(
        run_sync_job,
        "interval",
        minutes=settings.sync_interval_minutes,
        id="portfolio_sync",
    )
    scheduler.start()


if __name__ == "__main__":
    while True:
        try:
            main()
        except Exception:
            logger.exception("Worker crashed, restarting in 30s")
            time.sleep(30)
