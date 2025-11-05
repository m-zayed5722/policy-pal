"""FastAPI application for PolicyPal."""

import json
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.auth import validate_apim_key
from app.deps import get_cosmos_db, get_settings, shutdown_event, startup_event
from app.graph.nodes import call_llm_streaming, retrieve_chunks, route_intent
from app.models.schemas import (
    ChatRequest,
    ChatResponse,
    GraphContext,
    IngestRequest,
    IngestResponse,
)
from app.rag.ingest import DocumentIngestor

logger = logging.getLogger(__name__)


# ============================================================================
# Application Lifespan
# ============================================================================


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan events."""
    # Startup
    await startup_event()
    yield
    # Shutdown
    await shutdown_event()


# ============================================================================
# FastAPI App
# ============================================================================

app = FastAPI(
    title="PolicyPal",
    description="AI-powered insurance Q&A and claims triage service",
    version="1.0.0",
    lifespan=lifespan,
)

# Mount static files
app.mount("/static", StaticFiles(directory="app/static"), name="static")


# ============================================================================
# Root & Health Check
# ============================================================================


@app.get("/")
async def root():
    """Serve the web UI."""
    return FileResponse("app/static/index.html")


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "policypal"}


# ============================================================================
# Chat Endpoint (SSE Streaming)
# ============================================================================


@app.post("/chat")
async def chat_endpoint(
    request: ChatRequest,
    subscription_key: str = Depends(validate_apim_key),
) -> StreamingResponse:
    """
    Chat endpoint with Server-Sent Events streaming.
    
    Streams text deltas and sends 'done' event at completion.
    """
    logger.info(f"Chat request: tenant={request.tenant_id}, prompt={request.prompt[:50]}...")

    async def event_generator() -> AsyncGenerator[str, None]:
        """Generate SSE events."""
        try:
            # Check if we're in demo mode
            settings = get_settings()
            from app.deps import aoai_client
            
            if aoai_client.is_demo_mode:
                # Simple demo mode - direct mock streaming
                messages = [{"role": "user", "content": request.prompt}]
                async for delta in aoai_client._mock_chat_streaming(messages):
                    event_data = json.dumps({"delta": delta})
                    yield f"data: {event_data}\n\n"
                
                yield "data: {\"done\": true}\n\n"
            else:
                # Full LangGraph pipeline for production
                # Build initial state
                state = GraphContext(
                    messages=[{"role": "user", "content": request.prompt}],
                    tenant_id=request.tenant_id or settings.default_tenant,
                    filters=request.filters or {},
                )
                
                # Execute graph nodes up to LLM
                state_updated = await route_intent(state)

                # Execute appropriate tool/retrieval based on intent
                if state_updated.intent == "qa":
                    state_updated = await retrieve_chunks(state_updated)
                elif state_updated.intent == "premium":
                    from app.graph.nodes import tool_premium

                    state_updated = await tool_premium(state_updated)
                elif state_updated.intent == "triage":
                    from app.graph.nodes import tool_triage

                    state_updated = await tool_triage(state_updated)

                # Stream LLM response
                async for delta in call_llm_streaming(state_updated):
                    # Send delta as SSE event
                    event_data = json.dumps({"delta": delta})
                    yield f"data: {event_data}\n\n"

                # Send completion event
                yield "data: {\"done\": true}\n\n"

        except Exception as e:
            logger.error(f"Chat streaming error: {e}", exc_info=True)
            error_event = json.dumps({"error": str(e)})
            yield f"data: {error_event}\n\n"
            yield "data: {\"done\": true}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        },
    )


# ============================================================================
# Non-Streaming Chat (Optional)
# ============================================================================


@app.post("/chat-sync", response_model=ChatResponse)
async def chat_sync_endpoint(
    request: ChatRequest,
    subscription_key: str = Depends(validate_apim_key),
):
    """
    Non-streaming chat endpoint (for testing).
    
    Returns complete response at once.
    """
    from app.graph.graph import get_graph

    logger.info(f"Chat sync request: {request.prompt[:50]}...")

    # Build initial state
    state = GraphContext(
        messages=[{"role": "user", "content": request.prompt}],
        tenant_id=request.tenant_id or get_settings().default_tenant,
        filters=request.filters or {},
    )

    # Execute graph
    try:
        graph = get_graph()
        result = await graph.ainvoke(state)

        # Extract sources if retrieved
        sources = []
        if result.retrieved:
            sources = [chunk.get("doc_id", "unknown") for chunk in result.retrieved]

        return ChatResponse(
            response=result.final_response,
            intent=result.intent,
            sources=list(set(sources)),
        )

    except Exception as e:
        logger.error(f"Chat execution error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Chat processing failed: {str(e)}")


# ============================================================================
# Ingestion Endpoint
# ============================================================================


@app.post("/ingest", response_model=IngestResponse)
async def ingest_endpoint(
    request: IngestRequest,
    db=Depends(get_cosmos_db),
    subscription_key: str = Depends(validate_apim_key),
):
    """
    Ingest a document into the vector store.
    
    Chunks the document, generates embeddings, and stores in Cosmos DB.
    """
    logger.info(f"Ingest request: file={request.file_path}, tenant={request.tenant_id}")

    ingestor = DocumentIngestor(db)

    try:
        result = await ingestor.ingest_file(
            file_path=request.file_path,
            tenant_id=request.tenant_id,
            doc_id=request.doc_id,
            policy_type=request.policy_type,
            jurisdiction=request.jurisdiction,
        )

        return IngestResponse(
            status=result["status"],
            chunks_created=result["inserted"],
            doc_id=result["doc_id"],
            message=f"Successfully ingested {result['inserted']} chunks "
            f"({result['skipped']} duplicates skipped)",
        )

    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except NotImplementedError as e:
        raise HTTPException(status_code=501, detail=str(e))
    except Exception as e:
        logger.error(f"Ingestion error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")


# ============================================================================
# Entry Point
# ============================================================================


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.port,
        reload=True,
        log_level=settings.log_level.lower(),
    )
