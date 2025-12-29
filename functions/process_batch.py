import os
from typing import List, Dict
from main import process_video_to_transcript
from progress_events import progress_event
import time
import json

def get_video_files(folder_path: str, allowed_extensions: set) -> List[str]:
    """Scan folder for supported video files and sort by size (smallest first)."""
    print(f"Scanning folder: {folder_path}")
    print(f"Allowed extensions: {allowed_extensions}")
    video_files = []
    for root, dirs, files in os.walk(folder_path):
        print(f"Checking root: {root}, Files: {len(files)}")
        for file in files:
            if '.' in file:
                ext = file.rsplit('.', 1)[1].lower()
                if ext in allowed_extensions:
                    full_path = os.path.join(root, file)
                    video_files.append(full_path)
                    print(f"Found video: {file}")
                else:
                    # Optional: print skipped options to see if we miss something obvious
                    # print(f"Skipped: {file} (ext: {ext})")
                    pass
    print(f"Total videos found: {len(video_files)}")
    
    # Sort by file size (ascending)
    video_files.sort(key=lambda x: os.path.getsize(x))
    return video_files

def process_batch_folder(
    folder_path: str, 
    target_language: str, 
    allowed_extensions: set,
    stop_flag_getter=None,  # Function to check if stop was requested
    output_dir=None         # NEW: Optional external output directory
):
    """
    Process all videos in a folder.
    1. Scan folder for videos (Sorted by size).
    2. Create 'transcricoes' subfolder.
    3. Loop through videos.
    4. Check if output exists -> Skip if yes.
    5. Process and Save to 'transcricoes'.
    """
    try:
        # Scan for videos
        print(f"[BATCH] Starting scan in: {folder_path}")
        videos = get_video_files(folder_path, allowed_extensions)
        total_videos = len(videos)
        
        print(f"[BATCH] Found {total_videos} video files")
        
        if total_videos == 0:
            msg = f"No video files found in: {folder_path}"
            print(f"[BATCH ERROR] {msg}")
            progress_event("error", msg, -1)
            return

        progress_event("start", f"Found {total_videos} videos. Starting sorted batch processing...", 0)
        
        progress_event("start", f"Found {total_videos} videos. Starting sorted batch processing...", 0)
        
        # Create output folder (central if provided, local otherwise)
        if not output_dir:
            output_dir = os.path.join(folder_path, "transcricoes")
            
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
            print(f"[BATCH] Created output directory: {output_dir}")
        else:
            print(f"[BATCH] Output directory exists: {output_dir}")

        processed_count = 0
        skipped_count = 0
        failed_count = 0
        stopped = False
        
        for index, video_path in enumerate(videos):
            # CHECK STOP FLAG
            if stop_flag_getter and stop_flag_getter():
                print(f"[BATCH] Stop requested by user")
                stopped = True
                break
            
            video_name = os.path.basename(video_path)
            current_num = index + 1
            
            print(f"\n[BATCH] === Processing {current_num}/{total_videos}: {video_name} ===")
            
            # Determine Expected Output Path
            base_name = os.path.splitext(video_name)[0]
            output_filename = f"{base_name}.json"
            output_path = os.path.join(output_dir, output_filename)

            # Update progress for overall batch
            overall_progress = int(((current_num - 1) / total_videos) * 100)
            
            # CHECK IF EXISTS - SKIP LOGIC
            if os.path.exists(output_path):
                print(f"[BATCH] Skipping {video_name} (Transcript already exists at {output_path})")
                progress_event("file_skipped", f"Skipping {video_name} (Already processed)", overall_progress, 
                              payload={'file': video_name, 'index': current_num, 'total': total_videos})
                skipped_count += 1
                continue

            # Send file_start event
            progress_event("file_start", f"Starting: {video_name}", overall_progress,
                          payload={'file': video_name, 'index': current_num, 'total': total_videos, 'size_mb': round(os.path.getsize(video_path) / (1024 * 1024), 2)})
            
            try:
                print(f"[BATCH] Starting transcription for: {video_path}")
                # Process the video with events suppressed to avoid interrupting batch
                transcript_data = process_video_to_transcript(video_path, target_language, suppress_events=True)
                
                if transcript_data:
                    # Save to 'transcricoes' folder
                    with open(output_path, 'w', encoding='utf-8') as outfile:
                        json.dump(transcript_data, outfile, ensure_ascii=False, indent=4)
                        
                    print(f"[BATCH] ✓ Saved: {output_path}")
                    
                    # Send file_complete event (green indicator)
                    progress_event("file_complete", f"Completed: {video_name}", 
                                  int((current_num / total_videos) * 100),
                                  payload={'file': video_name, 'index': current_num, 'total': total_videos})
                    processed_count += 1
                else:
                    print(f"[BATCH] ✗ No transcript data returned for {video_name}")
                    progress_event("file_failed", f"Failed: {video_name}", overall_progress,
                                  payload={'file': video_name, 'index': current_num, 'total': total_videos})
                    failed_count += 1
            
            except Exception as e:
                print(f"[BATCH] ✗ Failed to process {video_name}: {e}")
                import traceback
                print(traceback.format_exc())
                progress_event("file_failed", f"Failed: {video_name} - {str(e)}", overall_progress,
                              payload={'file': video_name, 'index': current_num, 'total': total_videos, 'error': str(e)})
                failed_count += 1
                # Continue to next video instead of stopping everything
                continue
        
        # Final message
        if stopped:
            final_msg = f"Batch STOPPED by user. Processed: {processed_count} | Skipped: {skipped_count} | Failed: {failed_count} | Total: {total_videos}"
        else:
            final_msg = f"Batch complete! Processed: {processed_count} | Skipped: {skipped_count} | Failed: {failed_count} | Total: {total_videos}"
        
        print(f"\n[BATCH] {final_msg}")
        progress_event("completed", final_msg, 100, payload={
            'batch_complete': True, 
            'processed': processed_count, 
            'skipped': skipped_count, 
            'failed': failed_count,
            'stopped': stopped
        })

    except Exception as e:
        error_msg = f"Batch processing error: {str(e)}"
        print(f"[BATCH ERROR] {error_msg}")
        import traceback
        print(traceback.format_exc())
        progress_event("error", error_msg, -1)
