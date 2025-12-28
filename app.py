# app.py
from flask import Flask, render_template, request, jsonify, send_from_directory, Response
from dotenv import load_dotenv

load_dotenv()
import subprocess
import os
import json
import time
import threading
from main import process_video_to_transcript  # Import the main processing function
from typing import List, Dict
from pathlib import Path
from progress_events import progress_event, event_stream, progress_queue

app = Flask(__name__)

UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'outputs'
ALLOWED_EXTENSIONS = {'mp4', 'avi', 'mov', 'mkv', 'wmv', 'flv', 'webm', 'ts', 'm4v', '3gp'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['OUTPUT_FOLDER'] = OUTPUT_FOLDER


def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def create_directories():
    """Create necessary directories if they don't exist."""
    for folder in [UPLOAD_FOLDER, OUTPUT_FOLDER]:
        if not os.path.exists(folder):
            os.makedirs(folder)

def process_video_in_thread(video_path, target_language, progress_queue):
    """Process video in a separate thread and send progress events."""
    try:
        # Send start event
        progress_event("start", "Starting video processing", 0)

        # Call the processing function
        transcript_data: List[Dict] = process_video_to_transcript(video_path, target_language)

        # Send completed event
        progress_event("completed", "Processing completed successfully", 100)

        return transcript_data
    except Exception as e:
        progress_event("error", f"Error: {str(e)}", -1)
        raise e

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/process', methods=['POST'])
def process():
    create_directories()  # Ensure directories exist
    print("="*50)
    print("PROCESS REQUEST RECEIVED")
    print("="*50)

    if 'video' not in request.files:
        print("ERROR: No video file part")
        return jsonify({'error': 'No video file part'}), 400

    file = request.files['video']
    target_language = request.form.get('language', 'bengali')  # Default to Bengali

    print(f"File received: {file.filename}")
    print(f"Language: {target_language}")
    print(f"Allowed file: {allowed_file(file.filename)}")

    if file.filename == '':
        print("ERROR: No selected file")
        return jsonify({'error': 'No selected file'}), 400

    if file and allowed_file(file.filename):
        video_path = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        file.save(video_path)
        print(f"Video saved to: {video_path}")

        # Start processing in a separate thread
        def processing_task():
            try:
                transcript_data = process_video_in_thread(video_path, target_language, progress_queue)

                if not transcript_data:
                    print("ERROR: Processing returned empty result")
                    progress_event("error", "Processing failed or returned empty result", -1)
                    return

                # Create a unique output filename
                # Create output filename based on original video name
                # Example: video.mp4 -> video.json
                base_name = os.path.splitext(file.filename)[0]
                output_filename = f"{base_name}.json"
                output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)

                print(f"Output filename: {output_filename}")
                print(f"Output path: {output_path}")

                # Save the transcript data to a JSON file
                with open(output_path, 'w', encoding='utf-8') as outfile:
                    json.dump(transcript_data, outfile, ensure_ascii=False, indent=4)

                print(f"Transcript saved successfully")
                download_url = f"/download/{output_filename}"
                progress_event("completed", f"Processing completed. Ready for download.", 100, payload={'download_url': download_url})

            except Exception as e:
                print(f"ERROR: Exception during processing: {str(e)}")
                import traceback
                print(traceback.format_exc())
                progress_event("error", str(e), -1)
            finally:
                # Clean up the uploaded video file
                if Path(video_path).is_file():
                    os.remove(video_path)
                    print(f"Deleted uploaded video: {video_path}")
                print("="*50)
                print("PROCESSING COMPLETE")
                print("="*50)

        # Start the processing thread
        processing_thread = threading.Thread(target=processing_task)
        processing_thread.start()

        # Return immediately, the client will poll /progress for updates
        return jsonify({'success': True, 'message': 'Processing started'})

    else:
        print(f"ERROR: Invalid file type for {file.filename}")
        return jsonify({'error': 'Invalid file type'}), 400


@app.route('/download/<filename>')
def download_file(filename):
    return send_from_directory(app.config['OUTPUT_FOLDER'], filename, as_attachment=True)

@app.route('/progress')
def progress():
    """Server-Sent Events endpoint for real-time progress updates."""
    return Response(
        event_stream(),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive'
        }
    )

if __name__ == '__main__':
    create_directories()
    app.run(debug=True)