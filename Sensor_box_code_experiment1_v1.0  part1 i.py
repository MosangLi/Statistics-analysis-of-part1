'''
==========================================================================
MPHY0044 - REACTION TIME LAB

Aim of the code:
Run experiment 1 as defined in the lab handout
Pilar's notes: It works. It is easy to define how many stimulus or ticks we
want to have, but it gives "holes" in the data.
=========================================================================
'''

# Import libraries
#====================
from time import sleep_ms, ticks_ms, ticks_diff
from random import randint
from machine import Pin, ADC
from os import listdir

# Define general variables
# ============================
N_blocks = 5 # Number of blocks for one volunteer
N_trials_per_block = 20 # Number of red LED triggers in each block
N_stimulus1 = N_blocks * N_trials_per_block # 100 triggers in total
delta_t = 10 # Target time between readings, in milliseconds
response_window = 1500 # Time for which the red LED stays ON, in milliseconds
N_data_per_cycle = response_window // delta_t # 150 planned readings per trigger
foreperiod_min = 2000 # Shortest random wait before the red LED, in milliseconds
foreperiod_max = 4500 # Longest random wait before the red LED, in milliseconds
block_rest = 5000 # Rest between blocks, in milliseconds
time_start= ticks_ms() # Time at the start of running the code
F_threshold = 50 # Threshold that indicates when a force sensor has been touched (obtained from earlier)

#Define temporal variables


#Define the LEDs and force sensors according to their pin numbers
# ===============================================
#LEDs start from left to right (LEDs 1-4) and then the LED in the second row (LED5).
# Force sensors start from left to right (sensor 1-4).

led1 = Pin(10, Pin.OUT)  # Colour = Red
led2 = Pin(9, Pin.OUT)  # Colour = Yellow
led3 = Pin(26, Pin.OUT)  # Colour = Green
led4 = Pin(25, Pin.OUT)  # Colour = Blue
led5 = Pin(27, Pin.OUT)   # Colour = White

# ADC force sensors, from the Analogue to Digital pins (IN order).
sensor1 = ADC(Pin(35))
sensor2 = ADC(Pin(39))
sensor3 = ADC(Pin(34))
sensor4 = ADC(Pin(36))

# Create a new results file on the ESP32 before starting the countdown.
files = listdir()
run = 1
while f"simple_rt_{run:02d}.csv" in files:
    run += 1
filename = f"simple_rt_{run:02d}.csv"
with open(filename, "w") as output:
    output.write("trial,pressed,reaction_time_ms\n")
print("Saving trial results to", filename)

# Controlling the LEDs : Count down from 4
# =========================================
#Note:
#LED.value(0) sets the LED to OFF
#LED.value(1) sets the LED to ON

# Set all LEDs to OFF
led1.value(0)
led2.value(0)
led3.value(0)
led4.value(0)
led5.value(0)
sleep_ms(1000) #delay of 1000ms = 1s

# Set up count down for data recording. LEDs 1 to 4 switch ON one at the time 
# in intervals of 1 second. Then LED 5 goes ON, and the recording start.

led1.value(1)
sleep_ms(1000)
led2.value(1)
sleep_ms(1000)
led3.value(1)
sleep_ms(1000)
led4.value(1)
sleep_ms(1000)


led1.value(0)
led2.value(0)
led3.value(0)
led4.value(0)
led5.value(1) #Indicate that recording starts by switching LED5 ON
sleep_ms(1000)


# Experimental protocol for data collection
# ==========================================

#Set up temporal variables
time_of_trigger = 0 # Time at which a trigger occurs (LED1 turns ON)
time_of_reaction = 0 # Time at which the reaction occurs (volunteer first touches sensor 1)
reaction_time = 0 # Time from trigger to start of reaction


# Main loop, running data collection for the desired number of ticks in sensor 1 (N_ticks1)
time_led_off = ticks_ms() # Start the first random wait after the countdown
for n in range(1, N_stimulus1+1):
    tick_ON = False # Binary parameter. Indicates if the sensor 1 has been touched (value =TRUE) or not (value =FALSE). In every iteration we start it as FALSE
    
    samples = []
    pause = randint(foreperiod_min, foreperiod_max) # Draw a fresh delay for each trial
    if n > 1 and (n - 1) % N_trials_per_block == 0:
        pause += block_rest # Extra rest before the first trial of the next block
    wait = pause - ticks_diff(ticks_ms(), time_led_off)
    if wait > 0:
        sleep_ms(wait)
    previous_value = sensor1.read() # A held press must be released before it counts again
    led1.value(1) # This is the triger for the volunteer to press the sensor 1
    trigger_tick = ticks_ms()
    time_of_trigger = ticks_diff(trigger_tick, time_start) # Time at which the trigger took place
    
    # Second loop for data collection
    for i in range(1, N_data_per_cycle + 1):
        # Aim for 0, 10, 20, ... ms from the trigger, allowing for processing time.
        planned_time = (i - 1) * delta_t
        wait = planned_time - ticks_diff(ticks_ms(), trigger_tick)
        if wait > 0:
            sleep_ms(wait)
        elif wait <= -delta_t:
            continue # This sampling slot has already passed

        sensor1_value = sensor1.read() # Read sensor value
        now = ticks_ms()
        if ticks_diff(now, trigger_tick) >= response_window:
            break
        timestamp = ticks_diff(now, time_start) # Time since the start of the code (ms)
        samples.append((i, timestamp, sensor1_value, led1.value()))

        # Check if the sensor has been touched for first time since the trigger,
        # and record the time when this happened
        #------------------------------------------------------------------------------
        if previous_value < F_threshold <= sensor1_value and not tick_ON:
            time_of_reaction = timestamp
            reaction_time = time_of_reaction - time_of_trigger
            tick_ON = True
        previous_value = sensor1_value
        #------------------------------------------------------------------------------

    wait = response_window - ticks_diff(ticks_ms(), trigger_tick)
    if wait > 0:
        sleep_ms(wait)
    led1.value (0)
    time_led_off = ticks_ms()

    # Close the file after each trial, before printing the raw samples.
    # An empty reaction time means no press was detected in the response window.
    with open(filename, "a") as output:
        rt_ms = reaction_time if tick_ON else ""
        output.write(f"{n},{int(tick_ON)},{rt_ms}\n")

    # Format data string to record data. Print after sampling to keep the 10 ms timing.
    #------------------------------------------
    # One row of data contains: (N_cycle, i or datapoint, timestamp, Sensor1, Led1)
    for i, timestamp, sensor1_value, led_value in samples:
        data = (
            f"{n}, {i}, {timestamp}, {sensor1_value}, {led_value}"
        )
        print(data) #This prints the row of data in the Shell screen
    if tick_ON:
        print(f"Reaction time for trigger {n}= {reaction_time} ms")
    else:
        print(f"No response for trigger {n}")

#Indicate that recording stops
led5.value(0)
print(f"Saved {N_stimulus1} trials to {filename}")

