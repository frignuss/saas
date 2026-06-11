import os
import requests
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("OPENROUTER_API_KEY")

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json",
}

data = {
    "model": "black-forest-labs/flux.1-schnell", # Trying with a dot
    "messages": [
        {"role": "user", "content": "A simple red apple"}
    ]
}

print("Testing Flux.1-schnell on OpenRouter chat/completions...")
resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data)
print(f"Status: {resp.status_code}")
print(f"Response: {resp.text}")
