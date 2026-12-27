import pyautogui
import json
import time
import os
import threading


class AutoPilotPlayer:

    def __init__(self):

        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0.05

        self.actions = []

    # =====================================
    # LOAD RECORDING
    # =====================================

    def load_recording(self, filepath):

        try:

            with open(filepath, "r") as file:
                self.actions = json.load(file)

            if not isinstance(self.actions, list):
                raise ValueError("Invalid recording format")

            print(f"\nLoaded {len(self.actions)} actions.")

            return True

        except Exception as error:

            print("Loading Error:", error)
            self.actions = []

            return False

    # =====================================
    # INTERRUPTIBLE WAIT
    # =====================================

    def wait_interruptibly(self, duration, stop_event):

        end_time = time.monotonic() + duration

        while not stop_event.is_set():

            remaining = end_time - time.monotonic()

            if remaining <= 0:
                return True

            if stop_event.wait(min(remaining, 0.1)):
                return False

        return False

    # =====================================
    # PLAY RECORDING
    # =====================================

    def play(self, stop_event=None):

        if not self.actions:

            print("No actions found!")
            return

        if stop_event is None:
            stop_event = threading.Event()

        print("\nPlayback starts in 5 seconds.")
        print("Keep the target application OPEN.")
        print("Move mouse to top-left corner for emergency stop.")

        if not self.wait_interruptibly(5, stop_event):

            print("Playback cancelled.")
            return

        previous_time = 0

        for index, action in enumerate(self.actions):

            if stop_event.is_set():

                print("Playback stopped.")
                return

            current_time = action.get("time", previous_time)

            delay = max(0, current_time - previous_time)

            if delay > 0:

                if not self.wait_interruptibly(delay, stop_event):

                    print("Playback stopped.")
                    return

            if stop_event.is_set():
                return

            try:

                action_type = action.get("type")

                # MOUSE MOVE

                if action_type == "move":

                    pyautogui.moveTo(
                        action["x"],
                        action["y"]
                    )

                # MOUSE CLICK

                elif action_type == "click":

                    button = action["button"].replace(
                        "Button.",
                        ""
                    )

                    pyautogui.click(
                        action["x"],
                        action["y"],
                        button=button
                    )

                # MOUSE SCROLL

                elif action_type == "scroll":

                    pyautogui.moveTo(
                        action["x"],
                        action["y"]
                    )

                    pyautogui.scroll(
                        action["dy"]
                    )

                # KEYBOARD PRESS

                elif action_type == "key_press":

                    key = action["key"]

                    if key.startswith("Key."):
                        key = key.replace("Key.", "")

                    pyautogui.press(key)

                if (index + 1) % 10 == 0:

                    print(
                        f"Progress: {index + 1}/{len(self.actions)}"
                    )

            except pyautogui.FailSafeException:

                print("\nEmergency Stop Activated!")

                stop_event.set()
                return

            except Exception as error:

                print(
                    f"Action {index + 1} failed: {error}"
                )

            previous_time = current_time

        if not stop_event.is_set():

            print("\nPlayback completed successfully!")


# =====================================
# DIRECT TEST
# =====================================

if __name__ == "__main__":

    player = AutoPilotPlayer()

    recordings_dir = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "recordings"
    )

    os.makedirs(recordings_dir, exist_ok=True)

    files = sorted([
        filename
        for filename in os.listdir(recordings_dir)
        if filename.endswith(".json")
    ])

    if not files:

        print("No recordings found!")
        exit()

    print("\nAVAILABLE RECORDINGS")

    for index, filename in enumerate(files):
        print(f"{index + 1}. {filename}")

    try:

        choice = int(input("\nSelect recording: "))

        if choice < 1 or choice > len(files):

            print("Invalid selection!")
            exit()

        filepath = os.path.join(
            recordings_dir,
            files[choice - 1]
        )

        if player.load_recording(filepath):
            player.play(threading.Event())

    except KeyboardInterrupt:

        print("\nPlayback stopped.")

    except ValueError:

        print("Enter a valid number.")