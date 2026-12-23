"""Ask the laptop for a photo from the camera inside the box.

The laptop and this page do not see each other directly, so both use the free
message service ntfy.sh: this page sends "take a photo", and the laptop answers
with the photo, temperature and humidity (see src/capture/remote_camera.py on
the laptop). Only box photos and readings pass through it, never visitors' photos.
"""
import json
import os
import secrets
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

SERVER = os.environ.get("NTFY_SERVER", "https://ntfy.sh")
ASK, ANSWER = "eternity-box-b3beb1bb8409-ask", "eternity-box-b3beb1bb8409-answer"
WAIT_S = 30


@dataclass
class BoxPhoto:
    photo: bytes | None = None
    temp: float | None = None
    hum: float | None = None
    problem: str | None = None


def take_box_photo() -> BoxPhoto:
    ask_id = secrets.token_hex(6)
    end = time.monotonic() + WAIT_S
    try:
        # Listen first, then ask, so the answer cannot be missed.
        with urllib.request.urlopen(f"{SERVER}/{ANSWER}/json", timeout=WAIT_S) as answers:
            for line in answers:
                event = json.loads(line)
                if event["event"] == "open":
                    urllib.request.urlopen(f"{SERVER}/{ASK}", data=ask_id.encode(), timeout=10).close()
                elif event["event"] == "message":
                    try:
                        info = json.loads(event.get("message", ""))
                    except ValueError:
                        continue
                    if isinstance(info, dict) and info.get("id") == ask_id:
                        if info.get("problem"):
                            return BoxPhoto(problem=str(info["problem"])[:200])
                        url = event["attachment"]["url"]
                        if not url.startswith(SERVER + "/file/"):
                            continue
                        with urllib.request.urlopen(url, timeout=15) as r:
                            return BoxPhoto(r.read(2_000_000), info.get("t"), info.get("h"))
                if time.monotonic() > end:
                    break
    except urllib.error.HTTPError as e:
        if e.code == 429:
            return BoxPhoto(problem="Too many requests right now. Wait a minute and try again.")
        return BoxPhoto(problem="The connection to the box failed. Try again.")
    except (OSError, ValueError, KeyError):
        pass
    return BoxPhoto(problem="The box camera is not connected right now. "
                            "You can still use the phone camera.")
