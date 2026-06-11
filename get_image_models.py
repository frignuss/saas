import requests
import json
import os
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("OPENROUTER_API_KEY")

resp = requests.get("https://openrouter.ai/api/v1/models")
if resp.status_code == 200:
    models = resp.json()["data"]
    image_models = []
    for m in models:
        # Check if it supports image generation (sometimes in modalities or descriptions)
        if "image" in m.get("id", "").lower() or "flux" in m.get("id", "").lower() or "dall-e" in m.get("id", "").lower():
            image_models.append(m["id"])
    print(json.dumps(image_models, indent=2))
else:
    print(f"Error: {resp.status_code}")
