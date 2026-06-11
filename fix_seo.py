
import os
import requests
from dotenv import load_dotenv

load_dotenv()

def fix_seo():
    OUTPUT_FOLDER = "output"
    api_key = os.getenv("OPENROUTER_API_KEY")
    
    script_path = os.path.join(OUTPUT_FOLDER, "script.txt")
    if not os.path.exists(script_path):
        print("HATA: script.txt bulunamadı!")
        return

    with open(script_path, "r", encoding="utf-8") as f:
        script_content = f.read()

    print("SEO bilgileri üretiliyor, lütfen bekleyin...")
    
    script_preview = script_content[:2000]
    prompt = f"Topic: 'Sleep Science'. Based on this script: '{script_preview}', generate 3 high-CTR YouTube Titles, a long Description, and Keywords. Return in English."

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    data = {
        "model": "openai/gpt-4o-mini",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 2000
    }
    
    resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data)
    seo_data = resp.json()['choices'][0]['message']['content']
    
    with open(os.path.join(OUTPUT_FOLDER, "seo.txt"), "w", encoding="utf-8") as f:
        f.write(seo_data)
        
    print("\n✅ BAŞARILI! SEO bilgileri üretildi ve 'output/seo.txt' olarak kaydedildi.")
    print("\n--- İŞTE SEO BİLGİLERİN ---\n")
    print(seo_data)

if __name__ == "__main__":
    fix_seo()
