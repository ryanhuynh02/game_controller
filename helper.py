import serial
import pydirectinput
import time
import boto3
# ==========================================
# HARDWARE CONFIGURATION
# ==========================================
SERIAL_PORT = 'COM4'
BAUD_RATE = 115200

# ==========================================
# AWS SNS EMAIL CONFIGURATION
# ==========================================
AWS_ACCESS_KEY = ''
AWS_SECRET_KEY = ''
AWS_REGION = 'us-east-1' # Update if using a different AWS region

# Paste your copied ARN from Step 1 here!
SNS_TOPIC_ARN = 'arn:aws:sns:us-east-1:336805808821:PlaytimeAlerts' 
def send_playtime_email(minutes_played):
    """Logs into AWS SNS and pushes an email alert to your subscribed Topic."""
    print(f"\n[AWS] Connecting to cloud to send Email... ({minutes_played} minutes)")
    try:
        sns_client = boto3.client(
            'sns',
            aws_access_key_id=AWS_ACCESS_KEY,
            aws_secret_access_key=AWS_SECRET_KEY,
            region_name=AWS_REGION
        )
        
        message = (
            f"Hello Pilot,\n\n"
            f"Your Galaga hardware session has successfully ended.\n"
            f"Total playtime: {minutes_played} minutes.\n\n"
            f"Great job!"
        )
        
        response = sns_client.publish(
            TopicArn=SNS_TOPIC_ARN,
            Message=message,
            Subject='🎮 Galaga Playtime Log'
        )
        print("[AWS] Email Sent Successfully! Message ID:", response['MessageId'])
        
    except Exception as e:
        print(f"[AWS Error] Could not send message: {e}")

# ==========================================
# MAIN EXECUTION PIPELINE
# ==========================================
print(f"Connecting to CC3200 on {SERIAL_PORT}...")

try:
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0.1)
    print("Connected!")
    print("IMPORTANT: Close PuTTY before running this script.")
    print("Click inside Galaga after the 3 second countdown...")
except Exception as e:
    print(f"Error connecting: {e}")
    exit()

time.sleep(3)

# Key states
left_pressed = False
right_pressed = False
up_pressed = False
down_pressed = False

# AWS Session states
session_active = False
start_time = 0

while True:
    try:
        line = ser.readline().decode('utf-8', errors='ignore').strip()

        if not line:
            continue

        print("RX:", line)

        # --------------------------------------------------
        # JOYSTICK: X and Y axes
        # --------------------------------------------------
        if "Scaled X:" in line and "Scaled Y:" in line:
            try:
                val_x = int(line.split("Scaled X:")[1].split("|")[0].strip())
                val_y = int(line.split("Scaled Y:")[1].strip())

                # X Axis: Left / Right
                if val_x > 200:
                    if not left_pressed:
                        pydirectinput.keyDown("left")
                        left_pressed = True
                    if right_pressed:
                        pydirectinput.keyUp("right")
                        right_pressed = False

                elif val_x < 50:
                    if not right_pressed:
                        pydirectinput.keyDown("right")
                        right_pressed = True
                    if left_pressed:
                        pydirectinput.keyUp("left")
                        left_pressed = False

                else:
                    if left_pressed:
                        pydirectinput.keyUp("left")
                        left_pressed = False
                    if right_pressed:
                        pydirectinput.keyUp("right")
                        right_pressed = False

                # Y Axis: Up / Down
                if val_y < 50:
                    if not up_pressed:
                        pydirectinput.keyDown("up")
                        up_pressed = True
                    if down_pressed:
                        pydirectinput.keyUp("down")
                        down_pressed = False

                elif val_y > 200:
                    if not down_pressed:
                        pydirectinput.keyDown("down")
                        down_pressed = True
                    if up_pressed:
                        pydirectinput.keyUp("up")
                        up_pressed = False

                else:
                    if up_pressed:
                        pydirectinput.keyUp("up")
                        up_pressed = False
                    if down_pressed:
                        pydirectinput.keyUp("down")
                        down_pressed = False

            except Exception as e:
                print("Parse error:", e)

        # --------------------------------------------------
        # BUTTONS & AWS CLOCK TRIGGERS
        # --------------------------------------------------
        elif "Button 1 Pressed!" in line:
            print("FIRE DOWN")
            pydirectinput.keyDown("x")

        elif "Button 1 Released!" in line:
            print("FIRE UP")
            pydirectinput.keyUp("x")

        elif "Button 2 Pressed!" in line:
            print("START DOWN")
            pydirectinput.keyDown("enter")
            
            # --- AWS: START THE SESSION CLOCK ONCE ---
            if not session_active:
                start_time = time.time()
                session_active = True
                print("\n=========================================")
                print("[AWS] TIMER STARTED: Good luck, pilot!")
                print("=========================================\n")

        elif "Button 2 Released!" in line:
            print("START UP")
            pydirectinput.keyUp("enter")

    # --------------------------------------------------
    # SHUTDOWN & AWS EMAIL FIRING (CTRL + C)
    # --------------------------------------------------
    except KeyboardInterrupt:
        print("\nExiting and cleaning up keys...")
        
        # --- AWS: STOP THE CLOCK AND SEND THE EMAIL ---
        if session_active:
            end_time = time.time()
            total_seconds = end_time - start_time
            total_minutes = round(total_seconds / 60.0, 2)
            print(f"\n[AWS] Finalizing session. Total playtime: {total_minutes} minutes.")
            send_playtime_email(total_minutes)
        else:
            print("\n[AWS] No game session was tracked.")

        ser.close()

        # Release any stuck keys so your computer doesn't keep typing them
        if left_pressed:
            pydirectinput.keyUp("left")
        if right_pressed:
            pydirectinput.keyUp("right")
        if up_pressed:
            pydirectinput.keyUp("up")
        if down_pressed:
            pydirectinput.keyUp("down")
            
        break

    except Exception as e:
        print("Error:", e)