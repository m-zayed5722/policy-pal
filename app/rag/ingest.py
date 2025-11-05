"""Document ingestion: chunk, embed, and store in Cosmos DB."""

import hashlib
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

import aiofiles
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.deps import get_aoai_client, get_settings
from app.models.schemas import ChunkDocument
from app.rag.chunkers import SimpleTextChunker, extract_section_from_text

logger = logging.getLogger(__name__)


class DocumentIngestor:
    """Async document ingestor for PolicyPal."""

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.settings = get_settings()
        self.chunker = SimpleTextChunker(chunk_size=800, chunk_overlap=200)

    async def ingest_file(
        self,
        file_path: str,
        tenant_id: str,
        doc_id: Optional[str] = None,
        policy_type: Optional[str] = None,
        jurisdiction: Optional[str] = None,
    ) -> dict:
        """
        Ingest a text or PDF file into Cosmos DB.
        
        Args:
            file_path: Path to file to ingest
            tenant_id: Tenant identifier
            doc_id: Document identifier (defaults to filename)
            policy_type: Policy type classification
            jurisdiction: Legal jurisdiction
            
        Returns:
            Dictionary with ingestion results
        """
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        # Generate doc_id if not provided
        if not doc_id:
            doc_id = path.stem

        logger.info(f"Ingesting file: {file_path} as doc_id={doc_id}")

        # Read file content
        if path.suffix.lower() == ".pdf":
            # TODO: Implement PDF extraction (requires PyPDF2 or similar)
            # For now, raise an error
            raise NotImplementedError("PDF ingestion requires PyPDF2 - use .txt files for now")
        else:
            # Read as text file
            async with aiofiles.open(file_path, "r", encoding="utf-8") as f:
                content = await f.read()

        # Chunk the document
        chunks = list(self.chunker.chunk_text(content))
        logger.info(f"Created {len(chunks)} chunks from {file_path}")

        # Embed and store chunks
        aoai = await get_aoai_client()
        collection = self.db[self.settings.cosmos_coll]

        inserted_count = 0
        skipped_count = 0

        for idx, chunk in enumerate(chunks):
            text = chunk["text"]
            section = chunk["section"] or extract_section_from_text(text)

            # Generate hash for deduplication
            text_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()

            # Check if chunk already exists
            existing = await collection.find_one({"hash": text_hash, "tenant_id": tenant_id})
            if existing:
                logger.debug(f"Skipping duplicate chunk {idx + 1}/{len(chunks)}")
                skipped_count += 1
                continue

            # Generate embedding
            try:
                embedding = await aoai.create_embedding(text)
            except Exception as e:
                logger.error(f"Failed to embed chunk {idx + 1}: {e}")
                continue

            # Create document
            chunk_doc = ChunkDocument(
                id=f"{doc_id}_chunk_{idx}",
                tenant_id=tenant_id,
                doc_id=doc_id,
                section=section,
                text=text,
                embedding=embedding,
                policy_type=policy_type,
                jurisdiction=jurisdiction,
                hash=f"sha256:{text_hash}",
                created_utc=datetime.utcnow().isoformat() + "Z",
            )

            # Insert into Cosmos
            try:
                await collection.insert_one(chunk_doc.model_dump(by_alias=True))
                inserted_count += 1
                logger.debug(f"Inserted chunk {idx + 1}/{len(chunks)}")
            except Exception as e:
                logger.error(f"Failed to insert chunk {idx + 1}: {e}")

        logger.info(
            f"Ingestion complete: {inserted_count} inserted, {skipped_count} skipped (duplicates)"
        )

        return {
            "status": "success",
            "doc_id": doc_id,
            "total_chunks": len(chunks),
            "inserted": inserted_count,
            "skipped": skipped_count,
        }

    async def delete_document(self, doc_id: str, tenant_id: str) -> int:
        """
        Delete all chunks for a document.
        
        Returns:
            Number of chunks deleted
        """
        collection = self.db[self.settings.cosmos_coll]
        result = await collection.delete_many({"doc_id": doc_id, "tenant_id": tenant_id})
        logger.info(f"Deleted {result.deleted_count} chunks for doc_id={doc_id}")
        return result.deleted_count
