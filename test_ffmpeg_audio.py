import subprocess
import imageio_ffmpeg
import os

FFMPEG_PATH = imageio_ffmpeg.get_ffmpeg_exe()
output = "test_audio.mp3"

# Common noise generation
cmd = [
    FFMPEG_PATH, '-y',
    '-f', 'lavfi', '-i', 'anoisesrc=color=brown:amplitude=0.04',
    '-t', '5',
    '-c:a', 'libmp3lame',
    output
]

print(f"Running: {' '.join(cmd)}")
result = subprocess.run(cmd, capture_output=True, text=True)
print(f"Return code: {result.returncode}")
print(f"Stdout: {result.stdout}")
print(f"Stderr: {result.stderr}")
