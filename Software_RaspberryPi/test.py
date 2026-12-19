from threading import Lock, Thread
from time import monotonic, sleep

import cv2
from flask import Flask, Response, jsonify, render_template, request
import logging

from Pi_control import Control_Car

control = Control_Car()
logging.basicConfig(level=logging.WARNING)

app = Flask(__name__)
camera = cv2.VideoCapture(0)
camera.set(cv2.CAP_PROP_FRAME_WIDTH, 480)
camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 640)
camera.set(cv2.CAP_PROP_FPS, 15)
camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)

CONTROL_TIMEOUT_SECONDS = 0.75
NEUTRAL_COMMAND = {"ACC": 5, "STR": 5, "FLA": 0, "ROT_EN": 0}
control_state = NEUTRAL_COMMAND.copy()
control_lock = Lock()
last_command_at = monotonic()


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
    frame_interval = 1 / 15
    while True:
        frame_started = monotonic()
        success, frame = camera.read()
        if not success:
            sleep(0.1)
            continue

        frame = cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)
        height, width = frame.shape[:2]
        if width > 640:
            frame = cv2.resize(frame, (640, int(height * 640 / width)))

        success, buffer = cv2.imencode(
            '.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 60]
        )
        if success:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')

        remaining = frame_interval - (monotonic() - frame_started)
        if remaining > 0:
            sleep(remaining)


if __name__ == '__main__':
    Thread(target=watchdog_loop, daemon=True).start()
    try:
        app.run(host='0.0.0.0', threaded=True, use_reloader=False)
    finally:
        camera.release()






