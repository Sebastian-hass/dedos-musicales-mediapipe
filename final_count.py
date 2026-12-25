import os
import sys
import time

import cv2
import mediapipe as mp
import pygame

mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils

pygame.mixer.init()

sounds = [
    pygame.mixer.Sound("#fa.wav"),  #.Indice. Izquierdo 0
    pygame.mixer.Sound("la.wav"), #.Medio. Izquierdo 1
    pygame.mixer.Sound("re.wav"),#.Anular. Izquierdo 2
    pygame.mixer.Sound("#do.wav"),  #.Indice.Derecho 3
    pygame.mixer.Sound("#sol.wav"),#.Medio.Derecho 4
    pygame.mixer. Sound("si.wav"), #.Anular . Derecho 5
]

def is_finger_down(landmarks, finger_tip, finger_mcp):
    """Check if a finger is down based on the position of the tip and MCP."""
    return landmarks[finger_tip].y > landmarks[finger_mcp].y

def open_camera():
    """Open the first camera that really delivers frames.

    On macOS the index order differs from Windows (e.g. an iPhone Continuity Camera can be
    index 0 and return no frames), so try each index with the native backend. Set the
    CAMERA_INDEX environment variable to force one.
    """
    backend = cv2.CAP_AVFOUNDATION if sys.platform == "darwin" else cv2.CAP_ANY
    forced = os.environ.get("CAMERA_INDEX")
    if forced is not None and not forced.strip().isdigit():
        sys.exit(f"CAMERA_INDEX must be a camera number, got {forced!r}")
    indices = [int(forced)] if forced is not None else range(MAX_CAMERAS)
    for index in indices:
        cap = cv2.VideoCapture(index, backend)
        if not cap.isOpened():
            continue
        # The camera returns empty frames while it warms up; an unusable one can block ~1 s per
        # read, so give each camera a time budget rather than a number of reads
        deadline = time.monotonic() + WARMUP_SECONDS
        while time.monotonic() < deadline:
            ret, frame = cap.read()
            # Some cameras (e.g. an idle Continuity Camera) deliver all-black frames: skip them,
            # unless the user chose this camera with CAMERA_INDEX (it may just be a dark room)
            if ret and (forced is not None or frame.mean() > MIN_BRIGHTNESS):
                print(f"Using camera {index}")
                return cap
            time.sleep(0.05)
        cap.release()
    sys.exit("No camera delivered frames. Check camera permissions or set CAMERA_INDEX.")

MAX_CAMERAS = 3
WARMUP_SECONDS = 3
MIN_BRIGHTNESS = 5  # mean pixel value (0-255) below which a frame counts as black
cap = open_camera()
# Seconds without a frame before closing. A time budget, not a count of reads, because an
# unusable camera can block ~1 s per read on macOS
MAX_NO_FRAME_SECONDS = 5

with mp_hands.Hands(min_detection_confidence=0.5, min_tracking_confidence=0.5, 
                    max_num_hands=2) as hands:
    finger_states = [False] * 6  # Track states for 6 fingers
    last_frame = time.monotonic()
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            # The camera can return empty frames for a moment: retry before giving up,
            # and keep handling the window so 'q' still closes it
            if time.monotonic() - last_frame > MAX_NO_FRAME_SECONDS:
                break
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
            continue
        last_frame = time.monotonic()

        frame = cv2.flip(frame, 1)
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = hands.process(rgb_frame)

        if results.multi_hand_landmarks:
            for h, hand_landmarks in enumerate(results.multi_hand_landmarks):
                mp_drawing.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)

                finger_tips = [8,12,16,20]
                finger_mcp = [5,9,13]

                for i in range(3):
                    finger_index = i + h*3
                    if is_finger_down(hand_landmarks.landmark, finger_tips[i], finger_mcp[i]):
                        if not finger_states[finger_index]:
                            sounds[finger_index].play()
                            finger_states[finger_index] = True
                    else:
                        finger_states[finger_index] = False


        cv2.imshow('Hand Tracking', frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

cap.release()
cv2.destroyAllWindows()