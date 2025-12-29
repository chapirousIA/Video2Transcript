import os
from groq import Groq
import time

def transcribe(audio_file_path):
    """Transcribe audio using Groq's Whisper API with retry logic."""
    client = Groq(api_key=os.environ.get("GROQ_API_KEY"))
    
    max_retries = 3
    retry_delay = 2  # seconds
    
    for attempt in range(max_retries):
        try:
            with open(audio_file_path, "rb") as file:
                transcription = client.audio.transcriptions.create(
                    file=(audio_file_path, file.read()),
                    model="whisper-large-v3-turbo",
                    response_format="verbose_json",
                )
                return transcription.text
        
        except Exception as e:
            error_msg = str(e)
            print(f"[RETRY {attempt + 1}/{max_retries}] Transcription error: {error_msg}")
            
            # Check if it's a rate limit or server error
            if "429" in error_msg or "rate" in error_msg.lower():
                wait_time = retry_delay * (2 ** attempt)  # Exponential backoff
                print(f"Rate limit hit. Waiting {wait_time}s before retry...")
                time.sleep(wait_time)
            elif "413" in error_msg or "too large" in error_msg.lower():
                print(f"File too large error. Cannot retry.")
                raise  # Don't retry for file size errors
            elif attempt < max_retries - 1:
                print(f"Retrying in {retry_delay}s...")
                time.sleep(retry_delay)
            else:
                print(f"All retries failed. Raising error.")
                raise
