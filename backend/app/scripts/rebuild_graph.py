"""Full rebuild command wiping the Neo4j projection and rebuilding from canonical SQL facts.

Usage:
    python -m app.scripts.rebuild_graph
"""

import asyncio
import logging
import sys

from app.db.session import async_session_factory
from app.services.m1_graph.graph_service import GraphService

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


async def main() -> int:
    """Execute full rebuild of the graph projection from canonical SQL facts."""
    logger.info("Initializing Neo4j Graph Projection Rebuild...")
    async with async_session_factory() as session:
        service = GraphService()
        node_count, edge_count = await service.rebuild_from_sql(session)
        logger.info(
            "Graph rebuild complete. Total projected nodes: %d, edges: %d.",
            node_count,
            edge_count,
        )
        print(f"OK: Projected {node_count} nodes and {edge_count} edges.")
        return 0


if __name__ == "__main__":
    code = asyncio.run(main())
    sys.exit(code)
