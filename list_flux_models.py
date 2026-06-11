import os
import requests
from dotenv import load_dotenv

load_dotenv()

resp = requests.get("https://openrouter.ai/api/v1/models")
models = resp.json().get('data', [])
search_results = [m['id'] for m in models if 'black-forest' in m['id'].lower() or 'schnell' in m['id'].lower()]
print("Matching models found on OpenRouter:")
for m in search_results:
    print(m)
