import RPi.GPIO as GPIO
import pigpio
import logging

PIN_MOTOR_PWM1 = 13
PIN_MOTOR_PWM2 = 19
PIN_SERVO_STR = 18

FREQUENCY_MOTOR_PWM = 1000
FREQUENCY_MOTOR_STR = 70

class Control_Car:
	def __init__(self) :
		GPIO.setmode(GPIO.BCM)
		#GPIO.setup(PIN_MOTOR_PWM1, GPIO.OUT)
		#GPIO.setup(PIN_MOTOR_PWM2, GPIO.OUT)
		#GPIO.setup(PIN_SERVO_STR, GPIO.OUT)
		self.motor_pwm1 = pigpio.pi()
		self.motor_pwm2 = pigpio.pi()
		self.steering_pwm = pigpio.pi()
		self.motor_pwm1.hardware_PWM(PIN_MOTOR_PWM1, FREQUENCY_MOTOR_STR, 0)
		self.motor_pwm2.hardware_PWM(PIN_MOTOR_PWM2, FREQUENCY_MOTOR_STR, 0)
		self.motor_pwm1.set_PWM_range(PIN_MOTOR_PWM1, 100)
		self.motor_pwm2.set_PWM_range(PIN_MOTOR_PWM2, 100)
		#self.motor_pwm1 = GPIO.PWM(PIN_MOTOR_PWM1, FREQUENCY_MOTOR_PWM)
		#self.motor_pwm2 = GPIO.PWM(PIN_MOTOR_PWM2, FREQUENCY_MOTOR_PWM)
		#self.steering_pwm = GPIO.PWM(PIN_SERVO_STR, FREQUENCY_MOTOR_STR)
		#self.motor_pwm1.start(100)
		#self.motor_pwm2.start(100)
		#self.steering_pwm.start(5)
		#self.steering_pwm.hardware_PWM(PIN_SERVO_STR, FREQUENCY_MOTOR_STR, 50000)
		#self.steering_pwm.set_PWM_range(PIN_SERVO_STR, 256)
		logging.warning("init Done")
		print("initialization")

	def control(self, motor, steering, rotation) : 
		if motor == 5 : 
			#self.motor_pwm1.ChangeDutyCycle(0)
			#self.motor_pwm2.ChangeDutyCycle(0)
			self.motor_pwm1.set_PWM_dutycycle(PIN_MOTOR_PWM1, 0)
			self.motor_pwm2.set_PWM_dutycycle(PIN_MOTOR_PWM2, 0)
			logging.warning(motor)
		elif motor < 5 :
			#self.motor_pwm1.ChangeDutyCycle(abs((motor-5) *25))
			#self.motor_pwm2.ChangeDutyCycle(0)
			self.motor_pwm1.set_PWM_dutycycle(PIN_MOTOR_PWM1, abs((motor-5)*25))
			self.motor_pwm2.set_PWM_dutycycle(PIN_MOTOR_PWM2, 0)
			logging.warning(motor)
		else :
			#self.motor_pwm1.ChangeDutyCycle(0)
			#self.motor_pwm2.ChangeDutyCycle(abs((motor-5) * 25))
			self.motor_pwm1.set_PWM_dutycycle(PIN_MOTOR_PWM1, 0)
			self.motor_pwm2.set_PWM_dutycycle(PIN_MOTOR_PWM2, abs((motor-5) * 25))
			logging.warning(motor)
		#self.steering_pwm.ChangeDutyCycle(steering/9*10)
		#str_val = int( ( (steering-1)/8 )*1900 + 650 )
		str_val = int( ( (steering-5)/8 )*1800 + 1600 )
		#self.steering_pwm.set_PWM_dutycycle(PIN_SERVO_STR, str_value )
		#self.steering_pwm.hardware_PWM(PIN_SERVO_STR, str_value)
		self.steering_pwm.set_servo_pulsewidth(PIN_SERVO_STR, str_val)
		logging.warning(str_val)

