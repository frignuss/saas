import os
import requests
import json
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("OPENROUTER_API_KEY")
headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
data = {
    "model": "google/gemini-2.5-flash-image-preview",
    "messages": [
        {"role": "user", "content": [{"type": "text", "text": "A simple red apple"}]}
    ]
}
resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data)
if resp.status_code == 200:
    print(resp.text)
else:
    print(f"ERROR: {resp.status_code} {resp.text}")
