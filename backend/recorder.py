import time
import json
import os
import threading

from datetime import datetime
from pynput import mouse, keyboard


class AutoPilotRecorder:

    def __init__(self):

        self.actions = []
        self.start_time = None
        self.recording = False
        self.last_move_time = 0

        self.mouse_listener = None
        self.keyboard_listener = None

        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.recording_lock = threading.Lock()

        self.recordings_dir = os.environ.get(
    "AUTOPILOT_RECORDINGS_DIR",
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "recordings"
    )
)
        os.makedirs(self.recordings_dir, exist_ok=True)

    # =====================================
    # TIMESTAMP
    # =====================================

    def get_timestamp(self):

        return round(
            time.time() - self.start_time,
            3
        )

    # =====================================
    # MOUSE MOVEMENT
    # =====================================

    def on_move(self, x, y):

        if not self.recording:
            return

        current_time = time.time()

        if current_time - self.last_move_time >= 0.1:

            with self.lock:

                self.actions.append({
                    "type": "move",
                    "x": x,
                    "y": y,
                    "time": self.get_timestamp()
                })

            self.last_move_time = current_time

    # =====================================
    # MOUSE CLICK
    # =====================================

    def on_click(self, x, y, button, pressed):

        if not self.recording or not pressed:
            return

        with self.lock:

            self.actions.append({
                "type": "click",
                "x": x,
                "y": y,
                "button": str(button),
                "time": self.get_timestamp()
            })

    # =====================================
    # MOUSE SCROLL
    # =====================================

    def on_scroll(self, x, y, dx, dy):

        if not self.recording:
            return

        with self.lock:

            self.actions.append({
                "type": "scroll",
                "x": x,
                "y": y,
                "dx": dx,
                "dy": dy,
                "time": self.get_timestamp()
            })

    # =====================================
    # KEYBOARD PRESS
    # =====================================

    def on_press(self, key):

        if key == keyboard.Key.esc:

            print("\nESC pressed. Stopping recording...")

            self.stop_recording()
            return False

        if not self.recording:
            return

        try:
            key_value = key.char

        except AttributeError:
            key_value = str(key)

        with self.lock:

            self.actions.append({
                "type": "key_press",
                "key": key_value,
                "time": self.get_timestamp()
            })

    # =====================================
    # STOP RECORDING
    # =====================================

    def stop_recording(self):

        self.stop_event.set()

        self.recording = False

        if self.mouse_listener:
            self.mouse_listener.stop()

        if self.keyboard_listener:
            self.keyboard_listener.stop()

    # =====================================
    # SAVE RECORDING
    # =====================================

    def save_recording(self):

        filename = datetime.now().strftime(
            "recording_%Y%m%d_%H%M%S_%f.json"
        )

        filepath = os.path.join(
            self.recordings_dir,
            filename
        )

        with self.lock:
            actions_copy = list(self.actions)

        with open(filepath, "w") as file:

            json.dump(
                actions_copy,
                file,
                indent=4
            )

        print("\nRecording saved:", filepath)
        print("Total actions:", len(actions_copy))

        return filepath

    # =====================================
    # START RECORDING
    # =====================================

    def start_recording(self, stop_event=None):

        with self.recording_lock:

            if self.recording:
                raise RuntimeError(
                    "Recording is already running."
                )

            self.actions = []
            self.start_time = time.time()
            self.last_move_time = 0

            self.stop_event.clear()

            if stop_event is not None:
                if stop_event.is_set():
                    return None

            self.recording = True

            print("\nAUTOPILOT RECORDING STARTED")
            print("Press ESC or GUI STOP to finish.")

            try:

                self.mouse_listener = mouse.Listener(
                    on_move=self.on_move,
                    on_click=self.on_click,
                    on_scroll=self.on_scroll
                )

                self.keyboard_listener = keyboard.Listener(
                    on_press=self.on_press
                )

                self.mouse_listener.start()
                self.keyboard_listener.start()

                while not self.stop_event.is_set():

                    if stop_event is not None and stop_event.is_set():
                        self.stop_recording()
                        break

                    self.stop_event.wait(0.05)

            finally:

                self.recording = False

                if self.mouse_listener:
                    self.mouse_listener.stop()

                if self.keyboard_listener:
                    self.keyboard_listener.stop()

                if self.mouse_listener:
                    self.mouse_listener.join()

                if self.keyboard_listener:
                    self.keyboard_listener.join()

                self.mouse_listener = None
                self.keyboard_listener = None

            return self.save_recording()


# =====================================
# DIRECT TEST
# =====================================

if __name__ == "__main__":

    recorder = AutoPilotRecorder()

    try:
        recorder.start_recording()

    except KeyboardInterrupt:
        recorder.stop_recording()