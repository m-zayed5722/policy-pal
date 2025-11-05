"""
Utility script to ingest sample policy document.

Usage:
    python scripts/ingest_sample.py
"""

import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.deps import get_cosmos_db, startup_event
from app.rag.ingest import DocumentIngestor


async def main():
    """Ingest the sample policy document."""
    print("Starting sample document ingestion...")

    # Initialize connections
    await startup_event()

    # Get database
    db = await get_cosmos_db()

    # Create ingestor
    ingestor = DocumentIngestor(db)

    # Ingest sample policy
    sample_file = Path(__file__).parent.parent / "sample_policy.txt"

    if not sample_file.exists():
        print(f"Error: Sample file not found at {sample_file}")
        return

    print(f"Ingesting: {sample_file}")

    result = await ingestor.ingest_file(
        file_path=str(sample_file),
        tenant_id="manu-demo",
        doc_id="policy_life_2024_001",
        policy_type="Life",
        jurisdiction="CA",
    )

    print("\n" + "=" * 60)
    print("INGESTION COMPLETE")
    print("=" * 60)
    print(f"Status: {result['status']}")
    print(f"Document ID: {result['doc_id']}")
    print(f"Total chunks: {result['total_chunks']}")
    print(f"Inserted: {result['inserted']}")
    print(f"Skipped (duplicates): {result['skipped']}")
    print("=" * 60)

    print("\nNow try querying with:")
    print('curl -N -X POST http://localhost:8080/chat \\')
    print('  -H "Content-Type: application/json" \\')
    print('  -d \'{"prompt": "What are the travel exclusions?", "tenant_id": "manu-demo"}\'')


if __name__ == "__main__":
    asyncio.run(main())
