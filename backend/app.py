import os
import threading
import logging

from flask import Flask, jsonify
from flask_cors import CORS

from recorder import AutoPilotRecorder
from player import AutoPilotPlayer


# =====================================
# FLASK CONFIGURATION
# =====================================

app = Flask(__name__)
CORS(app)

logging.basicConfig(level=logging.INFO)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RECORDINGS_DIR = os.environ.get(
    "AUTOPILOT_RECORDINGS_DIR",
    os.path.join(BASE_DIR, "recordings")
)
os.makedirs(RECORDINGS_DIR, exist_ok=True)


# =====================================
# INITIALIZE MODULES
# =====================================

recorder = AutoPilotRecorder()
player = AutoPilotPlayer()

lock = threading.RLock()

operation_thread = None
playback_stop_event = threading.Event()
recording_stop_requested = threading.Event()

state = {
    "status": "idle",
    "message": "AutoPilot is ready",
    "last_recording": None
}


# =====================================
# HELPER FUNCTIONS
# =====================================

def update_status(status, message):
    with lock:
        state["status"] = status
        state["message"] = message


def get_status():
    with lock:
        return dict(state)


def is_operation_running():
    return (
        operation_thread is not None
        and operation_thread.is_alive()
    )


def get_latest_recording():
    files = [
        os.path.join(RECORDINGS_DIR, filename)
        for filename in os.listdir(RECORDINGS_DIR)
        if filename.endswith(".json")
    ]

    if not files:
        return None

    return max(files, key=os.path.getmtime)


# =====================================
# RECORDING WORKER
# =====================================

def recording_worker():

    try:
        filepath = recorder.start_recording(
            stop_event=recording_stop_requested
        )

        if filepath and os.path.exists(filepath):

            with lock:
                state["last_recording"] = filepath
                state["status"] = "idle"
                state["message"] = "Recording saved successfully"

        else:
            update_status(
                "error",
                "Recording could not be saved"
            )

    except Exception as error:

        logging.exception("Recording error")
        update_status("error", str(error))


# =====================================
# PLAYBACK WORKER
# =====================================

def playback_worker(repeat):

    try:
        current = get_status()
        filepath = current["last_recording"]

        if not filepath or not os.path.exists(filepath):
            filepath = get_latest_recording()

        if not filepath:
            update_status("error", "No recording found")
            return

        with lock:
            state["last_recording"] = filepath

        if not player.load_recording(filepath):
            update_status("error", "Unable to load recording")
            return

        while not playback_stop_event.is_set():

            player.play(playback_stop_event)

            if not repeat or playback_stop_event.is_set():
                break

            if playback_stop_event.wait(1):
                break

        if playback_stop_event.is_set():
            update_status("idle", "Playback stopped")
        else:
            update_status("idle", "Playback completed")

    except Exception as error:

        logging.exception("Playback error")
        update_status("error", str(error))


# =====================================
# HOME API
# =====================================

@app.route("/", methods=["GET"])
def home():

    return jsonify({
        "success": True,
        "application": "AutoPilot",
        "version": "1.0",
        "message": "Backend is running"
    })


# =====================================
# START RECORDING
# =====================================

@app.route("/record/start", methods=["POST"])
def start_recording():

    global operation_thread

    with lock:

        if is_operation_running():
            return jsonify({
                "success": False,
                "message": "Another operation is running"
            }), 409

        recording_stop_requested.clear()

        state["status"] = "recording"
        state["message"] = "Recording started"

        operation_thread = threading.Thread(
            target=recording_worker,
            daemon=True
        )

        operation_thread.start()

    return jsonify({
        "success": True,
        "message": "Recording started"
    })


# =====================================
# STOP RECORDING
# =====================================

@app.route("/record/stop", methods=["POST"])
def stop_recording():

    with lock:

        if state["status"] != "recording":
            return jsonify({
                "success": False,
                "message": "Recording is not active"
            }), 400

        recording_stop_requested.set()

        if recorder.recording:
            recorder.stop_recording()

    return jsonify({
        "success": True,
        "message": "Recording stop requested"
    })


# =====================================
# PLAY ONCE
# =====================================

@app.route("/play", methods=["POST"])
def play_once():

    global operation_thread

    with lock:

        if is_operation_running():
            return jsonify({
                "success": False,
                "message": "Another operation is running"
            }), 409

        playback_stop_event.clear()

        state["status"] = "playing"
        state["message"] = "Playback started"

        operation_thread = threading.Thread(
            target=playback_worker,
            args=(False,),
            daemon=True
        )

        operation_thread.start()

    return jsonify({
        "success": True,
        "message": "Playback started"
    })


# =====================================
# REPEAT
# =====================================

@app.route("/repeat", methods=["POST"])
def repeat_play():

    global operation_thread

    with lock:

        if is_operation_running():
            return jsonify({
                "success": False,
                "message": "Another operation is running"
            }), 409

        playback_stop_event.clear()

        state["status"] = "repeating"
        state["message"] = "Continuous playback started"

        operation_thread = threading.Thread(
            target=playback_worker,
            args=(True,),
            daemon=True
        )

        operation_thread.start()

    return jsonify({
        "success": True,
        "message": "Repeat started"
    })


# =====================================
# STOP ALL
# =====================================

@app.route("/stop", methods=["POST"])
def stop_all():

    with lock:

        current_status = state["status"]

        if current_status == "recording":

            recording_stop_requested.set()

            if recorder.recording:
                recorder.stop_recording()

            return jsonify({
                "success": True,
                "message": "Recording stop requested"
            })

        if current_status in ("playing", "repeating"):

            playback_stop_event.set()

            return jsonify({
                "success": True,
                "message": "Playback stop requested"
            })

    return jsonify({
        "success": False,
        "message": "Nothing is running"
    }), 400


# =====================================
# STATUS
# =====================================

@app.route("/status", methods=["GET"])
def status():

    current = get_status()
    filename = current["last_recording"]

    return jsonify({
        "success": True,
        "status": current["status"],
        "message": current["message"],
        "last_recording": (
            os.path.basename(filename)
            if filename else None
        )
    })


# =====================================
# LATEST RECORDING
# =====================================

@app.route("/recording/latest", methods=["GET"])
def latest_recording():

    filepath = get_latest_recording()

    if not filepath:
        return jsonify({
            "success": False,
            "message": "No recordings available"
        }), 404

    return jsonify({
        "success": True,
        "filename": os.path.basename(filepath)
    })


# =====================================
# RUN SERVER
# =====================================

if __name__ == "__main__":

    print("\n================================")
    print("       AUTOPILOT BACKEND")
    print("================================")
    print("Server: http://127.0.0.1:5009")
    print("Backend: RUNNING")
    print("================================\n")

    app.run(
        host="127.0.0.1",
        port=5009,
        debug=False,
        threaded=True,
        use_reloader=False
    )