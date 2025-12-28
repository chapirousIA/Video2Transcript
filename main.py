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
    chunk_duration: int = 600  # 10 minutes default
) -> List[Dict]:
    """
    Convert video to translated transcript with chunk processing for long videos.

    Args:
        video_path: Path to input video file
        target_language: Target language for translation
        use_chunks: Whether to use chunk processing (default: True)
        chunk_duration: Duration of each chunk in seconds (default: 600 = 10 min)

    Returns:
        List of dictionaries containing transcript with translations
    """
    print(f"process_video_to_transcript called with: {video_path}, {target_language}")

    # Send start event
    progress_event("start", f"Starting processing for {os.path.basename(video_path)}", 0)

    # Get video duration to decide if we need chunks
    try:
        from moviepy.editor import VideoFileClip
        progress_event("progress", "Analyzing video duration", 10)

        with VideoFileClip(video_path) as video:
            video_duration = video.duration
            print(f"Video duration: {video_duration:.2f} seconds")
            progress_event("progress", f"Video duration: {video_duration:.2f} seconds", 20)

        # Use chunks for videos longer than 15 minutes
        if use_chunks and video_duration > 900:
            print(f"Video duration: {video_duration:.2f} seconds - Using chunk processing")
            progress_event("progress", "Video is long, using chunk processing", 25)
            result = process_video_with_chunks(video_path, target_language, chunk_duration)
        else:
            print(f"Video duration: {video_duration:.2f} seconds - Processing as single file")
            progress_event("progress", "Processing as single file", 25)
            result = process_video_single(video_path, target_language)

        progress_event("completed", "Processing completed successfully", 100)
        return result

    except Exception as e:
        print(f"Error getting video duration: {e}")
        import traceback
        print(traceback.format_exc())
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
        transcript = transcribe(converted_wav)

        if not transcript:
            raise ValueError("Transcription failed or returned empty result")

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
    chunk_duration: int = 600
) -> List[Dict]:
    """Process long video using chunking strategy."""
    temp_dir = None
    all_results = []

    try:
        # Process video into chunks
        main_audio_path, chunk_paths = process_video_long(video_path, chunk_duration)

        # Create temporary directory
        temp_dir = tempfile.mkdtemp()

        print(f"Processing {len(chunk_paths)} chunks...")

        # Process each chunk with progress tracking
        for i, chunk_path in enumerate(chunk_paths):
            print(f"Processing chunk {i+1}/{len(chunk_paths)}")
            progress_event("progress", f"Processing chunk {i+1}/{len(chunk_paths)}",
                          int(30 + (40 * (i + 1) / len(chunk_paths))))

            # Process individual chunk
            chunk_result = process_single_chunk(chunk_path, target_language)
            all_results.append(chunk_result)

            # Small delay between chunks to prevent overload
            if i < len(chunk_paths) - 1:  # Don't delay after last chunk
                import time
                time.sleep(1)  # 1 second delay

        # Combine all chunk results
        final_result = combine_chunks_results(all_results)

        return final_result

    except Exception as e:
        print(f"Error processing video with chunks: {e}")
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