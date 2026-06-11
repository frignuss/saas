import os
import requests
import json
import subprocess
import time
import math
import random
from flask import Flask, render_template, request, jsonify, Response, send_from_directory
from dotenv import load_dotenv
from openai import OpenAI
import imageio_ffmpeg
import asyncio
import edge_tts
import re
from PIL import Image, ImageDraw, ImageFont
import textwrap
from concurrent.futures import ThreadPoolExecutor, as_completed
import multiprocessing
import hashlib
import shutil

# Load environment variables with explicit path
env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
load_dotenv(env_path, override=True)

app = Flask(__name__)

# Configuration
OUTPUT_FOLDER = os.path.join(os.getcwd(), 'output')
TEMP_FOLDER = os.path.join(os.getcwd(), 'temp')
LIBRARY_FOLDER = os.path.join(os.getcwd(), 'library') # Permanent cache for costs
os.makedirs(OUTPUT_FOLDER, exist_ok=True)
os.makedirs(TEMP_FOLDER, exist_ok=True)
os.makedirs(LIBRARY_FOLDER, exist_ok=True)

# Get FFmpeg binary path automatically
FFMPEG_PATH = imageio_ffmpeg.get_ffmpeg_exe()

def check_nvenc():
    """Checks if NVIDIA NVENC is available for FFmpeg."""
    try:
        result = subprocess.run([FFMPEG_PATH, '-encoders'], capture_output=True, text=True)
        return 'h264_nvenc' in result.stdout
    except:
        return False

HAS_NVENC = check_nvenc()
CPU_COUNT = multiprocessing.cpu_count()
print(f"DEBUG: Turbo Mode Aktif! GPU Hızlandırma: {'VAR (NVENC)' if HAS_NVENC else 'YOK (CPU)'}")
print(f"DEBUG: Paralel İşlem Kapasitesi: {CPU_COUNT} Çekirdek")

def cleanup_temp_folder(keep_last_hours=1):
    """Deletes old files in temp folder to free up space."""
    now = time.time()
    count = 0
    try:
        if os.path.exists(TEMP_FOLDER):
            for f in os.listdir(TEMP_FOLDER):
                f_path = os.path.join(TEMP_FOLDER, f)
                # If file is older than keep_last_hours
                if os.path.getmtime(f_path) < now - (keep_last_hours * 3600):
                    if os.path.isfile(f_path):
                        os.remove(f_path)
                        count += 1
                    elif os.path.isdir(f_path):
                        shutil.rmtree(f_path)
                        count += 1
        if count > 0:
            print(f"DEBUG: {count} eski geçici dosya temizlendi.")
    except Exception as e:
        print(f"DEBUG: Temizlik hatası: {e}")

def get_openai_client():
    return OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def stream_log(msg, type="info"):
    """Event Stream format for logs"""
    prefix = ""
    if type == "error": prefix = "HATA: "
    elif type == "success": prefix = "BAŞARILI: "
    return f"data: {json.dumps({'message': prefix + msg})}\n\n"

# --- 1. METİN ÜRETİMİ (OpenRouter) ---
def generate_text(title, duration_minutes=30, language="tr", mode="general"):
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key: raise Exception("OpenRouter API Key eksik!")
    
    # Calculate approximate total word count
    target_words = duration_minutes * 130
    
    # If duration is short (under 15 mins), do it in one shot
    if duration_minutes <= 15:
        return single_shot_generate(title, target_words, language, api_key, mode=mode)
    else:
        # For long durations (like 2 hours), do it in chunks (multi-step)
        return multi_step_generate(title, duration_minutes, target_words, language, api_key, mode=mode)

def single_shot_generate(title, target_words, language, api_key, mode="general"):
    # This is the existing logic for shorter videos
    if mode == "book":
        if language == "en":
            prompt = f"Topic: Summarize the book '{title}'. Provide a deep, calming narration that explains the core concepts and life lessons. Target: {target_words} words. No excitement. English only."
        else:
            prompt = f"Konu: '{title}' kitabının özeti. Kitabın ana fikirlerini ve hayat derslerini anlatan, sakin bir anlatım metni yaz. Hedef: {target_words} kelime. Çok huzurlu bir ton kullan. SADECE Türkçe yaz."
    elif mode == "peace":
        if language == "en":
            prompt = f"Topic: '{title}'. Create a guided meditation/peaceful narration. Focus on breathing and mental clarity. Target: {target_words} words. Very slow pace. English only."
        else:
            prompt = f"Konu: '{title}'. Rehberli bir meditasyon/huzur anlatımı yaz. Nefes alışverişine ve zihinsel ferahlığa odaklan. Hedef: {target_words} kelime. Çok yavaş bir tempo kullan. SADECE Türkçe yaz."
    else:
        if language == "en":
            prompt = f"Topic: '{title}'. Write a calming, scientifically-based narration for sleep. Target: {target_words} words. Use numbered points. Add [PAUSE] tags. Stay monotone and peaceful. Write ONLY in English."
        else:
            prompt = f"Konu: '{title}'. Uyku için bilimsel temelli, sakin bir anlatım metni yaz. Hedef: {target_words} kelime. Numaralı maddeler kullan. [PAUSE] etiketleri ekle. Monoton ve huzurlu ol. SADECE Türkçe yaz."

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    data = {
        "model": "openai/gpt-4o-mini",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 16000
    }
    response = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data)
    if response.status_code != 200: raise Exception(f"OpenRouter Error: {response.text}")
    return response.json()['choices'][0]['message']['content']

def multi_step_generate(title, duration_minutes, total_target_words, language, api_key, mode="general"):
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    
    # Step 1: Generate an Outline (More segments for stability)
    num_sections = max(5, duration_minutes // 5) # 1 section per 5 mins approx
    if language == "en":
        outline_prompt = f"Topic: '{title}'. Generate a very detailed outline with exactly {num_sections} numbered chapter titles for a {duration_minutes} minute sleep narration. Return ONLY the titles. No intro text."
    else:
        outline_prompt = f"Konu: '{title}'. {duration_minutes} dakikalık bir uyku anlatımı için tam {num_sections} tane numaralı bölüm başlığı (outline) oluştur. SADECE başlıkları yaz. Giriş yazısı olmasın."

    data = {
        "model": "openai/gpt-4o-mini",
        "messages": [{"role": "user", "content": outline_prompt}],
        "max_tokens": 1000
    }
    resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data)
    outline = resp.json()['choices'][0]['message']['content']
    sections = [s.strip() for s in outline.split('\n') if s.strip() and (s[0].isdigit() or s[1].isdigit())]
    
    full_script = []
    words_per_section = total_target_words // len(sections) if sections else total_target_words
    
    # Step 2: Expand each section
    for i, section in enumerate(sections):
        print(f"Generating section {i+1}/{len(sections)}: {section}")
        if mode == "book":
            if language == "en":
                expand_prompt = f"Expand the summary of the book '{title}', section '{section}'. Focus on detailed insights. TARGET: {words_per_section} words. Calm tone."
            else:
                expand_prompt = f"'{title}' kitabının '{section}' bölümünü detaylandır. Kitabın derinliklerine in. HEDEF: {words_per_section} kelime. Sakin bir ton kullan."
        elif mode == "peace":
            if language == "en":
                expand_prompt = f"Write a session for meditation on '{title}', section '{section}'. Focus on relaxation and atmosphere. TARGET: {words_per_section} words. Extremely slow."
            else:
                expand_prompt = f"'{title}' meditasyonunun '{section}' kısmını yaz. Rahatlamaya ve atmosfere odaklan. HEDEF: {words_per_section} kelime. Çok yavaş."
        else:
            if language == "en":
                expand_prompt = f"You are a sleep expert. Expand the following chapter into a 5-minute deep-sleep narration: '{section}'. Context topic: '{title}'. TARGET WORD COUNT FOR THIS SECTION: {words_per_section} words. IMPORTANT: Be very verbose, descriptive, and repetitive if necessary to reach {words_per_section} words. Stay extremely slow, scientific, and calm. Use [PAUSE] between sentences. English only."
            else:
                expand_prompt = f"Sen bir uyku uzmanısın. Şu bölümü 5 dakika sürecek şekilde derin uyku anlatımına dönüştür: '{section}'. Ana konu: '{title}'. BU BÖLÜM İÇİN HEDEF KELİME: {words_per_section}. ÖNEMLİ: Hedefe ulaşmak için çok detaylı anlat, betimleme yap, gerekirse tekrara düş ama {words_per_section} kelimeyi bul. Çok yavaş, bilimsel ve sakin kal. Cümleler arasına [PAUSE] koy. SADECE Türkçe yaz."
        
        data = {
            "model": "openai/gpt-4o-mini",
            "messages": [{"role": "user", "content": expand_prompt}],
            "max_tokens": 4000
        }
        try:
            resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data)
            section_text = resp.json()['choices'][0]['message']['content']
            full_script.append(f"\n\n--- {section} ---\n\n{section_text}")
        except:
            continue # Skip section on error but keep going

    return "\n".join(full_script)

def generate_seo_metadata(title, script_content, language="tr"):
    api_key = os.getenv("OPENROUTER_API_KEY")
    # We take a preview of the script to save tokens but get enough context
    script_preview = script_content[:2000]
    
    if language == "en":
        prompt = f"Topic: '{title}'. Based on this script preview: '{script_preview}', generate YouTube SEO Metadata. IMPORTANT: All titles MUST start with the phrase 'listen while sleeping'. Return exactly in this format:\n\nTITLES (Choose one):\n1. listen while sleeping: [Title]\n2. listen while sleeping: [Title]\n3. listen while sleeping: [Title]\n\nDESCRIPTION:\n[Detailed keyword-rich description]\n\nTAGS:\n[Comma separated tags]"
    else:
        prompt = f"Konu: '{title}'. Bu senaryo özetine dayanarak YouTube SEO Bilgileri oluştur: '{script_preview}'. ÖNEMLİ: Tüm başlıklar 'uyurken dinlemelik' ifadesi ile BAŞLAMALIDIR. Şu formatta dön:\n\nBAŞLIKLAR (Birini seç):\n1. uyurken dinlemelik: [Başlık]\n2. uyurken dinlemelik: [Başlık]\n3. uyurken dinlemelik: [Başlık]\n\nAÇIKLAMA:\n[Anahtar kelime odaklı detaylı açıklama]\n\nETİKETLER:\n[Virgülle ayrılmış etiketler]"

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    data = {
        "model": "openai/gpt-4o-mini",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 2000
    }
    try:
        resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data)
        return resp.json()['choices'][0]['message']['content']
    except:
        return "SEO bilgileri üretilemedi."

def translate_srt(srt_file_path, target_lang):
    """Translates an SRT file using GPT-4o-mini while preserving timestamps."""
    if not os.path.exists(srt_file_path): return
    
    api_key = os.getenv("OPENROUTER_API_KEY")
    with open(srt_file_path, "r", encoding="utf-8") as f:
        srt_content = f.read()
        
    if not srt_content.strip(): return

    lang_names = {
        "en": "English",
        "tr": "Turkish",
        "ar": "Arabic"
    }
    lang_name = lang_names.get(target_lang, "English")
    
    prompt = f"Translate the following SRT file content into {lang_name}. Keep the timestamps (00:00:00,000 --> 00:00:00,000) and indices EXACTLY the same. Only translate the text. If the target is Arabic, ensure it is in natural phrasing. Return ONLY the translated SRT content.\n\n{srt_content}"

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    data = {
        "model": "openai/gpt-4o-mini",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 16000
    }
    try:
        resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data)
        translated_srt = resp.json()['choices'][0]['message']['content']
        with open(srt_file_path, "w", encoding="utf-8") as f:
            f.write(translated_srt)
        return True
    except:
        return False
    

# --- 2. SESLENDİRME ---

# Edge TTS Voices Map
EDGE_VOICES = {
    'ahmet': 'tr-TR-AhmetNeural',
    'emel': 'tr-TR-EmelNeural', 
    'christopher': 'en-US-ChristopherNeural',
    'jenny': 'en-US-JennyNeural',
    'guy': 'en-US-GuyNeural'
}

async def generate_audio_edge_async(text, voice, output_file, speed_str="+0%"):
    communicate = edge_tts.Communicate(text, voice, rate=speed_str)
    
    raw_boundaries = []
    with open(output_file, "wb") as file:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                file.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                raw_boundaries.append({
                    "start": chunk["offset"] / 10000000.0,
                    "duration": chunk["duration"] / 10000000.0,
                    "text": chunk["text"]
                })
    
    # Combine words into chunks of 3-5 words for better readability
    # and to avoid "start == end" issues.
    srt_output = ""
    chunk_size = 5
    for i in range(0, len(raw_boundaries), chunk_size):
        slice = raw_boundaries[i:i + chunk_size]
        start_time = format_srt_time(slice[0]["start"])
        # End time is the start of the last word in slice + its duration
        last_word = slice[-1]
        end_val = last_word["start"] + max(0.3, last_word["duration"])
        end_time = format_srt_time(end_val)
        
        chunk_text = " ".join([w["text"] for w in slice])
        srt_output += f"{(i // chunk_size) + 1}\n{start_time} --> {end_time}\n{chunk_text}\n\n"
        
    return srt_output.strip()

def generate_audio_edge_segment(text, index, voice="ahmet", speed=1.0):
    """Generates audio using Edge TTS (Free)"""
    voice_key = EDGE_VOICES.get(voice, 'tr-TR-AhmetNeural') # Default to Ahmet if not found or direct key used
    
    # Calculate speed string (e.g., "+0%", "-10%")
    # speed 1.0 -> +0%
    # speed 0.9 -> -10%
    # speed 1.1 -> +10%
    percent = int((speed - 1.0) * 100)
    sign = "+" if percent >= 0 else ""
    speed_str = f"{sign}{percent}%"
    
    filename = os.path.join(TEMP_FOLDER, f"audio_part_{index}.mp3")
    
    # Run async function in sync context and get SRT
    srt_content = asyncio.run(generate_audio_edge_async(text, voice_key, filename, speed_str))
    return filename, srt_content

def generate_audio_segment(client, text, index, voice="onyx", speed=1.0):
    """Generates audio using OpenAI TTS (Paid)"""
    response = client.audio.speech.create(
        model="tts-1",
        voice=voice, 
        input=text,
        speed=speed
    )
    filename = os.path.join(TEMP_FOLDER, f"audio_part_{index}.mp3")
    response.stream_to_file(filename)
    return filename

def generate_fake_srt(text, start_offset_ms, duration_ms, start_index):
    """Generates estimated SRT for OpenAI (since it doesn't provide timings)"""
    words = text.split()
    if not words: return "", 0
    
    # Approx 15 words per subtitle block
    chunk_size = 8
    chunks = [words[i:i + chunk_size] for i in range(0, len(words), chunk_size)]
    
    ms_per_chunk = duration_ms / len(chunks)
    srt_lines = []
    
    for i, chunk in enumerate(chunks):
        s_ms = start_offset_ms + (i * ms_per_chunk)
        e_ms = s_ms + ms_per_chunk
        
        start_t = format_srt_time(s_ms / 1000.0)
        end_t = format_srt_time(e_ms / 1000.0)
        
        srt_lines.append(f"{start_index + i}")
        srt_lines.append(f"{start_t} --> {end_t}")
        srt_lines.append(" ".join(chunk))
        srt_lines.append("")
        
    return "\n".join(srt_lines), len(chunks)

def format_srt_time(total_seconds):
    """Formats seconds into SRT time string (HH:MM:SS,ms)"""
    h = int(total_seconds // 3600)
    m = int((total_seconds % 3600) // 60)
    s = int(total_seconds % 60)
    ms = int((total_seconds * 1000) % 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def parse_srt_time(t_str):
    """Parses SRT time string (HH:MM:SS,ms) into seconds"""
    try:
        h, m, s_ms = t_str.split(':')
        s, ms = s_ms.split(',')
        return int(h)*3600 + int(m)*60 + int(s) + int(ms)/1000.0
    except: return 0

def offset_and_reindex_srt(srt_content, offset_ms, start_index):
    """Offsets SRT timestamps and re-indexes entries."""
    if not srt_content.strip(): return "", 0
    
    offset_seconds = offset_ms / 1000.0
    final_blocks = []
    current_index = start_index
    
    # Split by any number of blank lines
    raw_blocks = [b.strip() for b in srt_content.split('\n\n') if b.strip()]
    for block in raw_blocks:
        lines = block.split('\n')
        if len(lines) < 2: continue
        
        # Line 1 should be timestamp
        if '-->' not in lines[1]: continue
        
        try:
            start_t_str, end_t_str = lines[1].split(' --> ')
            start_s = parse_srt_time(start_t_str) + offset_seconds
            end_s = parse_srt_time(end_t_str) + offset_seconds
            
            new_block = f"{current_index}\n{format_srt_time(start_s)} --> {format_srt_time(end_s)}\n"
            new_block += "\n".join(lines[2:])
            final_blocks.append(new_block)
            current_index += 1
        except: continue
            
    return "\n\n".join(final_blocks), (current_index - start_index)


def generate_full_audio(text, voice="onyx", speed=1.0, provider="openai"):
    client = get_openai_client() if provider == "openai" else None
    clean_text = text.replace("**", "").replace("#", "")
    # Robust splitting: sentences and paragraphs
    segments = [s.strip() for s in clean_text.split('\n') if len(s.strip()) > 5]
    
    audio_files = []
    full_srt_blocks = []
    current_time_ms = 0
    srt_entry_index = 1
    
    for i, segment in enumerate(segments):
        if "[PAUSE]" in segment: segment = segment.replace("[PAUSE]", "")
        if len(segment) > 4000: segment = segment[:4000]
             
        p_file = None
        segment_srt = None

        if provider == "edge":
            p_file, segment_srt = generate_audio_edge_segment(segment, i, voice=voice, speed=speed)
        else:
            p_file = generate_audio_segment(client, segment, i, voice, speed)
            
        audio_files.append(p_file)
        
        # Duration calculation
        dur_s = get_duration(p_file)
        if dur_s == 0:
            # Fallback estimation if ffmpeg fails to report duration immediately
            dur_s = len(segment) / 15.0 # Very rough estimate: 15 chars/sec
        
        # Subtitles logic
        if provider == "edge" and segment_srt:
            offset_srt, count = offset_and_reindex_srt(segment_srt, current_time_ms, srt_entry_index)
            if offset_srt:
                full_srt_blocks.append(offset_srt)
                srt_entry_index += count
        elif provider == "openai":
            # Generate estimated SRT for OpenAI
            fake_srt, count = generate_fake_srt(segment, current_time_ms, dur_s * 1000, srt_entry_index)
            if fake_srt:
                full_srt_blocks.append(fake_srt)
                srt_entry_index += count

        current_time_ms += (dur_s * 1000)

        # Silence (2s) - Generate once and reuse if possible for stability
        silence_file = os.path.join(TEMP_FOLDER, "global_silence.mp3")
        if not os.path.exists(silence_file):
            subprocess.run([
                FFMPEG_PATH, '-y', '-f', 'lavfi', '-i', 'anullsrc=r=24000:cl=mono', '-t', '2', silence_file
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        audio_files.append(silence_file)
        current_time_ms += 2000

    # Merge audio files
    list_path = os.path.join(TEMP_FOLDER, "audio_list.txt")
    with open(list_path, 'w') as f:
        for audio in audio_files: f.write(f"file '{audio.replace(os.sep, '/')}'\n")
            
    final_audio_path = os.path.join(TEMP_FOLDER, "full_audio.mp3")
    # Using a slightly safer concat approach if formats vary, but stay with copy for speed first
    subprocess.run([FFMPEG_PATH, '-y', '-f', 'concat', '-safe', '0', '-i', list_path, '-c:a', 'libmp3lame', '-q:a', '4', final_audio_path], check=True)
    
    # Save Subtitles
    srt_path = os.path.join(TEMP_FOLDER, f"subtitles_{int(time.time())}.srt")
    with open(srt_path, "w", encoding="utf-8") as f:
        f.write("\n\n".join(full_srt_blocks))
    
    return final_audio_path, srt_path

def generate_ambient_audio(duration_minutes, loop_type):
    """Generates a stable meditation ambient sound using a single optimized noise profile."""
    output_path = os.path.join(TEMP_FOLDER, "full_audio.mp3")
    duration_sec = duration_minutes * 60
    
    # Selection of base sound profile
    profiles = {
        "spiral": "anoisesrc=color=brown:amplitude=0.04", 
        "galaxy": "anoisesrc=color=pink:amplitude=0.03",  
        "rain": "anoisesrc=color=white:amplitude=0.02",   
        "waves": "anoisesrc=color=brown:amplitude=0.05",  
        "zen": "anoisesrc=color=pink:amplitude=0.02"      
    }
    profile = profiles.get(loop_type, profiles["spiral"])
    
    # Ultra-stable command: Single input, no complex filters that cause crashes
    cmd = [
        FFMPEG_PATH, '-y',
        '-f', 'lavfi', '-i', profile,
        '-t', str(duration_sec),
        '-c:a', 'libmp3lame', '-b:a', '128k',
        output_path
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return output_path, None 

def generate_image_prompt(segment_text, visual_style="cinematic", visual_query=None):
    """Generates a descriptive prompt for Flux model based on text segment and optional global theme."""
    api_key = os.getenv("OPENROUTER_API_KEY")
    theme_context = f"Global Theme: {visual_query}. " if visual_query else ""
    prompt = f"{theme_context}Create a short, cinematic and highly detailed image generation prompt (in English) based on this specific content: '{segment_text}'. Visual Style: {visual_style}. The image should be epic and professional. IMPORTANT: NO TEXT, NO LETTERS, NO WORDS, NO CHARACTERS. Return ONLY the prompt text."
    
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    data = {
        "model": "openai/gpt-4o-mini",
        "messages": [{"role": "user", "content": prompt}]
    }
    try:
        resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data, timeout=60)
        return resp.json()['choices'][0]['message']['content']
    except Exception as e:
        print(f"UYARI: Prompt üretimi hatası ({str(e)}), metin doğrudan kullanılacak.")
        return segment_text

def generate_flux_image(prompt, index):
    """Generates an image using AI on OpenRouter."""
    api_key = os.getenv("OPENROUTER_API_KEY")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost:5000",
        "X-Title": "VideoAI"
    }
    
    # We use Gemini 2.5 Flash Image as it's confirmed to generate images via chat completions.
    model_id = "google/gemini-2.5-flash-image"
    
    data = {
        "model": model_id,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt}
                ]
            }
        ]
    }
    
    try:
        print(f"DEBUG: AI Görsel isteği gönderiliyor ({model_id} - Sahne {index})...")
        resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data, timeout=180)
        
        if resp.status_code != 200:
            print(f"HATA: API Hatası ({resp.status_code}): {resp.text}")
            return None
        
        result_json = resp.json()
        choices = result_json.get('choices', [])
        if not choices:
            print(f"HATA: API yanıtında 'choices' bulunamadı.")
            return None
            
        message = choices[0].get('message', {})
        
        # New OpenRouter format: 'images' key at message level
        image_data = None
        images_list = message.get('images', [])
        if images_list and isinstance(images_list, list):
            first_img = images_list[0]
            if isinstance(first_img, dict):
                image_data = first_img.get('image_url', {}).get('url')
            elif isinstance(first_img, str):
                image_data = first_img

        # Fallback to old multimodal 'content' list format
        if not image_data:
            content = message.get('content', [])
            if isinstance(content, list):
                for part in content:
                    if isinstance(part, dict):
                        if part.get('type') == 'image_url':
                            image_data = part.get('image_url', {}).get('url')
                        elif part.get('type') == 'image':
                            image_data = part.get('image', {}).get('data') or part.get('image', {}).get('url')
            elif isinstance(content, str) and content.startswith("http"):
                image_data = content
                
        if not image_data:
            print(f"HATA: Görsel verisi bulunamadı. Tam yanıt: {result_json}")
            return None
            
        save_path = os.path.join(TEMP_FOLDER, f"ai_img_{index}.png")
        
        if image_data.startswith("http"):
            # Download from URL
            img_resp = requests.get(image_data, timeout=60)
            with open(save_path, "wb") as f:
                f.write(img_resp.content)
        elif "base64," in image_data:
            # Decode Base64 Data URI
            import base64
            header, base64_str = image_data.split("base64,")
            with open(save_path, "wb") as f:
                f.write(base64.b64decode(base64_str))
        else:
            # Raw Base64 or unknown format
            import base64
            try:
                with open(save_path, "wb") as f:
                    f.write(base64.b64decode(image_data))
            except:
                print(f"HATA: Bilinmeyen görsel formatı.")
                return None
                
        print(f"DEBUG: Görsel başarıyla kaydedildi: {save_path}")
        return save_path
    except Exception as e:
        print(f"KRİTİK HATA (AI Image {index}): {str(e)}")
        return None

def create_video_from_image(image_path, duration, output_path):
    """Converts a static image into a video clip with a subtle Ken Burns zoom effect."""
    # duration is in seconds
    # zoompan filter: z is zoom level, d is frames
    # 30 fps * duration = total frames
    total_frames = int(duration * 30)
    
    codec = 'h264_nvenc' if HAS_NVENC else 'libx264'
    preset = 'p1' if HAS_NVENC else 'ultrafast'
    
    cmd = [
        FFMPEG_PATH, '-y',
        '-loop', '1',
        '-i', image_path,
        '-t', str(duration),
        '-vf', "scale=w=1920:h=1080:force_original_aspect_ratio=increase,crop=1920:1080,format=yuv420p",
        '-c:v', codec,
        '-preset', preset,
        '-r', '30',
        output_path
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return output_path

def process_single_ai_segment(i, seg, visual_style, visual_query=None):
    """Worker function for parallel AI visual generation with Global Library support."""
    try:
        # --- PHASE 1: CANONICAL HASHING (Cross-Language Support) ---
        # We generate a short, language-independent visual key for hashing.
        # This ensures Turkish "Mavi gökyüzü" and English "Blue sky" map to the same visual.
        api_key = os.getenv("OPENROUTER_API_KEY")
        key_prompt = f"Summarize the visual concept of this text into EXACTLY 5 English words for a search query. Text: '{seg}'. Visual Style: {visual_style}. Return ONLY the 5 words."
        
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        key_data = {
            "model": "openai/gpt-4o-mini",
            "messages": [{"role": "user", "content": key_prompt}]
        }
        
        try:
            key_resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=key_data, timeout=30)
            visual_key = key_resp.json()['choices'][0]['message']['content'].strip().lower()
            # Clean up potential punctuation
            visual_key = "".join([c for c in visual_key if c.isalnum() or c == ' '])
        except:
            visual_key = seg[:50].lower() # Fallback

        # Use visual_key + style + global query for hashing
        hash_input = f"{visual_key}|{visual_style}|{visual_query or ''}"
        prompt_hash = hashlib.md5(hash_input.encode('utf-8')).hexdigest()
        
        library_path = os.path.join(LIBRARY_FOLDER, f"{prompt_hash}.mp4")
        temp_clip_path = os.path.join(TEMP_FOLDER, f"ai_clip_{i}.mp4")
        
        if os.path.exists(library_path):
            print(f"DEBUG: Kütüphane eşleşmesi bulundu! (Dil bağımsız eşleşme: {visual_key}) -> {prompt_hash}")
            shutil.copy2(library_path, temp_clip_path)
            return temp_clip_path
            
        # --- PHASE 2: DETAILED GENERATION ---
        prompt = generate_image_prompt(seg, visual_style, visual_query)
        img_path = generate_flux_image(prompt, i)
        if img_path:
            create_video_from_image(img_path, 10, temp_clip_path)
            
            # Save to Library
            try: shutil.copy2(temp_clip_path, library_path)
            except: pass
            
            return temp_clip_path
    except Exception as e:
        print(f"HATA: Segment {i} işlenemedi: {e}")
    return None

def process_ai_visuals(text_content, visual_style="cinematic", visual_query=None):
    """Orchestrates AI image generation in PARALLEL. Returns clip_paths."""
    raw_segments = re.split(r'[.!?\n]', text_content)
    segments = [s.strip() for s in raw_segments if len(s.strip()) > 25]
    if not segments:
        segments = [text_content[:200]]
    
    segments = segments[:15] # Limit segments
    results = [None] * len(segments)
    
    yield f"Turbo Mode: {len(segments)} görsel paralel olarak üretiliyor..."
    
    with ThreadPoolExecutor(max_workers=min(len(segments), 4)) as executor:
        future_to_index = {executor.submit(process_single_ai_segment, i, seg, visual_style, visual_query): i for i, seg in enumerate(segments)}
        
        completed_count = 0
        for future in as_completed(future_to_index):
            idx = future_to_index[future]
            res = future.result()
            results[idx] = res
            completed_count += 1
            yield f"AI Görsel Hazırlandı: {completed_count}/{len(segments)}..."
            
    video_clips = [r for r in results if r is not None]
    return video_clips

def generate_pexels_queries(title, visual_style="cinematic"):
    """Uses LLM to generate 5 relevant Pexels search terms (in English)."""
    api_key = os.getenv("OPENROUTER_API_KEY")
    prompt = f"Topic: '{title}'. Visual Style: {visual_style}. Generate 5 short, descriptive search keywords (in English) to find relevant stock background videos on Pexels. Examples: 'dark starry sky', 'microscopic neurons', 'peaceful forest'. Return ONLY the keywords separated by commas."
    
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    data = {
        "model": "openai/gpt-4o-mini",
        "messages": [{"role": "user", "content": prompt}]
    }
    try:
        resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data, timeout=30)
        terms = resp.json()['choices'][0]['message']['content'].split(',')
        return [t.strip() for t in terms if t.strip()]
    except:
        return [title, visual_style, "abstract nature"]

# --- 3. VIDEO MATERYALİ (Pexels) ---
def fetch_background_videos(query=None, visual_style="cinematic"):
    api_key = os.getenv("PEXELS_API_KEY")
    if not api_key: raise Exception("Pexels API Key eksik!")
    
    downloaded_paths = []
    headers = {"Authorization": api_key}
    
    style_modifiers = {
        "cinematic": "cinematic 4k movie",
        "abstract": "aesthetic fluid",
        "slowmotion": "slow motion peaceful",
        "minimalist": "minimal clean simple",
        "nature": "nature landscape 4k"
    }
    
    modifier = style_modifiers.get(visual_style, "cinematic")
    
    # Smart Query Generation
    if query:
        print(f"DEBUG: Akıllı Pexels araması yapılıyor: {query}")
        ai_queries = generate_pexels_queries(query, visual_style)
        queries = []
        for q in ai_queries:
            queries.append(f"{q} {modifier}")
            queries.append(q)
    else:
        # Default Space Theme with style
        queries = [f"galaxy {modifier}", f"nebula", f"space stars", f"abstract {modifier}"]
    
    # Remove duplicates
    queries = list(dict.fromkeys(queries))
    video_index = 0
    
    for q in queries:
        url = f"https://api.pexels.com/videos/search?query={q}&per_page=3&orientation=landscape&size=medium"
        
        try:
            response = requests.get(url, headers=headers)
            if response.status_code != 200:
                continue
                
            videos = response.json().get('videos', [])
            
            for vid in videos:
                files = vid['video_files']
                files.sort(key=lambda x: x['width'], reverse=True)
                target_file = next((f for f in files if f['width'] == 1920), files[0] if files else None)
                
                if not target_file:
                    continue
                
                video_url = target_file['link']
                save_path = os.path.join(TEMP_FOLDER, f"video_bg_{video_index}.mp4")
                
                if os.path.exists(save_path): os.remove(save_path) # Clean old if exists
                
                try:
                    with requests.get(video_url, stream=True, timeout=30) as r:
                        r.raise_for_status()
                        with open(save_path, 'wb') as f:
                            for chunk in r.iter_content(chunk_size=8192):
                                f.write(chunk)
                    downloaded_paths.append(save_path)
                    video_index += 1
                except:
                    continue
        except:
             continue
    
    # Shuffle for variety
    random.shuffle(downloaded_paths)
    
    # If we couldn't find enough videos for custom query, try fallback to generic nature
    if len(downloaded_paths) < 3 and query:
         return fetch_background_videos(query=None) # Fallback to space default if custom query fails completely
         
    return downloaded_paths

# --- 4. RENDER (FFmpeg) ---
def get_duration(file_path):
    """Robust duration detection using ffmpeg."""
    if not os.path.exists(file_path) or os.path.getsize(file_path) == 0:
        return 0
    cmd = [FFMPEG_PATH, '-i', file_path, '-hide_banner']
    result = subprocess.run(cmd, stderr=subprocess.PIPE, text=True, encoding='utf-8', errors='replace')
    for line in result.stderr.split('\n'):
        if "Duration:" in line:
            try:
                # Format: Duration: 00:01:18.52, start: 0.000000, bitrate: 128 kb/s
                time_str = line.split("Duration:")[1].split(",")[0].strip()
                # Handle cases like "01:23" or "00:00:05.12"
                parts = time_str.split(':')
                if len(parts) == 3:
                    h, m, s = parts
                    return float(h)*3600 + float(m)*60 + float(s)
                elif len(parts) == 2:
                    m, s = parts
                    return float(m)*60 + float(s)
            except:
                continue
    return 0

def normalize_video(input_path, output_path):
    """Normalizes video to 1080p 30fps with Turbo speed."""
    codec = 'h264_nvenc' if HAS_NVENC else 'libx264'
    preset = 'p1' if HAS_NVENC else 'ultrafast'
    
    cmd = [
        FFMPEG_PATH, '-y',
        '-i', input_path,
        '-vf', 'scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1',
        '-c:v', codec,
        '-preset', preset,
        '-r', '30',
        '-an', # Remove audio from background clips to avoid mix issues later
        output_path
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return output_path

def render_final_video(audio_path, video_paths, title, remove_music=False, srt_path=None):
    audio_duration = get_duration(audio_path)
    yield ("log", f"Tespit edilen ses süresi: {int(audio_duration)} saniye.")
    
    if audio_duration < 1:
        # Emergency recovery if duration detection failed but we have a text
        yield ("log", "UYARI: Ses süresi tespit edilemedi, tahmini süre kullanılıyor...")
        audio_duration = 300 # Default to 5 mins if totally lost
    # Normalize all videos in PARALLEL
    normalized_paths = [None] * len(video_paths)
    yield ("log", f"Turbo Mode: {len(video_paths)} klibin normalizasyonu paralel başlatıldı...")
    
    def worker(i, vid):
        norm_path = os.path.join(TEMP_FOLDER, f"norm_{i}.mp4")
        normalize_video(vid, norm_path)
        return i, norm_path

    max_workers = min(CPU_COUNT, 8) if not HAS_NVENC else 4 # Don't overload GPU with too many concurrent encodings
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [executor.submit(worker, i, vid) for i, vid in enumerate(video_paths)]
        for future in as_completed(futures):
            idx, path = future.result()
            normalized_paths[idx] = path
            yield ("log", f"Klip {idx+1}/{len(video_paths)} hazırlandı.")
    
    normalized_paths = [p for p in normalized_paths if p]
    
    # Create the loop list file with normalized videos
    total_video_needed = audio_duration
    current_video_duration = 0
    loop_file_path = os.path.join(TEMP_FOLDER, "video_list.txt")
    
    with open(loop_file_path, 'w') as f:
        while current_video_duration < total_video_needed + 60:  # Add buffer
            for vid in normalized_paths:
                f.write(f"file '{vid.replace(os.sep, '/')}'\n")
                current_video_duration += 10  # Avg video length estimate
                
    # Check for music.mp3
    music_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "music.mp3")
    has_music = os.path.exists(music_path) and not remove_music
    
    if remove_music:
        yield ("log", "MÜZİK KALDIRMA AKTİF: Sadece ses ve altyazı kullanılacak.")
    elif has_music:
        yield ("log", "ARKAPLAN MÜZİĞİ AKTİF: music.mp3 dosyası ekleniyor.")
    else:
        yield ("log", "ARKAPLAN MÜZİĞİ PASİF: music.mp3 dosyası bulunamadı.")

    # Subtitles check - Use passed srt_path or fallback to common temp path
    if srt_path is None:
        srt_path = os.path.join(TEMP_FOLDER, "subtitles.srt")
        
    has_subtitles = os.path.exists(srt_path) and os.path.getsize(srt_path) > 10  # At least 10 bytes
    
    if has_subtitles:
        # Verify SRT content is valid
        try:
            with open(srt_path, 'r', encoding='utf-8') as f:
                srt_content = f.read().strip()
                if not srt_content or '-->' not in srt_content:
                    has_subtitles = False
                    yield ("log", "UYARI: Alt yazı dosyası geçersiz içerik, atlanıyor.")
        except:
            has_subtitles = False
            yield ("log", "UYARI: Alt yazı dosyası okunamadı, atlanıyor.")
    
    # Workaround for Windows FFmpeg path issues: 
    # Copy srt to current directory temporarily for easy access
    local_srt = "temp_render.srt"
    if has_subtitles:
        import shutil
        try:
            shutil.copy2(srt_path, local_srt)
            yield ("log", "ALTYAZI MODU AKTİF: Videoya gömülüyor...")
        except Exception as e:
            has_subtitles = False
            yield ("log", f"UYARI: Alt yazı kopyalanamadı ({str(e)}), atlanıyor.")
    else:
        yield ("log", "ALTYAZI MODU PASİF: Altyazı dosyası bulunamadı veya boş.")

    # Output file
    safe_title = "".join([c for c in title if c.isalnum() or c in (' ', '-', '_')]).strip()
    output_filename = f"{safe_title}_{int(time.time())}.mp4"
    output_path = os.path.join(OUTPUT_FOLDER, output_filename)
    
    # FFmpeg command construction with GPU/Turbo presets
    codec = 'h264_nvenc' if HAS_NVENC else 'libx264'
    preset = 'p1' if HAS_NVENC else 'ultrafast'

    cmd = [FFMPEG_PATH, '-y']
    cmd.extend(['-f', 'concat', '-safe', '0', '-i', loop_file_path])
    cmd.extend(['-i', audio_path])
    
    if has_music:
        cmd.extend(['-stream_loop', '-1', '-i', music_path])
        audio_filter = "[2:a]volume=0.15[bgm];[1:a][bgm]amix=inputs=2:duration=first[aout]"
        
        if has_subtitles:
            video_filter = f"subtitles='{local_srt}':force_style='FontName=Arial,FontSize=24,PrimaryColour=&H00FFFF,OutlineColour=&H000000,BorderStyle=3,Outline=1,Shadow=1'"
            cmd.extend(['-filter_complex', f"{audio_filter};[0:v]{video_filter}[vout]"])
            cmd.extend(['-map', '[vout]', '-map', '[aout]'])
        else:
            cmd.extend(['-filter_complex', audio_filter])
            cmd.extend(['-map', '0:v', '-map', '[aout]'])
    else:
        if has_subtitles:
            video_filter = f"subtitles='{local_srt}':force_style='FontName=Arial,FontSize=24,PrimaryColour=&H00FFFF,OutlineColour=&H000000,BorderStyle=3,Outline=1,Shadow=1'"
            cmd.extend(['-vf', video_filter])
            cmd.extend(['-map', '0:v', '-map', '1:a'])
        else:
            cmd.extend(['-map', '0:v', '-map', '1:a'])

    cmd.extend([
        '-c:v', codec, '-preset', preset, '-crf', '22',
        '-c:a', 'aac', '-shortest', '-progress', 'pipe:1',
        output_path
    ])
    
    process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
    
    total_duration_sec = audio_duration
    if total_duration_sec == 0: total_duration_sec = 1
    
    while True:
        line = process.stdout.readline()
        if not line: break
        line = line.strip()
        if line.startswith("out_time_ms="):
            try:
                micros = int(line.split("=")[1])
                seconds = micros / 1000000.0
                percent = min(99, int((seconds / total_duration_sec) * 100))
                yield ("progress", percent)
            except: pass
        if line == "progress=end": break
            
    process.wait()
    
    # Clean up local srt
    if os.path.exists(local_srt):
        try: os.remove(local_srt)
        except: pass

    if process.returncode != 0:
        error_msg = f"FFmpeg render hatası! (Exit Code: {process.returncode})"
        # 4294967268 is unsigned for -28 (ENOSPC: No space left on device)
        if process.returncode in (4294967268, -28, 28):
            error_msg = "HATA: Disk alanı yetersiz! Lütfen C: sürücüsünde yer açın (En az 5-10 GB önerilir)."
        raise Exception(error_msg)
        
    yield ("result", output_filename)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/output/<filename>')
def serve_output(filename):
    return send_from_directory(OUTPUT_FOLDER, filename)

@app.route('/generate', methods=['POST'])
def generate():
    data = request.json
    video_title = data.get('title')
    print(f"--- YENİ GÖREV ALINDI: {video_title} ---")
    visual_query = data.get('visual_query', '').strip()
    provider = data.get('provider', 'openai')
    voice_choice = data.get('voice', 'onyx')
    voice_speed = float(data.get('speed', 1.0))
    duration_minutes = int(data.get('duration', 30))
    language = data.get('language', 'tr')
    subtitle_lang = data.get('subtitle_lang', 'same')
    visual_style = data.get('visual_style', 'cinematic')
    visual_source = data.get('visual_source', 'pexels')
    use_cache = data.get('use_cache', False)
    remove_music = data.get('remove_music', False)
    video_mode = data.get('video_mode', 'general')
    loop_type = data.get('loop_type', 'spiral')
    
    if not video_title:
        return jsonify({"error": "Başlık gerekli"}), 400

    def generate_process():
        try:
            lang_name = "Türkçe" if language == "tr" else "English"
            yield stream_log(f"İşlem Başlıyor: {video_title} ({lang_name})")
            yield stream_log(f"Ayarlar: Kaynak={visual_source}, Sağlayıcı={provider}, Hız={voice_speed}x, Süre={duration_minutes} dk, Stil={visual_style}")
            
            # Step 0: Cleanup old temp files
            cleanup_temp_folder(keep_last_hours=0.5) # Keep only last 30 mins
            
            full_audio_path = None
            srt_path = None
            should_use_cache = use_cache
            
            if should_use_cache:
                yield stream_log("MOD: ÖNBELLEK KULLANILIYOR. Metin/Ses üretimi atlanıyor...")
                
                # Check for rescued audio/srt
                rescued_audio = os.path.join(OUTPUT_FOLDER, "KURTARILAN_SES.mp3")
                temp_audio = os.path.join(TEMP_FOLDER, "full_audio.mp3")
                temp_srt = os.path.join(TEMP_FOLDER, "subtitles.srt")
                
                if os.path.exists(rescued_audio):
                    full_audio_path = rescued_audio
                    yield stream_log("Önceki kurtarılan ses dosyası bulundu.")
                elif os.path.exists(temp_audio):
                    full_audio_path = temp_audio
                    yield stream_log("Geçici klasördeki ses dosyası bulundu.")
                else:
                    yield stream_log("HATA: Önbellekte ses dosyası bulunamadı! Yeni üretim yapılıyor...")
                    should_use_cache = False
                
                if os.path.exists(temp_srt):
                    srt_path = temp_srt

            if not should_use_cache:
                if visual_query:
                    yield stream_log(f"Görsel Tema: {visual_query}")
                
                # 1. TEXT (Only if not in peace mode)
                if video_mode != "peace":
                    yield stream_log(f"Adım 1/4: Metin üretiliyor ({video_mode} modu, ~{duration_minutes * 130} kelime)...")
                    text_content = generate_text(video_title, duration_minutes=duration_minutes, language=language, mode=video_mode)
                    # Save text for reference
                    with open(os.path.join(OUTPUT_FOLDER, "script.txt"), "w", encoding="utf-8") as f:
                        f.write(text_content)
                    yield stream_log(f"Metin üretildi ({len(text_content.split())} kelime) ve kaydedildi.")
                    
                    # SEO Metadata
                    yield stream_log("YouTube SEO bilgileri üretiliyor...")
                    seo_data = generate_seo_metadata(video_title, text_content, language=language)
                    with open(os.path.join(OUTPUT_FOLDER, "seo.txt"), "w", encoding="utf-8") as f:
                        f.write(seo_data)
                    yield stream_log("SEO bilgileri (Başlık, Açıklama, Etiketler) hazırlandı.")
                    
                    # 2. AUDIO & SRT
                    yield stream_log(f"Adım 2/4: Seslendirme ve Altyazı Zamanlaması yapılıyor...")
                    full_audio_path, srt_path = generate_full_audio(text_content, voice=voice_choice, speed=voice_speed, provider=provider)
                    yield stream_log("Seslendirme tamamlandı.")
                else:
                    # PEACE MODE: Skip narration, generate ambient sound
                    yield stream_log("HUZURLU MOD: Rahatlatıcı ambient ses üretiliyor (Metin/Konuşma atlandı)...")
                    full_audio_path, srt_path = generate_ambient_audio(duration_minutes, loop_type)
                    
                    # Dummy SEO for Peace Mode
                    with open(os.path.join(OUTPUT_FOLDER, "seo.txt"), "w", encoding="utf-8") as f:
                        f.write(f"TITLE: Deep Meditation - {video_title}\nDESC: Relaxing sound session.\nTAGS: meditation, sleep, zen")
                    yield stream_log("Rahatlatıcı ses dosyası oluşturuldu.")
            
            # SUBTITLE LANGUAGE HANDLING
            if subtitle_lang == "none":
                if srt_path and os.path.exists(srt_path):
                    os.remove(srt_path) # Delete to disable
                srt_path = None
                yield stream_log("Altyazılar devre dışı bırakıldı.")
            elif subtitle_lang != "same" and subtitle_lang != language:
                yield stream_log(f"Altyazılar tercüme ediliyor: {language} -> {subtitle_lang}...")
                if translate_srt(srt_path, subtitle_lang):
                    yield stream_log("Altyazı tercümesi tamamlandı.")
                else:
                    yield stream_log("UYARI: Altyazı tercümesi başarısız oldu, orijinal dil kullanılacak.")

            # 3. VIDEO
            video_loops = []
            
            # Check for existing visuals if cache is enabled
            if should_use_cache:
                existing_ai_clips = [os.path.join(TEMP_FOLDER, f) for f in os.listdir(TEMP_FOLDER) if f.startswith("ai_clip_") and f.endswith(".mp4")]
                existing_bg_videos = [os.path.join(TEMP_FOLDER, f) for f in os.listdir(TEMP_FOLDER) if f.startswith("video_bg_") and f.endswith(".mp4")]
                
                if visual_source == "flux" and existing_ai_clips:
                    video_loops = sorted(existing_ai_clips)
                    yield stream_log(f"Önbellekten {len(video_loops)} adet AI görsel klibi geri yüklendi.")
                elif visual_source == "pexels" and existing_bg_videos:
                    video_loops = sorted(existing_bg_videos)
                    yield stream_log(f"Önbellekten {len(video_loops)} adet stok video geri yüklendi.")

            if not video_loops:
                if video_mode == "book":
                    yield stream_log("KİTAP ÖZETİ MODU: Tek bir kapak görseli üretiliyor...")
                    book_prompt = f"Cinematic wide 16:9 full background artistic cover for the book '{video_title}', high detail, no text, epic atmosphere, 4k resolution."
                    img_path = generate_flux_image(book_prompt, 0)
                    if img_path:
                        clip_path = os.path.join(TEMP_FOLDER, "book_cover.mp4")
                        create_video_from_image(img_path, 10, clip_path)
                        video_loops = [clip_path]
                        yield stream_log("Kapak görseli hazır.")
                elif video_mode == "peace":
                    yield stream_log(f"HUZURLU VİDEO MODU: '{loop_type}' döngüsü aranıyor...")
                    # Queries for peaceful loops
                    queries = {
                        "spiral": "hypnotic abstract spiral loop",
                        "galaxy": "slow rotating galaxy space",
                        "rain": "calm rain on window glass",
                        "waves": "top down ocean waves shore loop",
                        "zen": "zen garden relaxing background"
                    }
                    search_query = queries.get(loop_type, "relaxing abstract loop")
                    loops = fetch_background_videos(query=search_query)
                    if loops:
                        video_loops = [loops[0]]
                        yield stream_log(f"Döngü videosu ({loop_type}) bulundu.")
                elif visual_source == "flux":
                    yield stream_log(f"Adım 3/4: AI Görseller üretiliyor (Gemini - Stil: {visual_style})...")
                    # If cache used for audio but no visuals found, we need text_content for prompts
                    if should_use_cache:
                        script_path = os.path.join(OUTPUT_FOLDER, "script.txt")
                        if os.path.exists(script_path):
                            with open(script_path, "r", encoding="utf-8") as f:
                                text_content = f.read()
                        else: text_content = "Epic cinematic scene" # fallback
                    
                    # Generator for AI visuals
                    ai_gen = process_ai_visuals(text_content, visual_style=visual_style, visual_query=visual_query)
                    while True:
                        try:
                            log_msg = next(ai_gen)
                            yield stream_log(log_msg)
                        except StopIteration as e:
                            video_loops = e.value
                            break
                    yield stream_log(f"{len(video_loops)} adet AI görsel hazırlandı ve canlandırıldı.")
                else:
                    yield stream_log(f"Adım 3/4: Stok videolar indiriliyor (Pexels - Stil: {visual_style})...")
                    search_query = visual_query or video_title
                    video_loops = fetch_background_videos(query=search_query, visual_style=visual_style)
                    yield stream_log(f"{len(video_loops)} adet stok video indirildi.")
            
            # 4. RENDER
            yield stream_log("Adım 4/4: Video render ediliyor (Birleştirme ve Çıktı)...")
            
            final_video_path = None
            last_percent = 0
            
            for item_type, item_data in render_final_video(full_audio_path, video_loops, video_title, remove_music, srt_path=srt_path):
                if item_type == "log":
                    yield stream_log(item_data)
                elif item_type == "progress":
                    # Only log every 5%
                    if item_data >= last_percent + 5:
                        yield stream_log(f"Render İlerlemesi: %{item_data}...")
                        last_percent = item_data
                elif item_type == "result":
                    final_video_path = item_data
            
            if final_video_path:
                yield stream_log(f"BAŞARILI: TÜM İŞLEMLER BAŞARILI! Dosya: {os.path.basename(final_video_path)}")
                yield f"data: {json.dumps({'message': 'DONE'})}\n\n"
            else:
                 raise Exception("Video oluşturulamadı (Bilinmeyen Hata)")
            
        except Exception as e:
            yield stream_log(f"HATA: {str(e)}")
            import traceback
            traceback.print_exc()

    return Response(generate_process(), mimetype='text/event-stream')

@app.route('/preview-voice', methods=['POST'])
def preview_voice():
    data = request.json
    provider = data.get('provider', 'openai')
    voice = data.get('voice', 'onyx')
    speed = float(data.get('speed', 1.0))

    try:
        if provider == "edge":
            # Edge TTS Preview
            text = "Derin bir nefes alın ve rahatlayın. Bu bir ses denemesidir."
            voice_key = EDGE_VOICES.get(voice, 'tr-TR-AhmetNeural')
            percent = int((speed - 1.0) * 100)
            sign = "+" if percent >= 0 else ""
            speed_str = f"{sign}{percent}%"
            
            temp_preview = os.path.join(TEMP_FOLDER, "preview_temp.mp3")
            
            asyncio.run(generate_audio_edge_async(text, voice_key, temp_preview, speed_str))
            
            def generate_file():
                with open(temp_preview, "rb") as f:
                    while chunk := f.read(4096):
                        yield chunk
                os.remove(temp_preview) # Clean up
                
            return Response(generate_file(), mimetype="audio/mpeg")
            
        else:
            # OpenAI Preview
            client = get_openai_client()
            response = client.audio.speech.create(
                model="tts-1",
                voice=voice,
                input="Derin bir nefes alın ve rahatlayın. Bu bir ses denemesidir.",
                speed=speed
            )

            return Response(generate(), mimetype="audio/mpeg")

    except Exception as e:
        # Log error to file for debugging
        with open("error_log.txt", "a", encoding="utf-8") as log_file:
            import traceback
            log_file.write(f"\n\n=== ERROR AT {time.strftime('%H:%M:%S')} ===\n")
            log_file.write(f"Provider: {provider}, Voice: {voice}, Speed: {speed}\n")
            log_file.write(f"Error: {str(e)}\n")
            log_file.write(traceback.format_exc())
        return jsonify({"error": str(e)}), 500

@app.route('/create-thumbnail', methods=['POST'])
def create_thumbnail():
    data = request.json
    title = data.get('title')
    language = data.get('language', 'tr')
    
    if not title:
        return jsonify({"error": "Başlık gerekli"}), 400
        
    try:
        client = get_openai_client()
        
        # 1. Generate Image Prompt based on title - OPTIMIZED FOR YOUTUBE
        sys_prompt = """You are an expert YouTube Thumbnail Strategist. 
        Create a visual description for a high-CTR (Click Through Rate) YouTube thumbnail based on the title.
        
        Rules:
        - The image must be HYPER-REALISTIC, CINEMATIC 8K.
        - Use VIBRANT COLORS and dramatic lighting (high contrast).
        - The scene should evoke strong emotion (curiosity, peace, awe) depending on the topic.
        - Leave some space at the center/bottom or top for text overlay.
        - DO NOT include ANY text in the image generation.
        """
        
        gpt_resp = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": f"Title ({language}): {title}"}
            ]
        )
        base_prompt = gpt_resp.choices[0].message.content
        final_prompt = f"{base_prompt}, 4k resolution, unreal engine 5 render, cinematic lighting, vibrant, highly detailed, photorealistic. No text."
        
        # 2. Generate Image (DALL-E 3)
        img_resp = client.images.generate(
            model="dall-e-3",
            prompt=final_prompt,
            size="1024x1024",
            quality="hd", # HD quality
            n=1,
        )
        image_url = img_resp.data[0].url
        
        # Download Image
        thumb_path = os.path.join(OUTPUT_FOLDER, f"thumb_{int(time.time())}.png")
        with requests.get(image_url, stream=True) as r:
            with open(thumb_path, 'wb') as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)
                    
        # 3. Add Text & Logo (Pillow)
        img = Image.open(thumb_path).convert("RGBA")
        
        # Resize to 16:9 ratio (1280x720)
        width, height = img.size
        target_height = int(width * 9 / 16)
        top = (height - target_height) / 2
        bottom = (height + target_height) / 2
        img = img.crop((0, top, width, bottom))
        img = img.resize((1280, 720), Image.Resampling.LANCZOS)
        
        draw = ImageDraw.Draw(img)
        
        # Font Setup - IMPACT is standard for YouTube
        font_name = "impact.ttf" 
        font_size = 80
        
        # Fallback fonts
        try:
            font = ImageFont.truetype(font_name, font_size)
        except:
            try:
                font = ImageFont.truetype("arialbd.ttf", font_size)
            except:
                font = ImageFont.load_default()
        
        # Wrap text logic (Max 20 chars per line for visibility)
        lines = textwrap.wrap(title.upper(), width=25) 
        
        # Calculate text block position (Just below center)
        line_height = font_size + 15
        total_text_height = len(lines) * line_height
        text_y = (720 - total_text_height) / 2 + 50 # Slightly lower than center
        
        for line in lines:
            # Measure text
            left, top, right, bottom = draw.textbbox((0, 0), line, font=font)
            text_w = right - left
            text_h = bottom - top
            
            x = (1280 - text_w) / 2
            
            # Thick Outline (Stroke) - Black
            stroke_width = 6
            for adj_x in range(-stroke_width, stroke_width+1):
                for adj_y in range(-stroke_width, stroke_width+1):
                    draw.text((x+adj_x, text_y+adj_y), line, font=font, fill="black")
            
            # Main Text - Vibrant Yellow or White
            # Alternating colors or just Yellow could be good. Let's use Gold/Yellow.
            draw.text((x, text_y), line, font=font, fill="#FFD700") # Gold
            
            text_y += line_height
            
        # Add Logo if exists
        logo_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.png")
        if os.path.exists(logo_path):
            logo = Image.open(logo_path).convert("RGBA")
            # Resize logo (e.g. 150px height)
            l_h = 120
            l_w = int(logo.width * (l_h / logo.height))
            logo = logo.resize((l_w, l_h), Image.Resampling.LANCZOS)
            
            # Top Left padding
            img.paste(logo, (40, 40), logo)
            
        # Save Final
        final_thumb_name = f"thumbnail_{int(time.time())}.png"
        final_thumb_path = os.path.join(OUTPUT_FOLDER, final_thumb_name)
        img.save(final_thumb_path)
        
        # Cleanup raw DALL-E image
        try: os.remove(thumb_path) 
        except: pass
        
        return jsonify({"message": "Thumbnail oluşturuldu", "path": final_thumb_name})
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    import webbrowser
    from threading import Timer
    
    def open_browser():
        webbrowser.open_new("http://127.0.0.1:5000")
        
    Timer(1.5, open_browser).start()
    app.run(debug=True, port=5000)
