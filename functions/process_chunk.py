import os
from functions.wav_to_16kwav import wav_to_16kwav
from functions.convertedwav_to_transcript import transcribe
from functions.transcript_lan_covert import translate_list
from typing import List, Dict

def process_single_chunk(chunk_path: str, target_language: str = "bengali", chunk_index: int = 0, nominal_duration: int = 0) -> List[Dict]:
    """
    Process a single audio chunk for transcription and translation.

    Args:
        chunk_path: Path to the audio chunk file
        target_language: Language for translation
        chunk_index: The index of this chunk (for ID and timing)
        nominal_duration: The duration that preceded this chunk (usually chunk_index * duration)

    Returns:
        Translated transcript for this chunk with absolute timestamps
    """
    try:
        print(f"Processing chunk: {chunk_path}")

        # Convert to 16kHz
        converted_wav = wav_to_16kwav(chunk_path)

        # Transcribe with error handling for long chunks
        transcript_text = transcribe(converted_wav)

        if not transcript_text:
            print(f"No transcript found for chunk: {chunk_path}")
            return []

        # Convert plain text to segments format for compatibility
        # Get actual duration of the converted chunk to set proper 'end' time
        from functions.process_long_video import get_audio_duration
        chunk_duration = get_audio_duration(converted_wav)
        
        # Since we're now getting plain text, create a single segment covering the whole chunk
        transcript = [{'id': 0, 'text': transcript_text, 'start': 0, 'end': chunk_duration}]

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

        # Combine results with ABSOLUTE timing
        chunk_offset = chunk_index * nominal_duration
        chunk_result = [
            {
                "id": f"{chunk_index}_{i}",
                "start": chunk_offset + entry['start'],
                "end": chunk_offset + entry['end'],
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
    The chunks are already pre-processed with absolute IDs and timings.

    Args:
        chunks_results: List of results from each chunk

    Returns:
        Combined transcript
    """
    combined = []
    
    # Simple concatenation as chunks already have absolute timing/IDs
    for chunk_result in chunks_results:
        if chunk_result:
            combined.extend(chunk_result)

    # Sort by start time just in case they were processed out of order (e.g. parallel processing)
    combined.sort(key=lambda x: x['start'])
    
    return combined