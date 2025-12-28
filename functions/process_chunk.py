import os
from functions.wav_to_16kwav import wav_to_16kwav
from functions.convertedwav_to_transcript import transcribe
from functions.transcript_lan_covert import translate_list
from typing import List, Dict

def process_single_chunk(chunk_path: str, target_language: str = "bengali") -> List[Dict]:
    """
    Process a single audio chunk for transcription and translation.

    Args:
        chunk_path: Path to the audio chunk file
        target_language: Language for translation

    Returns:
        Translated transcript for this chunk
    """
    try:
        print(f"Processing chunk: {chunk_path}")

        # Convert to 16kHz
        converted_wav = wav_to_16kwav(chunk_path)

        # Transcribe with error handling for long chunks
        transcript = transcribe(converted_wav)

        if not transcript:
            print(f"No transcript found for chunk: {chunk_path}")
            return []

        # Skip translation if text is empty
        texts = [entry['text'] for entry in transcript]
        if not texts or not any(texts):
            return transcript

        if target_language == "skip_translation":
            # If skipping translation, just use original texts
            all_translations = texts
        else:
            # Translate in smaller batches to avoid memory issues
            batch_size = 10
            all_translations = []
            for i in range(0, len(texts), batch_size):
                batch = texts[i:i + batch_size]
                print(f"Translating batch {i//batch_size + 1}/{(len(texts)-1)//batch_size + 1} of chunk")
                batch_translations = translate_list(batch, target_language)
                all_translations.extend(batch_translations)

        # Combine results
        chunk_result = [
            {
                "id": entry['id'],
                "start": entry['start'],
                "end": entry['end'],
                "text": all_translations[i] if i < len(all_translations) else entry['text']
            }
            for i, entry in enumerate(transcript)
        ]

        # Clean up converted file
        if os.path.exists(converted_wav):
            os.remove(converted_wav)

        return chunk_result

    except Exception as e:
        print(f"Error processing chunk {chunk_path}: {e}")
        # Try to clean up even if processing failed
        if 'converted_wav' in locals() and os.path.exists(converted_wav):
            try:
                os.remove(converted_wav)
            except:
                pass
        return []

def combine_chunks_results(chunks_results: List[List[Dict]]) -> List[Dict]:
    """
    Combine results from all chunks into a single transcript.

    Args:
        chunks_results: List of results from each chunk

    Returns:
        Combined transcript
    """
    combined = []
    chunk_offset = 0

    for chunk_index, chunk_result in enumerate(chunks_results):
        if not chunk_result:
            continue

        # Add chunk index to avoid ID conflicts
        for entry in chunk_result:
            entry['id'] = f"{chunk_index}_{entry['id']}"
            entry['start'] += chunk_offset
            entry['end'] += chunk_offset

        combined.extend(chunk_result)
        chunk_offset += max([entry['end'] for entry in chunk_result]) if chunk_result else 0

    return combined