from groq import Groq


import os

client = Groq(api_key=os.environ.get("GROQ_API_KEY")) 

def transcribe(filename):
    with open(filename, "rb") as file:
        transcription = client.audio.transcriptions.create(
        file=(filename, file.read()),
        model="whisper-large-v3",
        response_format="verbose_json",
        )
        return (transcription.segments)
      

