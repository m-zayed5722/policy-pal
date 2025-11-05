"""Simple synchronous test of health endpoint."""
import requests

try:
    response = requests.get("http://localhost:8081/health", timeout=5)
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.json()}")
except Exception as e:
    print(f"Error: {type(e).__name__}: {e}")
