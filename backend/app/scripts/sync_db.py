"""Idempotently syncs database tables with SQLAlchemy declarative models."""

from app.db.base import Base
from app.db.session import sync_engine
import app.models.entities
import app.models.extraction
import app.models.filings
import app.models.graph
import app.models.indexing
import app.models.instruments
import app.models.market
import app.models.metrics
import app.models.parsing
import app.models.review
import app.models.sanity
import app.models.validation

def sync_schema():
    print(f"Syncing schema with engine: {sync_engine.url}...")
    Base.metadata.create_all(bind=sync_engine)
    print("Schema synchronized successfully!")

if __name__ == "__main__":
    sync_schema()

