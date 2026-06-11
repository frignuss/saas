import os
import requests
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("OPENROUTER_API_KEY")

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json",
}

candidates = [
    "google/gemini-pro-1.5", # Just to check connectivity
    "black-forest-labs/flux-schnell",
    "black-forest-labs/flux-1-schnell",
    "black-forest-labs/flux-pro",
    "google/imagen-3",
    "openai/dall-e-3"
]

for model in candidates:
    data = {
        "model": model,
        "messages": [{"role": "user", "content": [{"type": "text", "text": "A simple red apple"}]}],
        "max_tokens": 10
    }
    try:
        resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data)
        if resp.status_code == 200:
            print(f"FOUND WORKING MODEL: {model}")
            break
        else:
            print(f"Model {model} failed: {resp.status_code}")
    except:
        pass
