import json
import time
import threading
import queue

# Global queue for progress events
progress_queue = queue.Queue()

def progress_event(event_type, message, progress=0, total_chunks=0, current_chunk=0, payload=None):
    """Send a progress event to the queue."""
    event = {
        "type": event_type,
        "message": message,
        "progress": progress,
        "total_chunks": total_chunks,
        "current_chunk": current_chunk,
        "payload": payload,
        "timestamp": time.time()
    }
    progress_queue.put(event)

def event_stream():
    """Generator for Server-Sent Events."""
    while True:
        try:
            # Get event with timeout to prevent blocking indefinitely
            event = progress_queue.get(timeout=1)

            # Send SSE event
            yield f"data: {json.dumps(event)}\n\n"

            # If it's a completed or error event, break
            if event["type"] in ["completed", "error"]:
                break

        except queue.Empty:
            continue

