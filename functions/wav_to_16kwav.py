import subprocess
import os

def wav_to_16kwav(original_audio_path):
    try:
        # Use ffmpeg to convert to 16kHz mono WAV
        converted_audio_path = "audio_16k.wav"
        # Use full path to ffmpeg since it's not in PATH
        ffmpeg_path = r"C:\Users\fabio\Downloads\ffmpeg-8.0.1-essentials_build\ffmpeg-8.0.1-essentials_build\bin\ffmpeg.exe"
        cmd = [
            ffmpeg_path, '-i', original_audio_path,
            '-ar', '16000',  # Audio sample rate
            '-ac', '1',      # Audio channels (mono)
            '-c:a', 'pcm_s16le',  # Audio codec
            '-y',  # Overwrite output file
            converted_audio_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return converted_audio_path
    except subprocess.CalledProcessError as e:
        print(f"FFmpeg error: {e.stderr}")
        return original_audio_path
    except Exception as error:
        print(f"Error converting audio: {error}")
        return original_audio_path

