import tkinter as tk
import serial
import threading

# Global variables to track score
left_score = 0
right_score = 0

# Set up serial communication (adjust the COM port as needed)
SERIAL_PORT = '/dev/ttyUSB0'  # For Linux/Mac, adjust to "COMx" on Windows
BAUD_RATE = 115200

# Initialize Serial Port
ser = serial.Serial(SERIAL_PORT, BAUD_RATE)

# Function to handle serial data from ESP32
def read_serial_data():
    global left_score, right_score
    while True:
        if ser.in_waiting > 0:
            data = ser.readline().decode('utf-8').strip()
            print(f"Received: {data}")

            if data == "hit_left":
                left_score += 1
                update_score()
            elif data == "hit_right":
                right_score += 1
                update_score()

# Function to update score display
def update_score():
    label_score.config(text=f"Left: {left_score}  |  Right: {right_score}")

# Manual Score Update (keyboard inputs)
def keypress(event):
    global left_score, right_score
    if event.keysym == 'Left':
        left_score += 1
        update_score()
    elif event.keysym == 'Right':
        right_score += 1
        update_score()
    elif event.keysym == 'space':
        left_score = 0
        right_score = 0
        update_score()

# Set up the Tkinter GUI
root = tk.Tk()
root.title("Fencing Scoreboard")
root.geometry("400x200")

label_score = tk.Label(root, text=f"Left: {left_score}  |  Right: {right_score}", font=("Helvetica", 24))
label_score.pack(pady=40)

# Bind keyboard events to update score
root.bind("<Left>", keypress)
root.bind("<Right>", keypress)
root.bind("<space>", keypress)

# Start the serial reading thread
thread = threading.Thread(target=read_serial_data, daemon=True)
thread.start()

# Start the Tkinter GUI
root.mainloop()
