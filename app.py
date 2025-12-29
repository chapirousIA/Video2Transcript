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
from functions.process_batch import process_batch_folder

app = Flask(__name__)

UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'outputs'
TRANSCRIPTS_DIR = os.path.join(OUTPUT_FOLDER, 'transcricoes')
ALLOWED_EXTENSIONS = {'mp4', 'avi', 'mov', 'mkv', 'wmv', 'flv', 'webm', 'ts', 'm4v', '3gp'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['OUTPUT_FOLDER'] = OUTPUT_FOLDER

# Global flag to stop batch processing
batch_stop_flag = False


def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def create_directories():
    """Create necessary directories if they don't exist."""
    for folder in [UPLOAD_FOLDER, OUTPUT_FOLDER, TRANSCRIPTS_DIR]:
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

@app.route('/browse', methods=['GET'])
def browse_folder():
    try:
        import tkinter as tk
        from tkinter import filedialog
        
        # Create a root window and hide it
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)  # Bring to front
        
        # Open directory selector
        folder_path = filedialog.askdirectory()
        root.destroy()
        
        if folder_path:
            return jsonify({'path': folder_path})
        return jsonify({'path': ''})
    except Exception as e:
        print(f"Error opening file dialog: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/scan', methods=['POST'])
def scan_folder():
    """Scan folder and return list of video files sorted by size."""
    global batch_stop_flag
    batch_stop_flag = False  # Reset stop flag when scanning
    
    folder_path = request.form.get('folderPath')
    
    if not folder_path or not os.path.exists(folder_path):
        return jsonify({'error': 'Invalid folder path'}), 400
    
    try:
        from functions.process_batch import get_video_files
        
        # Get video files sorted by size
        video_files = get_video_files(folder_path, ALLOWED_EXTENSIONS)
        
        # Ensure central transcripts directory exists
        if not os.path.exists(TRANSCRIPTS_DIR):
            os.makedirs(TRANSCRIPTS_DIR)

        # Build response with file info
        files_info = []
        for video_path in video_files:
            file_size = os.path.getsize(video_path)
            file_name = os.path.basename(video_path)
            
            # Check if already processed in CENTRAL directory
            base_name = os.path.splitext(file_name)[0]
            output_path = os.path.join(TRANSCRIPTS_DIR, f"{base_name}.json")
            already_processed = os.path.exists(output_path)
            
            files_info.append({
                'name': file_name,
                'path': video_path,
                'size': file_size,
                'size_mb': round(file_size / (1024 * 1024), 2),
                'processed': already_processed
            })
        
        return jsonify({
            'success': True,
            'folder': folder_path,
            'total': len(files_info),
            'files': files_info
        })
    
    except Exception as e:
        print(f"Error scanning folder: {e}")
        import traceback
        print(traceback.format_exc())
        return jsonify({'error': str(e)}), 500

@app.route('/stop', methods=['POST'])
def stop_batch():
    """Stop batch processing."""
    global batch_stop_flag
    batch_stop_flag = True
    print("[STOP] Batch processing stop requested")
    return jsonify({'success': True, 'message': 'Stop signal sent'})

@app.route('/process', methods=['POST'])
def process():
    create_directories()  # Ensure directories exist
    print("="*50)
    print("PROCESS REQUEST RECEIVED")
    print("="*50)

    folder_path = request.form.get('folderPath')
    target_language = request.form.get('language', 'bengali')  # Default to Bengali

    # BATCH PROCESSING MODE
    if folder_path:
        print(f"Batch processing folder: {folder_path}")
        if not os.path.exists(folder_path):
             return jsonify({'error': 'Folder path does not exist'}), 400
             
        # Start batch processing in thread
        def batch_task():
             process_batch_folder(folder_path, target_language, ALLOWED_EXTENSIONS, 
                                 stop_flag_getter=lambda: batch_stop_flag,
                                 output_dir=TRANSCRIPTS_DIR)
             
        processing_thread = threading.Thread(target=batch_task)
        processing_thread.start()
        
        return jsonify({'success': True, 'message': 'Batch processing started'})

    # SINGLE FILE MODE
    if 'video' not in request.files:
        print("ERROR: No video file part")
        return jsonify({'error': 'No video file part'}), 400

    file = request.files['video']
    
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
                
                # Save to central TRANSCRIPTS_DIR
                if not os.path.exists(TRANSCRIPTS_DIR):
                    os.makedirs(TRANSCRIPTS_DIR)
                
                output_path = os.path.join(TRANSCRIPTS_DIR, output_filename)

                print(f"Output filename: {output_filename}")
                print(f"Output path: {output_path}")

                # Save the transcript data to a JSON file
                with open(output_path, 'w', encoding='utf-8') as outfile:
                    json.dump(transcript_data, outfile, ensure_ascii=False, indent=4)

                print(f"Transcript saved successfully")
                # Update download URL to point to subfolder
                download_url = f"/download/transcricoes/{output_filename}"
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


@app.route('/download/<path:filename>')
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