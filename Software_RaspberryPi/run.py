from flask import Flask, render_template, Response, request
import json
import cv2
import logging

from Pi_control import Control_Car

control = Control_Car()

app = Flask(__name__)
camera = cv2.VideoCapture(0)
camera.set(cv2.CAP_PROP_FRAME_WIDTH, 480)
camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 640)

@app.route('/', methods=["GET"])
def main_page():
    return render_template('main.html')

@app.route('/phone', methods=["GET"])
def index():
    acc_val = request.args.get('ACC', type=int)
    str_val = request.args.get('STR', type=int)
    fla_val = request.args.get('FLA', type=int)
    roten_val = request.args.get('ROT', type=int)	 
    #val = request.args.get('ACC')
    logging.warning("test")
    #logging.warning(val)
    logging.warning(acc_val)
    logging.warning(str_val)
    logging.warning(fla_val)
    if acc_val is not None :
	    control.control(acc_val, str_val, roten_val)
    return render_template('phone_control.html')

@app.route('/vr_mode', methods=["GET"])
def vr_mode():
    acc_val = request.args.get('ACC', type=int)
    str_val = request.args.get('STR', type=int)
    fla_val = request.args.get('FLA', type=int)
    roten_val = request.args.get('ROT', type=int)	 
    logging.warning("test")
    logging.warning(acc_val)
    logging.warning(str_val)
    logging.warning(fla_val)
    if acc_val is not None :
	    control.control(acc_val, str_val, roten_val)
    return render_template('vr_mode.html')

@app.route('/joystick_mode', methods=["GET"])
def joy_mode():
    acc_val = request.args.get('ACC', type=int)
    str_val = request.args.get('STR', type=int)
    fla_val = request.args.get('FLA', type=int)
    roten_val = request.args.get('ROT', type=int)	 
    logging.warning("test")
    logging.warning(acc_val)
    logging.warning(str_val)
    logging.warning(fla_val)
    if acc_val is not None :
	    control.control(acc_val, str_val, roten_val)
    return render_template('joystick_mode.html')

@app.route('/b')
def idx2():
    return 'hello world'

@app.route('/streaming')
def streaming_cam():
    return Response(gen_frame(), mimetype='multipart/x-mixed-replace; boundary=frame')
def gen_frame():
    while True:
        success, frame = camera.read()
        if not success:
            break
        else:
            ret, buffer = cv2.imencode('.jpg',frame)
            frame = buffer.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')  # concat frame one by one and show result

if __name__ == '__main__':
    app.run(host='192.168.5.1', port=5000)
