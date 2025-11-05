"""Quick test script for the health endpoint."""
import httpx
import asyncio

async def test_health():
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get("http://localhost:8081/health")
            print(f"Status: {response.status_code}")
            print(f"Response: {response.json()}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(test_health())
