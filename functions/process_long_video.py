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

def split_video_into_audio_chunks(video_path, chunk_duration=600, output_dir="audio_chunks"):
    """
    Split video audio into chunks directly using ffmpeg.

    Args:
        video_path: Path to input video file
        chunk_duration: Duration of each chunk in seconds
        output_dir: Directory to save chunks

    Returns:
        List of chunk file paths
    """
    os.makedirs(output_dir, exist_ok=True)

    # Get total duration using ffprobe
    cmd_probe = [
        'ffprobe', '-v', 'quiet', '-show_entries',
        'format=duration', '-of', 'csv=p=0', video_path
    ]
    try:
        result_probe = subprocess.run(cmd_probe, capture_output=True, text=True, check=True)
        total_duration = float(result_probe.stdout.strip())
    except Exception as e:
        print(f"Error getting duration: {e}")
        # Fallback to moviepy if ffprobe fails
        video = VideoFileClip(video_path)
        total_duration = video.duration
        video.close()

    num_chunks = int(total_duration / chunk_duration) + 1
    print(f"[PROCESS] Splitting {total_duration/60:.1f} min video into {num_chunks} chunks of {chunk_duration}s")
    
    chunk_paths = []

    for i in range(num_chunks):
        start_time = i * chunk_duration
        if start_time >= total_duration:
            break
            
        chunk_path = os.path.join(output_dir, f"chunk_{i:03d}.wav")

        # Use ffmpeg to extract audio chunk directly from video
        # Order: -ss before -i is fast and generally accurate with modern ffmpeg
        # -t after -i limits the output duration correctly
        cmd = [
            'ffmpeg', 
            '-ss', str(start_time),
            '-i', video_path,
            '-t', str(chunk_duration),
            '-vn',                    # No video
            '-acodec', 'pcm_s16le',   # PCM format
            '-ar', '16000',           # 16kHz for Whisper
            '-ac', '1',               # Mono
            '-y',                     # Overwrite
            chunk_path
        ]

        try:
            # -v error to keep it quiet unless there's a problem
            process = subprocess.run(cmd, capture_output=True, text=True)
            
            if os.path.exists(chunk_path) and os.path.getsize(chunk_path) > 1000:
                chunk_paths.append(chunk_path)
            else:
                print(f"[PROCESS] Warning: Chunk {i} was empty or not created.")
                if process.stderr:
                    print(f"[FFMPEG ERROR] {process.stderr}")
        except Exception as e:
            print(f"Error executing ffmpeg for chunk {i}: {e}")
            continue

    return chunk_paths

def process_video_long(video_path, chunk_duration=600):
    """
    Process long videos by splitting them directly into audio chunks.
    This is memory efficient for 3+ hour videos.

    Args:
        video_path: Path to video file
        chunk_duration: Duration of each chunk in seconds

    Returns:
        Tuple of (None, chunk_paths) - main_audio_path is None because we skip it
    """
    temp_dir = tempfile.mkdtemp()
    
    try:
        # Split into chunks directly from video
        chunk_dir = os.path.join(temp_dir, "chunks")
        chunk_paths = split_video_into_audio_chunks(video_path, chunk_duration, chunk_dir)

        if not chunk_paths:
            raise ValueError("No audio chunks were created from the video.")

        # Return None for main_audio_path as we didn't create it
        return None, chunk_paths

    except Exception as e:
        print(f"Error processing video: {e}")
        if os.path.exists(temp_dir):
            import shutil
            shutil.rmtree(temp_dir)
        raise