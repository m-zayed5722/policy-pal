"""Application configuration and dependency injection."""

import logging
import os
from functools import lru_cache
from typing import AsyncGenerator

import httpx
from fastapi import HTTPException
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Azure OpenAI
    aoai_endpoint: str
    aoai_api_key: str
    aoai_chat_deployment: str
    aoai_embed_deployment: str
    aoai_api_version: str = "2024-10-01-preview"

    # Cosmos DB
    cosmos_conn_str: str
    cosmos_db: str = "policypal"
    cosmos_coll: str = "chunks"

    # Application
    default_tenant: str = "manu-demo"
    log_level: str = "INFO"
    
    # Demo mode flag
    demo_mode: bool = False
    port: int = 8080

    # Auth
    auth_required: bool = True
    apim_valid_keys: str = ""  # Comma-separated keys for dev/test

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


def setup_logging():
    """Configure application logging."""
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper()),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )


# ============================================================================
# Cosmos DB Dependencies
# ============================================================================


class CosmosDBClient:
    """Wrapper for Cosmos DB Motor client."""

    def __init__(self):
        self.client: AsyncIOMotorClient | None = None
        self.db: AsyncIOMotorDatabase | None = None

    async def connect(self):
        """Initialize Cosmos DB connection."""
        settings = get_settings()
        try:
            # Only connect if valid connection string provided
            if not settings.cosmos_conn_str.startswith("mongodb://<"):
                # Use short timeout to avoid hanging on invalid connections
                self.client = AsyncIOMotorClient(
                    settings.cosmos_conn_str,
                    serverSelectionTimeoutMS=5000,
                    connectTimeoutMS=5000
                )
                self.db = self.client[settings.cosmos_db]
                # Test connection with a simple command
                await self.client.admin.command('ping')
                logging.info(f"Connected to Cosmos DB: {settings.cosmos_db}")
            else:
                logging.warning("Cosmos DB connection string not configured - running in demo mode")
                self.db = None
        except Exception as e:
            logging.warning(f"Could not connect to Cosmos DB: {e} - running in demo mode")
            self.db = None
            if self.client:
                self.client.close()
                self.client = None

    async def close(self):
        """Close Cosmos DB connection."""
        if self.client:
            self.client.close()
            logging.info("Closed Cosmos DB connection")

    def get_collection(self, collection_name: str | None = None):
        """Get collection handle."""
        settings = get_settings()
        coll_name = collection_name or settings.cosmos_coll
        if not self.db:
            raise RuntimeError("Database not connected")
        return self.db[coll_name]


# Global Cosmos client instance
cosmos_client = CosmosDBClient()


async def get_cosmos_db() -> AsyncIOMotorDatabase:
    """Dependency: Get Cosmos DB database instance."""
    if not cosmos_client.db:
        await cosmos_client.connect()
    if not cosmos_client.db:
        raise HTTPException(
            status_code=503,
            detail="Cosmos DB not available - please configure COSMOS_CONN_STR in .env"
        )
    return cosmos_client.db


# ============================================================================
# Azure OpenAI Dependencies
# ============================================================================


class AzureOpenAIClient:
    """Async client for Azure OpenAI."""

    def __init__(self):
        self.settings = get_settings()
        self.client = httpx.AsyncClient(timeout=120.0)
        self.is_demo_mode = self._check_demo_mode()
        
    def _check_demo_mode(self) -> bool:
        """Check if running in demo mode (no valid credentials)."""
        return (
            self.settings.aoai_endpoint.startswith("https://<") or
            self.settings.aoai_api_key == "your-aoai-api-key-here" or
            self.settings.demo_mode
        )

    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()

    def _get_headers(self) -> dict[str, str]:
        """Get headers for Azure OpenAI requests."""
        return {
            "api-key": self.settings.aoai_api_key,
            "Content-Type": "application/json",
        }
    
    async def _mock_chat_streaming(self, messages: list[dict[str, str]]):
        """Generate mock streaming responses for demo mode."""
        import asyncio
        
        user_message = messages[-1].get("content", "").lower()
        
        # Determine response based on user input
        if "deductible" in user_message:
            response = "Based on your policy, your deductible is $500 for comprehensive coverage and $1,000 for collision coverage. This means you'll pay this amount out-of-pocket before insurance kicks in for covered claims."
        elif "claim" in user_message or "file" in user_message:
            response = "To file a claim:\n\n1. Contact us at 1-800-POLICY (available 24/7)\n2. Provide your policy number and incident details\n3. Upload photos and documentation through our mobile app\n4. We'll assign an adjuster within 24 hours\n5. Track your claim status online\n\nFor emergencies, call immediately. For non-urgent claims, you can file online at any time."
        elif "coverage" in user_message or "covered" in user_message:
            response = "Your PolicyPal insurance includes:\n\n✅ Comprehensive Coverage: $50,000\n✅ Collision Coverage: $25,000\n✅ Liability Protection: $100,000/$300,000\n✅ Medical Payments: $10,000\n✅ Uninsured Motorist: $50,000\n✅ Roadside Assistance: Included\n\nYour policy also includes rental car reimbursement up to $30/day and glass coverage with no deductible."
        elif "premium" in user_message or "cost" in user_message or "price" in user_message:
            response = "Your current premium breakdown:\n\n• Base Premium: $850/year\n• Multi-policy Discount: -$85\n• Safe Driver Discount: -$127.50\n• Good Student Discount: -$42.50\n\n💰 Total Annual Premium: $595/year\n📅 Monthly Payment: $49.58\n\nYou're saving $255/year with your current discounts! Your next payment is due on the 15th of next month."
        elif "accident" in user_message or "crash" in user_message:
            response = "I'm sorry to hear about the accident. Let's start the claims process:\n\n🚨 Immediate Steps:\n1. Ensure everyone is safe\n2. Call 911 if there are injuries\n3. Document the scene with photos\n4. Exchange information with other parties\n5. File a police report if required\n\n📋 Next Steps:\n1. Call our claims hotline: 1-800-CLAIM-NOW\n2. Reference your policy #: POL-2024-12345\n3. Upload photos through our app\n\nWould you like me to connect you with a claims specialist right now?"
        else:
            response = f"I'm an AI insurance assistant running in demo mode. I can help you with:\n\n• Policy information and coverage details\n• Deductible and premium calculations  \n• Claims filing process\n• Coverage questions\n\nTo enable full AI capabilities with real policy data, the administrator needs to configure Azure OpenAI credentials.\n\nHow can I assist you today?"
        
        # Stream the response word by word for realistic effect
        words = response.split()
        for i, word in enumerate(words):
            await asyncio.sleep(0.05)  # Simulate typing delay
            if i == len(words) - 1:
                yield word
            else:
                yield word + " "

    async def chat_completion(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 2000,
        stream: bool = False,
    ):
        """
        Call Azure OpenAI chat completion.
        
        Returns async generator if stream=True, else dict.
        """
        # Use mock responses in demo mode
        if self.is_demo_mode:
            if stream:
                return self._mock_chat_streaming(messages)
            else:
                # Collect full mock response
                full_response = ""
                async for chunk in self._mock_chat_streaming(messages):
                    full_response += chunk
                return {
                    "choices": [{
                        "message": {
                            "role": "assistant",
                            "content": full_response
                        }
                    }]
                }
        
        url = (
            f"{self.settings.aoai_endpoint}/openai/deployments/"
            f"{self.settings.aoai_chat_deployment}/chat/completions"
            f"?api-version={self.settings.aoai_api_version}"
        )

        payload = {
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": stream,
        }

        if stream:
            return self._stream_chat(url, payload)
        else:
            response = await self.client.post(url, headers=self._get_headers(), json=payload)
            response.raise_for_status()
            return response.json()

    async def _stream_chat(self, url: str, payload: dict):
        """Stream chat completion chunks."""
        async with self.client.stream(
            "POST", url, headers=self._get_headers(), json=payload
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if line.startswith("data: ") and line != "data: [DONE]":
                    yield line[6:]  # Strip 'data: ' prefix

    async def create_embedding(self, text: str) -> list[float]:
        """Generate embedding for text."""
        # Return mock embedding in demo mode
        if self.is_demo_mode:
            import random
            random.seed(hash(text) % (2**32))
            return [random.random() for _ in range(1536)]
        
        url = (
            f"{self.settings.aoai_endpoint}/openai/deployments/"
            f"{self.settings.aoai_embed_deployment}/embeddings"
            f"?api-version={self.settings.aoai_api_version}"
        )

        payload = {"input": text}

        response = await self.client.post(url, headers=self._get_headers(), json=payload)
        response.raise_for_status()
        result = response.json()
        return result["data"][0]["embedding"]


# Global AOAI client instance
aoai_client = AzureOpenAIClient()


async def get_aoai_client() -> AzureOpenAIClient:
    """Dependency: Get Azure OpenAI client."""
    return aoai_client


# ============================================================================
# Lifespan Events
# ============================================================================


async def startup_event():
    """Application startup: initialize connections."""
    setup_logging()
    logging.info("Starting PolicyPal service...")
    await cosmos_client.connect()


async def shutdown_event():
    """Application shutdown: cleanup resources."""
    logging.info("Shutting down PolicyPal service...")
    await cosmos_client.close()
    await aoai_client.close()
