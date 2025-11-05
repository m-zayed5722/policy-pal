"""Vector retrieval from Cosmos DB using $vectorSearch."""

import logging
from typing import Any, Optional

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.deps import get_aoai_client, get_settings

logger = logging.getLogger(__name__)


class CosmosRetriever:
    """Async retriever for Cosmos DB vector search."""

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.settings = get_settings()

    async def search(
        self,
        query: str,
        k: int = 6,
        tenant_id: Optional[str] = None,
        filters: Optional[dict[str, str]] = None,
    ) -> list[dict[str, Any]]:
        """
        Perform vector similarity search with metadata filters.
        
        Args:
            query: Search query text
            k: Number of results to return
            tenant_id: Filter by tenant
            filters: Additional metadata filters (policy_type, jurisdiction)
            
        Returns:
            List of matching chunk documents with similarity scores
        """
        # Generate embedding for query
        aoai = await get_aoai_client()
        query_embedding = await aoai.create_embedding(query)

        # Build MongoDB aggregation pipeline with $vectorSearch
        pipeline = []

        # Step 1: Vector search stage
        vector_search_stage = {
            "$search": {
                "cosmosSearch": {
                    "vector": query_embedding,
                    "path": "embedding",
                    "k": k * 2,  # Over-fetch for filtering
                },
                "returnStoredSource": True,
            }
        }
        pipeline.append(vector_search_stage)

        # Step 2: Build match filters
        match_filters = {}

        if tenant_id:
            match_filters["tenant_id"] = tenant_id

        if filters:
            if "policy_type" in filters and filters["policy_type"]:
                match_filters["policy_type"] = filters["policy_type"]
            if "jurisdiction" in filters and filters["jurisdiction"]:
                match_filters["jurisdiction"] = filters["jurisdiction"]

        if match_filters:
            pipeline.append({"$match": match_filters})

        # Step 3: Limit to k results
        pipeline.append({"$limit": k})

        # Step 4: Project fields
        pipeline.append(
            {
                "$project": {
                    "_id": 1,
                    "text": 1,
                    "section": 1,
                    "doc_id": 1,
                    "policy_type": 1,
                    "jurisdiction": 1,
                    "score": {"$meta": "searchScore"},
                }
            }
        )

        # Execute aggregation
        collection = self.db[self.settings.cosmos_coll]

        try:
            cursor = collection.aggregate(pipeline)
            results = await cursor.to_list(length=k)

            logger.info(
                f"Vector search returned {len(results)} results for query: {query[:50]}..."
            )
            logger.debug(f"Filters applied: tenant_id={tenant_id}, filters={filters}")

            return results

        except Exception as e:
            logger.error(f"Vector search failed: {e}", exc_info=True)
            # Fallback: return empty results rather than failing
            return []

    async def search_by_metadata(
        self,
        tenant_id: Optional[str] = None,
        doc_id: Optional[str] = None,
        policy_type: Optional[str] = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """
        Search by metadata only (no vector search).
        
        Useful for browsing documents by attributes.
        """
        collection = self.db[self.settings.cosmos_coll]

        query = {}
        if tenant_id:
            query["tenant_id"] = tenant_id
        if doc_id:
            query["doc_id"] = doc_id
        if policy_type:
            query["policy_type"] = policy_type

        cursor = collection.find(query).limit(limit)
        results = await cursor.to_list(length=limit)

        logger.info(f"Metadata search returned {len(results)} results")
        return results
