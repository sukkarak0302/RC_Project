from threading import Condition, Event, Lock, Thread
from time import monotonic, sleep

import cv2
from flask import Flask, Response, jsonify, render_template, request
import logging

from Pi_control import Control_Car

control = Control_Car()
logging.basicConfig(level=logging.INFO)

app = Flask(__name__)
camera = cv2.VideoCapture(0)
camera.set(cv2.CAP_PROP_FRAME_WIDTH, 480)
camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 640)
camera.set(cv2.CAP_PROP_FPS, 15)
camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
CAMERA_STREAM_WIDTH = 480
JPEG_QUALITY = 45
FRAME_INTERVAL_SECONDS = 1 / 15
# Keep only the newest encoded frame so slow clients do not build up a backlog.
capture_condition = Condition()
capture_stop = Event()
latest_jpeg = None
latest_frame_at = 0.0
latest_frame_sequence = 0
latest_read_ms = 0.0
latest_process_encode_ms = 0.0

CONTROL_TIMEOUT_SECONDS = 0.75
NEUTRAL_COMMAND = {"ACC": 5, "STR": 5, "FLA": 0, "ROT_EN": 0}
control_state = NEUTRAL_COMMAND.copy()
control_lock = Lock()
last_command_at = monotonic()

# Camera drivers may not honor the requested capture settings.
logging.info(
    "Camera requested 480x640 at 15 FPS; reported %.0fx%.0f at %.1f FPS",
    camera.get(cv2.CAP_PROP_FRAME_WIDTH),
    camera.get(cv2.CAP_PROP_FRAME_HEIGHT),
    camera.get(cv2.CAP_PROP_FPS),
)


def get_control_state():
    """Return the latest command, or neutral values after the heartbeat expires."""
    global last_command_at
    with control_lock:
        if monotonic() - last_command_at > CONTROL_TIMEOUT_SECONDS:
            control_state.update(NEUTRAL_COMMAND)
        return control_state.copy()


def watchdog_loop():
    global last_command_at
    while True:
        with control_lock:
            if monotonic() - last_command_at > CONTROL_TIMEOUT_SECONDS:
                control_state.update(NEUTRAL_COMMAND)
        sleep(0.05)


@app.route('/')
def index():
    return render_template('main.html')

@app.route('/phone', methods=["GET"])
def play():
    return render_template('phone_control.html')

@app.route('/api/command', methods=['GET', 'POST'])
def command():
    global last_command_at
    values = request.get_json(silent=True) if request.method == 'POST' else request.args
    if values:
        try:
            new_command = {
                "ACC": int(values["ACC"]),
                "STR": int(values["STR"]),
                "FLA": int(values["FLA"]),
                "ROT_EN": int(values["ROT_EN"]),
            }
        except (KeyError, TypeError, ValueError):
            return jsonify({"error": "Expected ACC, STR, FLA, and ROT_EN values"}), 400

        if not (1 <= new_command["ACC"] <= 9 and 1 <= new_command["STR"] <= 9
                and new_command["FLA"] in (0, 1) and new_command["ROT_EN"] in (0, 1)):
            return jsonify({"error": "Command values are out of range"}), 400

        control.control(new_command["ACC"], new_command["STR"], new_command["ROT_EN"])

        with control_lock:
            control_state.update(new_command)
            last_command_at = monotonic()

        logging.warning(
            "Control command: ACC=%d STR=%d FLA=%d ROT_EN=%d",
            new_command["ACC"],
            new_command["STR"],
            new_command["FLA"],
            new_command["ROT_EN"],
        )

    return jsonify(get_control_state())


@app.route('/streaming')
def streaming_cam():
    return Response(
        gen_frame(),
        mimetype='multipart/x-mixed-replace; boundary=frame',
        headers={"Cache-Control": "no-store, no-cache, must-revalidate", "Pragma": "no-cache"},
    )


def gen_frame():
    global latest_frame_sequence
    last_sequence = 0
    stats_started = monotonic()
    sample_count = 0
    read_ms_total = 0.0
    process_encode_ms_total = 0.0
    frame_age_ms_total = 0.0

    while True:
        with capture_condition:
            # Wait for a new frame; sequence tracking lets slow clients skip stale frames.
            capture_condition.wait_for(
                lambda: latest_frame_sequence > last_sequence or capture_stop.is_set(),
                timeout=1.0,
            )
            if capture_stop.is_set():
                return
            if latest_frame_sequence == last_sequence or latest_jpeg is None:
                continue

            last_sequence = latest_frame_sequence
            jpeg = latest_jpeg
            captured_at = latest_frame_at
            read_ms = latest_read_ms
            process_encode_ms = latest_process_encode_ms

        # This server-side age does not include network delivery or browser rendering.
        frame_age_ms = (monotonic() - captured_at) * 1000
        sample_count += 1
        read_ms_total += read_ms
        process_encode_ms_total += process_encode_ms
        frame_age_ms_total += frame_age_ms

        if monotonic() - stats_started >= 5:
            logging.info(
                "Camera stream averages (ms): read=%.1f process+encode=%.1f "
                "frame_age_at_send=%.1f over %d frames",
                read_ms_total / sample_count,
                process_encode_ms_total / sample_count,
                frame_age_ms_total / sample_count,
                sample_count,
            )
            stats_started = monotonic()
            sample_count = 0
            read_ms_total = 0.0
            process_encode_ms_total = 0.0
            frame_age_ms_total = 0.0

        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + jpeg + b'\r\n')


def capture_loop():
    global latest_jpeg, latest_frame_at, latest_frame_sequence
    global latest_read_ms, latest_process_encode_ms

    capture_error_reported = False
    encode_error_reported = False
    # Capture independently of client writes so a slow stream cannot block the camera.
    while not capture_stop.is_set():
        frame_started = monotonic()
        read_started = monotonic()
        success, frame = camera.read()
        captured_at = monotonic()
        read_ms = (captured_at - read_started) * 1000
        if not success:
            if not capture_error_reported:
                logging.warning("Camera frame capture failed")
                capture_error_reported = True
            sleep(0.1)
            continue

        capture_error_reported = False
        process_started = monotonic()
        frame = cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)
        height, width = frame.shape[:2]
        if width > CAMERA_STREAM_WIDTH:
            frame = cv2.resize(
                frame,
                (CAMERA_STREAM_WIDTH, int(height * CAMERA_STREAM_WIDTH / width)),
            )

        success, buffer = cv2.imencode(
            '.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY]
        )
        process_encode_ms = (monotonic() - process_started) * 1000
        if not success:
            if not encode_error_reported:
                logging.warning("Camera frame JPEG encoding failed")
                encode_error_reported = True
            continue

        encode_error_reported = False
        with capture_condition:
            latest_jpeg = buffer.tobytes()
            latest_frame_at = captured_at
            latest_read_ms = read_ms
            latest_process_encode_ms = process_encode_ms
            latest_frame_sequence += 1
            capture_condition.notify_all()

        # Limit the stream rate while always publishing the most recent frame.
        remaining = FRAME_INTERVAL_SECONDS - (monotonic() - frame_started)
        if remaining > 0:
            sleep(remaining)


if __name__ == '__main__':
    Thread(target=capture_loop, daemon=True).start()
    Thread(target=watchdog_loop, daemon=True).start()
    try:
        app.run(host='0.0.0.0', threaded=True, use_reloader=False)
    finally:
        capture_stop.set()
        with capture_condition:
            capture_condition.notify_all()
        camera.release()






