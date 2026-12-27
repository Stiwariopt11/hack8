import tkinter as tk
from tkinter import messagebox
import threading
import queue
import os
from backend.recorder import AutoPilotRecorder
from backend.player import AutoPilotPlayer
class AutoPilot:
    def __init__(self, root):
        self.root = root
        self.root.title("AutoPilot")
        self.root.geometry("420x480")
        self.root.resizable(False, False)
        self.root.configure(bg="#171923")
        self.recorder = AutoPilotRecorder()
        self.player = AutoPilotPlayer()
        self.last_recording = None
        self.running = False
        self.recording_active = False
        self.closing = False
        self.stop_event = threading.Event()
        self.messages = queue.Queue()
        self.create_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.close_app)
        # GUI updates only on the main thread
        self.root.after(100, self.process_messages)
    # ---------------- USER INTERFACE ----------------
    def create_ui(self):
        tk.Label(
            self.root,
            text="AUTOPILOT",
            font=("Arial", 28, "bold"),
            bg="#171923",
            fg="white"
        ).pack(pady=(35, 5))
        tk.Label(
            self.root,
            text="Desktop Automation",
            font=("Arial", 11),
            bg="#171923",
            fg="#9ca3af"
        ).pack(pady=(0, 35))
        self.record_btn = tk.Button(
            self.root,
            text="●  RECORD",
            font=("Arial", 14, "bold"),
            bg="#e74c3c",
            fg="white",
            width=22,
            height=2,
            relief="flat",
            command=self.start_recording
        )
        self.record_btn.pack(pady=10)
        self.play_btn = tk.Button(
            self.root,
            text="▶  PLAY",
            font=("Arial", 14, "bold"),
            bg="#2980b9",
            fg="white",
            width=22,
            height=2,
            relief="flat",
            command=self.play_once
        )
        self.play_btn.pack(pady=10)
        self.repeat_btn = tk.Button(
            self.root,
            text="⟳  REPEAT",
            font=("Arial", 14, "bold"),
            bg="#8e44ad",
            fg="white",
            width=22,
            height=2,
            relief="flat",
            command=self.repeat_play
        )
        self.repeat_btn.pack(pady=10)
        self.stop_btn = tk.Button(
            self.root,
            text="■  STOP",
            font=("Arial", 14, "bold"),
            bg="#555d69",
            fg="white",
            width=22,
            height=2,
            relief="flat",
            command=self.stop_all
        )
        self.stop_btn.pack(pady=10)
        self.status = tk.Label(
            self.root,
            text="Status: Ready",
            font=("Arial", 11, "bold"),
            bg="#171923",
            fg="#2ecc71"
        )
        self.status.pack(pady=25)
    # ---------------- STATUS ----------------
    def set_status(self, text, color="#2ecc71"):
        if not self.closing:
            self.status.config(
                text=text,
                fg=color
            )
    # ---------------- MESSAGE QUEUE ----------------
    def process_messages(self):
        if self.closing:
            return
        while True:
            try:
                event, data = self.messages.get_nowait()
            except queue.Empty:
                break
            if event == "record_finished":
                self.last_recording = data
                self.recording_active = False
                self.running = False
                self.record_btn.config(state="normal")
                self.set_status(
                    "Recording saved!",
                    "#2ecc71"
                )
            elif event == "play_finished":
                self.running = False
                self.set_status(
                    "Playback finished",
                    "#2ecc71"
                )
            elif event == "error":
                self.running = False
                self.recording_active = False
                self.record_btn.config(state="normal")
                self.set_status(
                    "Error occurred",
                    "#e74c3c"
                )
                messagebox.showerror(
                    "AutoPilot Error",
                    data
                )
        self.root.after(100, self.process_messages)
    # ---------------- RECORDING ----------------
    def start_recording(self):
        if self.running:
            return
        self.running = True
        self.recording_active = True
        self.record_btn.config(state="disabled")
        self.set_status(
            "Recording... Press ESC to stop",
            "#ff5555"
        )
        threading.Thread(
            target=self.record_worker,
            daemon=True
        ).start()
    def record_worker(self):
        try:
            filepath = self.recorder.start_recording()
            self.messages.put(
                ("record_finished", filepath)
            )
        except Exception as error:
            self.messages.put(
                ("error", str(error))
            )
    # ---------------- PLAY ONCE ----------------
    def play_once(self):
        if self.running:
            return
        if not self.last_recording:
            messagebox.showwarning(
                "No Recording",
                "Please record something first."
            )
            return
        if not os.path.exists(self.last_recording):
            messagebox.showwarning(
                "Recording Not Found",
                "Please create a new recording."
            )
            return
        self.start_playback(repeat=False)
    # ---------------- REPEAT ----------------
    def repeat_play(self):
        if self.running:
            return
        if not self.last_recording:
            messagebox.showwarning(
                "No Recording",
                "Please record something first."
            )
            return
        if not os.path.exists(self.last_recording):
            messagebox.showwarning(
                "Recording Not Found",
                "Please create a new recording."
            )
            return
        self.start_playback(repeat=True)
    # ---------------- PLAYBACK ----------------
    def start_playback(self, repeat):
        self.running = True
        self.stop_event = threading.Event()
        if repeat:
            self.set_status(
                "Repeating recording...",
                "#bb86fc"
            )
        else:
            self.set_status(
                "Playing recording...",
                "#3498db"
            )
        threading.Thread(
            target=self.play_worker,
            args=(repeat, self.stop_event),
            daemon=True
        ).start()
    def play_worker(self, repeat, stop_event):
        try:
            loaded = self.player.load_recording(
                self.last_recording
            )
            if not loaded:
                raise RuntimeError(
                    "Unable to load recording."
                )
            while not stop_event.is_set():
                self.player.play(stop_event)
                if not repeat:
                    break
                if stop_event.is_set():
                    break
                # Small pause between repetitions
                if stop_event.wait(1):
                    break
            self.messages.put(
                ("play_finished", None)
            )
        except Exception as error:
            self.messages.put(
                ("error", str(error))
            )
    # ---------------- STOP ----------------
    def stop_all(self):
        if self.recording_active:
            self.recorder.stop_recording()
            self.set_status(
                "Stopping recording...",
                "#f1c40f"
            )
        elif self.running:
            self.stop_event.set()
            self.set_status(
                "Stopping playback...",
                "#f1c40f"
            )
    # ---------------- CLOSE APPLICATION ----------------
    def close_app(self):
        self.closing = True
        self.stop_event.set()
        if self.recording_active:
            self.recorder.stop_recording()
        self.root.destroy()
if __name__ == "__main__":
    root = tk.Tk()
    app = AutoPilot(root)
    root.mainloop()