import os
import requests
import json
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("OPENROUTER_API_KEY")
headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json",
    "HTTP-Referer": "http://localhost:5000",
    "X-Title": "VideoAI"
}

candidates = [
    "black-forest-labs/flux-schnell",
    "black-forest-labs/flux-pro",
    "stabilityai/sdxl",
    "openai/dall-e-3"
]

for model in candidates:
    print(f"Testing model: {model}")
    data = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "A high resolution cinematic image of a peaceful galaxy."}
                ]
            }
        ]
    }
    try:
        resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data, timeout=30)
        print(f"Status: {resp.status_code}")
        if resp.status_code == 200:
            print("SUCCESS!")
            # Save a bit of the response to see format
            with open(f"test_result_{model.replace('/', '_')}.json", "w") as f:
                json.dump(resp.json(), f)
        else:
            print(f"Error: {resp.text}")
    except Exception as e:
        print(f"Exception: {e}")
