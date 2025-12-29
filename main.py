from functions.video_to_wav import video_to_wav
from functions.wav_to_16kwav import wav_to_16kwav
from functions.convertedwav_to_transcript import transcribe
from functions.transcript_lan_covert import translate_list
from functions.process_long_video import process_video_long
from functions.process_chunk import process_single_chunk, combine_chunks_results
import os
import tempfile
from typing import List, Dict
from pathlib import Path
from progress_events import progress_event

def delete_files(file_paths: List[str]) -> bool:
    """Delete multiple files and return True if all deletions succeed."""
    success = True
    for file_path in file_paths:
        try:
            if Path(file_path).is_file():
                os.remove(file_path)
                print(f"Deleted: {file_path}")
            else:
                print(f"Not found: {file_path}")
                success = False
        except Exception as e:
            print(f"Error deleting {file_path}: {e}")
            success = False
    return success

def cleanup_temp_directories(base_path: str):
    """Clean up temporary directories and their contents."""
    import shutil

    # Common temp directories that might be created
    temp_dirs = [
        "audio_chunks",
        "temp_chunks",
        os.path.join(os.path.dirname(base_path), "audio_chunks")
    ]

    for temp_dir in temp_dirs:
        try:
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)
                print(f"Cleaned up directory: {temp_dir}")
        except Exception as e:
            print(f"Error cleaning up directory {temp_dir}: {e}")

def process_video_to_transcript(
    video_path: str,
    target_language: str = "bengali",
    use_chunks: bool = True,
    chunk_duration: int = None,  # Auto-calculated if None
    suppress_events: bool = False  # NEW: suppress progress events for batch mode
) -> List[Dict]:
    """
    Convert video to translated transcript with chunk processing for long videos.

    Args:
        video_path: Path to input video file
        target_language: Target language for translation
        use_chunks: Whether to use chunk processing (default: True)
        chunk_duration: Duration of each chunk in seconds (auto-calculated if None)
        suppress_events: If True, suppress start/completed events (for batch mode)

    Returns:
        List of dictionaries containing transcript with translations
    """
    print(f"process_video_to_transcript called with: {video_path}, {target_language}")

    # Send start event (unless suppressed for batch)
    if not suppress_events:
        progress_event("start", f"Starting processing for {os.path.basename(video_path)}", 0)

    # Get video duration to decide if we need chunks
    try:
        from moviepy.editor import VideoFileClip
        if not suppress_events:
            progress_event("progress", "Analyzing video duration", 10)

        with VideoFileClip(video_path) as video:
            video_duration = video.duration
            print(f"Video duration: {video_duration:.2f} seconds ({video_duration/60:.1f} minutes)")
            if not suppress_events:
                progress_event("progress", f"Video duration: {video_duration:.2f} seconds", 20)

        # ADAPTIVE CHUNK SIZING based on video length
        if chunk_duration is None:
            if video_duration <= 300:  # <= 5 minutes
                chunk_duration = 60  # 1 minute chunks
            elif video_duration <= 1800:  # <= 30 minutes
                chunk_duration = 120  # 2 minute chunks
            elif video_duration <= 3600:  # <= 1 hour
                chunk_duration = 180  # 3 minute chunks
            else:  # > 1 hour (long videos)
                chunk_duration = 240  # 4 minute chunks
            
            print(f"[ADAPTIVE] Auto-selected chunk duration: {chunk_duration}s for {video_duration/60:.1f}min video")

        # Use chunks for videos longer than 1 minute (to avoid Groq API size limits)
        if use_chunks and video_duration > 60:
            print(f"Video duration: {video_duration:.2f} seconds - Using chunk processing (chunks: {chunk_duration}s)")
            if not suppress_events:
                progress_event("progress", f"Video is long, using {chunk_duration}s chunks", 25)
            result = process_video_with_chunks(video_path, target_language, chunk_duration, suppress_events)
        else:
            print(f"Video duration: {video_duration:.2f} seconds - Processing as single file")
            if not suppress_events:
                progress_event("progress", "Processing as single file", 25)
            result = process_video_single(video_path, target_language)

        # Only send completed event if not in batch mode
        if not suppress_events:
            progress_event("completed", "Processing completed successfully", 100)
        return result

    except Exception as e:
        print(f"Error getting video duration: {e}")
        import traceback
        print(traceback.format_exc())
        if not suppress_events:
            progress_event("error", f"Error: {str(e)}", -1)
        # Fallback to single file processing
        return process_video_single(video_path, target_language)

def process_video_single(video_path: str, target_language: str) -> List[Dict]:
    """Process video as a single file."""
    TEMP_WAV = "output_audio.wav"
    TEMP_16K_WAV = "audio_16k.wav"

    try:
        progress_event("progress", "Extracting audio from video", 30)
        wav_file = video_to_wav(video_path)

        progress_event("progress", "Converting audio to 16kHz", 40)
        converted_wav = wav_to_16kwav(wav_file)

        progress_event("progress", "Transcribing audio with Whisper", 60)
        transcript_text = transcribe(converted_wav)

        if not transcript_text:
            raise ValueError("Transcription failed or returned empty result")

        # Convert plain text to segments format for compatibility
        from functions.process_long_video import get_audio_duration
        duration = get_audio_duration(converted_wav)
        transcript = [{'id': 0, 'text': transcript_text, 'start': 0, 'end': duration}]

        # Extract texts and translate
        progress_event("progress", "Translating transcript", 80)
        texts = [entry['text'] for entry in transcript]
        
        if target_language == "skip_translation":
             translations = texts
        else:
             translations = translate_list(texts, target_language)

        # Combine results
        final_output = [
            {
                "id": entry['id'],
                "start": entry['start'],
                "end": entry['end'],
                "text": translations[i]
            }
            for i, entry in enumerate(transcript)
        ]

        progress_event("progress", "Finalizing transcript", 90)
        return final_output

    except Exception as e:
        progress_event("error", f"Error in single file processing: {str(e)}", -1)
        raise

    finally:
        delete_files([TEMP_WAV, TEMP_16K_WAV])

def process_video_with_chunks(
    video_path: str,
    target_language: str,
    chunk_duration: int = 600,
    suppress_events: bool = False
) -> List[Dict]:
    """Process long video using chunking strategy."""
    temp_dir = None
    all_results = []

    try:
        # Process video into chunks directly (returns None for main_audio_path)
        main_audio_path, chunk_paths = process_video_long(video_path, chunk_duration)

        # Create temporary directory for other needs if any
        temp_dir = tempfile.mkdtemp()

        print(f"Processing {len(chunk_paths)} chunks (approx {chunk_duration}s cada)...")

        # Process each chunk with progress tracking
        import re
        for i, chunk_path in enumerate(chunk_paths):
            print(f"Processing chunk {i+1}/{len(chunk_paths)}: {chunk_path}")
            if not suppress_events:
                progress_event("progress", f"Processing chunk {i+1}/{len(chunk_paths)}",
                               int(30 + (60 * (i + 1) / len(chunk_paths))))

            # Extract real chunk index from filename (e.g., chunk_013.wav -> 13)
            # to ensure correct absolute timing even if some chunks failed to extract
            match = re.search(r'chunk_(\d+)', os.path.basename(chunk_path))
            real_chunk_idx = int(match.group(1)) if match else i
            
            # Process individual chunk with absolute offset
            chunk_result = process_single_chunk(chunk_path, target_language, real_chunk_idx, chunk_duration)
            all_results.append(chunk_result)

            # DELETE CHUNK FILE immediately after processing to save space (crucial for 3h videos)
            try:
                if os.path.exists(chunk_path):
                    os.remove(chunk_path)
                    print(f"Deleted processed chunk: {chunk_path}")
            except Exception as e:
                print(f"Warning: Could not delete chunk {chunk_path}: {e}")

            # Small delay between chunks to prevent overload
            if i < len(chunk_paths) - 1:  # Don't delay after last chunk
                import time
                time.sleep(1)  # 1 second delay

        # Combine all chunk results
        final_result = combine_chunks_results(all_results)
        
        # Determine number of non-empty chunks
        filled_chunks = sum(1 for r in all_results if r)
        print(f"[PROCESS] Finished. {filled_chunks}/{len(chunk_paths)} chunks processed successfully.")

        return final_result

    except Exception as e:
        print(f"Error processing video with chunks: {e}")
        import traceback
        traceback.print_exc()
        return []

    finally:
        # Cleanup
        try:
            if temp_dir and os.path.exists(temp_dir):
                import shutil
                shutil.rmtree(temp_dir)

            # Use dedicated cleanup function
            cleanup_temp_directories(video_path)
        except Exception as cleanup_error:
            print(f"Cleanup error: {cleanup_error}")

def main():
    video_path = "/home/sagnik/Downloads/test.mp4"
    result = process_video_to_transcript(video_path, "bengali")
    print(result)

if __name__ == "__main__":
    main()