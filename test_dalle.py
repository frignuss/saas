import os
import requests
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("OPENROUTER_API_KEY")

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json",
}

# Try the standard OpenAI images endpoint
data = {
    "model": "openai/dall-e-3",
    "prompt": "A simple red apple",
    "n": 1,
    "size": "1024x1024"
}

print("Testing DALL-E 3 on OpenRouter images/generations...")
resp = requests.post("https://openrouter.ai/api/v1/images/generations", headers=headers, json=data)
print(f"Status: {resp.status_code}")
print(f"Response: {resp.text}")
