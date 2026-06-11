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

print(f"Testing model: {model_id}")
resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data)
print(f"Status: {resp.status_code}")
if resp.status_code == 200:
    res = resp.json()
    print("Success! JSON structure:")
    # Print keys but not full base64
    msg = res['choices'][0]['message']
    print("Msg keys:", msg.keys())
    content = msg['content']
    print("Content type:", type(content))
    if isinstance(content, list):
        for i, part in enumerate(content):
            print(f"Part {i} keys:", part.keys() if isinstance(part, dict) else type(part))
            if isinstance(part, dict) and part.get('type') == 'image_url':
                url = part['image_url']['url']
                print(f"Part {i} image URL start:", url[:50])
    else:
        print("Content preview:", str(content)[:200])
else:
    print(f"Error: {resp.text}")
