# DeepSleep AI Studio

AI video automation studio for generating long-form meditation/sleep videos. The app creates scripts, narration, subtitles, visuals, thumbnails, SEO metadata, and final rendered videos from a single topic.

## Status

Finished local SaaS-style prototype. The public repository excludes private API keys, generated videos, temporary render files, cached media libraries, and large local assets.

## Highlights

- Flask web interface for configuring title, language, duration, voice, style, subtitles, and visual source.
- Script generation, SEO metadata generation, subtitle translation, and thumbnail creation.
- OpenAI/OpenRouter-style text and image workflows plus Edge TTS/OpenAI voice support.
- Pexels/background-video support and AI image-to-video segment rendering.
- FFmpeg-based normalization, audio mixing, subtitle burn-in, and final video rendering.
- Progress streaming/log UI for long-running generation jobs.

## Tech Stack

Python, Flask, OpenAI SDK, requests, Edge TTS, FFmpeg, Pillow, imageio-ffmpeg, HTML/CSS/JavaScript.

## Running Locally

`ash
pip install -r requirements.txt
copy .env.example .env
python app.py
`

Add your own API keys and FFmpeg path in .env, then open the local Flask URL printed by the app.

## Roadmap

- Add job queueing and persistent job history.
- Split provider integrations into smaller service modules.
- Add tests for FFmpeg command generation and provider fallbacks.
- Add storage abstraction for production deployment.
