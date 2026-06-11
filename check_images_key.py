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

model_id = "google/gemini-2.5-flash-image"

data = {
    "model": model_id,
    "messages": [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "A majestic cinematic view of a star birth in a nebula, 8k resolution."}
            ]
        }
    ]
}

resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data)
if resp.status_code == 200:
    res = resp.json()
    msg = res['choices'][0]['message']
    images = msg.get('images', [])
    print(f"Number of images: {len(images)}")
    if images:
        print(f"First image type: {type(images[0])}")
        if isinstance(images[0], str): # Base64?
            print(f"First image start: {images[0][:100]}")
        elif isinstance(images[0], dict):
            print(f"First image keys: {images[0].keys()}")
