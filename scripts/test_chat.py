"""
Helper script to test the chat endpoint locally.

Usage:
    python scripts/test_chat.py "What are the travel exclusions?"
"""

import asyncio
import json
import sys

import httpx


async def test_chat(prompt: str, base_url: str = "http://localhost:8080"):
    """Test the chat endpoint with SSE streaming."""
    url = f"{base_url}/chat"

    payload = {
        "prompt": prompt,
        "tenant_id": "manu-demo",
        "filters": {"policy_type": "Life", "jurisdiction": "CA"},
    }

    print(f"Testing: {prompt}")
    print("=" * 60)

    async with httpx.AsyncClient(timeout=60.0) as client:
        async with client.stream("POST", url, json=payload) as response:
            response.raise_for_status()

            print("\nStreaming response:")
            print("-" * 60)

            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    data_str = line[6:]  # Remove 'data: ' prefix
                    try:
                        data = json.loads(data_str)
                        if "delta" in data:
                            print(data["delta"], end="", flush=True)
                        elif "done" in data:
                            print("\n" + "-" * 60)
                            print("Stream complete!")
                        elif "error" in data:
                            print(f"\nError: {data['error']}")
                    except json.JSONDecodeError:
                        pass

    print("\n" + "=" * 60)


async def main():
    """Main entry point."""
    if len(sys.argv) < 2:
        print("Usage: python test_chat.py 'Your question here'")
        print("\nExamples:")
        print('  python test_chat.py "What are the travel exclusions?"')
        print('  python test_chat.py "Calculate premium for 35-year-old, $250k coverage"')
        print('  python test_chat.py "Triage a $50k accident claim"')
        sys.exit(1)

    prompt = sys.argv[1]
    base_url = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8080"

    await test_chat(prompt, base_url)


if __name__ == "__main__":
    asyncio.run(main())
