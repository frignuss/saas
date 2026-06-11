import os
import requests
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("OPENROUTER_API_KEY")

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json",
}

# According to OpenRouter, for text-to-image we use chat/completions
# and specify the image model.
data = {
    "model": "black-forest-labs/flux-schnell", 
    "messages": [
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": "A cinematic shot of a dark galaxy with purple nebulae, ultra detailed, 4k"
                }
            ]
        }
    ]
}

print("Sending request to OpenRouter Chat API (for Flux)...")
try:
    resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data)
    print(f"Status Code: {resp.status_code}")
    print(f"Response Body: {resp.text}")
except Exception as e:
    print(f"Error: {e}")
