from moviepy.editor import VideoFileClip
import os

def video_to_wav(video_path):
    output_audio_path = "output_audio.wav"
    try:
        # Set FFmpeg path for MoviePy
        os.environ['FFMPEG_BINARY'] = r"C:\Users\fabio\Downloads\ffmpeg-8.0.1-essentials_build\ffmpeg-8.0.1-essentials_build\bin\ffmpeg.exe"

        # Extract audio
        video = VideoFileClip(video_path)
        video.audio.write_audiofile(output_audio_path, codec='pcm_s16le')  # WAV format
        return output_audio_path
    except Exception as error:
        return (error)
        exit()


