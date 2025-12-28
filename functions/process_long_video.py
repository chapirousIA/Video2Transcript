import subprocess
import os
import tempfile
from moviepy.editor import VideoFileClip

def get_audio_duration(audio_path):
    """Get duration of audio file in seconds using ffmpeg."""
    cmd = [
        'ffprobe', '-v', 'quiet', '-show_entries',
        'format=duration', '-of', 'csv=p=0', audio_path
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    return float(result.stdout.strip()) if result.stdout else 0

def split_audio_into_chunks(input_audio_path, chunk_duration=600, output_dir="audio_chunks"):
    """
    Split audio into chunks of specified duration.

    Args:
        input_audio_path: Path to input audio file
        chunk_duration: Duration of each chunk in seconds (default: 10 minutes)
        output_dir: Directory to save chunks

    Returns:
        List of chunk file paths
    """
    # Create output directory if it doesn't exist
    os.makedirs(output_dir, exist_ok=True)

    # Get total duration
    total_duration = get_audio_duration(input_audio_path)
    num_chunks = int(total_duration / chunk_duration) + 1

    chunk_paths = []

    for i in range(num_chunks):
        start_time = i * chunk_duration
        chunk_path = os.path.join(output_dir, f"chunk_{i:03d}.wav")

        # Use ffmpeg to split audio
        cmd = [
            'ffmpeg', '-i', input_audio_path,
            '-ss', str(start_time),  # Start time
            '-t', str(chunk_duration),  # Duration
            '-c:a', 'pcm_s16le',  # Audio codec
            '-y',  # Overwrite output
            chunk_path
        ]

        try:
            subprocess.run(cmd, capture_output=True, check=True)
            chunk_paths.append(chunk_path)
        except subprocess.CalledProcessError as e:
            print(f"Error creating chunk {i}: {e}")
            continue

    return chunk_paths

def process_video_long(video_path, chunk_duration=600):
    """
    Process long videos by converting to audio first, then splitting into chunks.

    Args:
        video_path: Path to video file
        chunk_duration: Duration of each chunk in seconds (default: 10 minutes)

    Returns:
        Tuple of (main_audio_path, chunk_paths)
    """
    # First convert video to audio
    temp_audio_dir = tempfile.mkdtemp()
    main_audio_path = os.path.join(temp_audio_dir, "main_audio.wav")

    try:
        # Extract audio using moviepy
        video = VideoFileClip(video_path)
        video.audio.write_audiofile(
            main_audio_path,
            codec='pcm_s16le',
            verbose=False,
            logger=None
        )

        # Split into chunks
        chunk_dir = os.path.join(temp_audio_dir, "chunks")
        chunk_paths = split_audio_into_chunks(main_audio_path, chunk_duration, chunk_dir)

        return main_audio_path, chunk_paths

    except Exception as e:
        print(f"Error processing video: {e}")
        # Clean up temp directory
        import shutil
        if os.path.exists(temp_audio_dir):
            shutil.rmtree(temp_audio_dir)
        raise