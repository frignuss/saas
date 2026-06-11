import os
import requests
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("OPENROUTER_API_KEY")
headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
data = {
    "model": "openai/gpt-3.5-turbo",
    "messages": [{"role": "user", "content": "hi"}]
}
resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data)
print(f"Status: {resp.status_code}")
print(f"Response: {resp.text}")
