# ==========================================================================
# MPHY0044 - PART 1, EXPERIMENT 1: SIMPLE REACTION TIME
# Adapted from the lecturer-provided Sensor_box_code_experiment1_v2.2.py
#
# AGREED EXPERIMENTAL SETTINGS
#   100 trials total: 5 blocks x 20 trials
#   Stimulus: red LED (LED1)
#   Response: Sensor 1
#   Force threshold: 50 (fixed)
#   Target sampling interval: 10 ms
#   Maximum response window: 1500 ms
#   Fixed inter-stimulus gap: 700 ms
#   Random foreperiod: 2000-4500 ms
#   Rest between blocks: 5000 ms
#
# OUTPUT FILES
#   experiment1_raw_data.csv       - sample-by-sample readings
#   experiment1_trial_results.csv  - one summary row per trial
#
# IMPORTANT:
#   The actual sampling interval may be longer than 10 ms because ADC
#   reading and writing the CSV file take time. Elapsed_ms is recorded for
#   every sample so the actual timing can be checked during analysis.
# ==========================================================================

from time import sleep_ms, ticks_ms, ticks_diff
from machine import Pin, ADC
import random


# 1. EXPERIMENTAL SETTINGS
# --------------------------------------------------------------------------

N_trials = 100
N_blocks = 5
trials_per_block = 20

delta_t = 10
F_threshold = 50

response_window = 1500
inter_stimulus_gap = 700
rest_between_blocks = 5000

min_foreperiod = 2000
max_foreperiod = 4500

if N_blocks * trials_per_block != N_trials:
    raise ValueError("N_trials must equal N_blocks * trials_per_block")


# 2. HARDWARE SETUP - PIN ASSIGNMENTS FROM THE TEACHER'S ORIGINAL CODE
# --------------------------------------------------------------------------

# LEDs
led1 = Pin(10, Pin.OUT)   # Red
led2 = Pin(9, Pin.OUT)    # Yellow
led3 = Pin(26, Pin.OUT)   # Green
led4 = Pin(25, Pin.OUT)   # Blue
led5 = Pin(27, Pin.OUT)   # White / recording indicator

# Force sensors
sensor1 = ADC(Pin(36))
sensor2 = ADC(Pin(39))
sensor3 = ADC(Pin(34))
sensor4 = ADC(Pin(35))

# Ensure all LEDs are OFF before starting
led1.value(0)
led2.value(0)
led3.value(0)
led4.value(0)
led5.value(0)

sleep_ms(1000)


# 3. OPEN OUTPUT FILES
# --------------------------------------------------------------------------

try:
    raw_file = open("experiment1_raw_data.csv", "w")
    results_file = open("experiment1_trial_results.csv", "w")

    raw_file.write(
        "Block,Trial,Sample,Elapsed_ms,Phase,"
        "Sensor1_value,LED1,Event\n"
    )
    results_file.write(
        "Block,Trial,Foreperiod_ms,Reaction_Time_ms,"
        "Response_Status,Anticipations\n"
    )

except OSError:
    print("Could not open output file(s). Check ESP32 storage.")
    raise


# 4. COUNTDOWN - RETAINED FROM THE TEACHER'S CODE
# --------------------------------------------------------------------------

print("Experiment will start soon.")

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
led5.value(1)

print("Recording starts. Get ready.")
time_start = ticks_ms()


# 5. RAW-DATA HELPER
# --------------------------------------------------------------------------

sample_number = 0

def record_raw(block_number, trial_number, phase,
               sample_time, sensor_value, event):
    """Write one sensor reading using the time captured at the sample."""
    elapsed = ticks_diff(sample_time, time_start)

    row = "{},{},{},{},{},{},{},{}".format(
        block_number,
        trial_number,
        sample_number,
        elapsed,
        phase,
        sensor_value,
        led1.value(),
        event
    )
    raw_file.write(row + "\n")


def read_and_record(block_number, trial_number, phase, event="NONE"):
    """Read Sensor 1, timestamp that reading, and save it to the raw file."""
    global sample_number
    sample_time = ticks_ms()
    sensor_value = sensor1.read()
    sample_number += 1
    record_raw(
        block_number, trial_number, phase,
        sample_time, sensor_value, event
    )
    return sample_time, sensor_value


# 6. MAIN EXPERIMENT
# --------------------------------------------------------------------------

total_valid_trials = 0
total_anticipations = 0

# Any press during the 700 ms gap is assigned to the upcoming trial.
pending_gap_anticipations = 0

for block in range(1, N_blocks + 1):

    print("--------------------------------")
    print("Starting block", block)
    print("--------------------------------")

    for trial in range(1, trials_per_block + 1):

        total_valid_trials += 1
        trial_anticipations = pending_gap_anticipations
        pending_gap_anticipations = 0

        print("Preparing block", block, "trial", trial)

        led1.value(0)

        # A. Make sure Sensor 1 is released before the foreperiod.
        # This initial check is not counted as an anticipation.
        while True:
            sample_time, sensor_value = read_and_record(
                block, trial, "WAIT_FOR_RELEASE"
            )
            if sensor_value <= F_threshold:
                break
            sleep_ms(delta_t)

        # B. Random foreperiod.
        # If Sensor 1 is pressed before the red LED appears, record an
        # anticipation, wait for release, and restart the foreperiod.
        while True:

            foreperiod = random.randint(
                min_foreperiod, max_foreperiod
            )
            foreperiod_start = ticks_ms()
            anticipation_detected = False

            while ticks_diff(ticks_ms(), foreperiod_start) < foreperiod:

                sample_time, sensor_value = read_and_record(
                    block, trial, "FOREPERIOD"
                )

                if sensor_value > F_threshold:
                    record_raw(
                        block, trial, "FOREPERIOD",
                        sample_time, sensor_value, "ANTICIPATION"
                    )
                    trial_anticipations += 1
                    total_anticipations += 1
                    anticipation_detected = True

                    print(
                        "Anticipation detected - release Sensor 1; "
                        "the foreperiod will restart."
                    )

                    while True:
                        sample_time, sensor_value = read_and_record(
                            block, trial, "WAIT_FOR_RELEASE"
                        )
                        if sensor_value <= F_threshold:
                            break
                        sleep_ms(delta_t)

                    break

                sleep_ms(delta_t)

            if not anticipation_detected:
                break

        # C. Stimulus onset: switch ON the red LED and start timing.
        led1.value(1)
        t_trigger = ticks_ms()

        response_detected = False
        reaction_time = -1

        # D. Monitor Sensor 1 for up to 1500 ms.
        while ticks_diff(ticks_ms(), t_trigger) < response_window:

            sample_time, sensor_value = read_and_record(
                block, trial, "RESPONSE_WINDOW"
            )

            if sensor_value > F_threshold:
                reaction_time = ticks_diff(sample_time, t_trigger)
                response_detected = True

                # Mark the response event in the raw data.
                record_raw(
                    block, trial, sample_number,
                    sample_time, sensor_value, "RESPONSE"
                )
                break

            sleep_ms(delta_t)

        # E. Switch OFF the red LED immediately after response / timeout.
        led1.value(0)
        t_stimulus_off = ticks_ms()

        # F. Save one summary row for this trial.
        if response_detected:
            response_status = "Response"
            rt_to_save = reaction_time
            print(
                "Block", block, "Trial", trial,
                "Reaction time:", reaction_time, "ms"
            )
        else:
            response_status = "No response"
            rt_to_save = "NA"
            print(
                "Block", block, "Trial", trial,
                "No response within", response_window, "ms"
            )

        results_file.write(
            "{},{},{},{},{},{}\n".format(
                block,
                trial,
                foreperiod,
                rt_to_save,
                response_status,
                trial_anticipations
            )
        )

        # G. Fixed 700 ms inter-stimulus gap.
        # If the participant is still holding Sensor 1 after a response,
        # wait for release. A NEW press after release during the gap is
        # logged as an anticipation for the upcoming trial.
        if trial < trials_per_block:

            response_has_been_released = not response_detected

            while ticks_diff(ticks_ms(), t_stimulus_off) < inter_stimulus_gap:

                sample_time, sensor_value = read_and_record(
                    block, trial + 1, "INTER_STIMULUS_GAP"
                )

                if not response_has_been_released:
                    if sensor_value <= F_threshold:
                        response_has_been_released = True

                elif sensor_value > F_threshold:
                    pending_gap_anticipations += 1
                    total_anticipations += 1

                    # Mark this early press in the raw data as belonging
                    # to the upcoming trial.
                    record_raw(
                        block, trial + 1, sample_number,
                        sample_time, sensor_value, "GAP_ANTICIPATION"
                    )

                    print(
                        "Anticipation during the inter-stimulus gap "
                        "for the next trial."
                    )

                    # Wait for release; the 700 ms gap clock continues.
                    while True:
                        sample_time, sensor_value = read_and_record(
                            block, trial + 1, "WAIT_FOR_RELEASE"
                        )
                        if sensor_value <= F_threshold:
                            break
                        sleep_ms(delta_t)

                sleep_ms(delta_t)

        # Flush at the end of each trial to reduce risk of data loss.
        raw_file.flush()
        results_file.flush()

    print("Block", block, "completed.")

    # H. Rest between blocks (not after the final block).
    if block < N_blocks:
        print("Resting for 5 seconds.")
        sleep_ms(rest_between_blocks)


# 7. END EXPERIMENT
# --------------------------------------------------------------------------

led1.value(0)
led2.value(0)
led3.value(0)
led4.value(0)
led5.value(0)

raw_file.flush()
results_file.flush()
raw_file.close()
results_file.close()

print("--------------------------------")
print("Experiment completed.")
print("Valid trials:", total_valid_trials)
print("Total anticipations:", total_anticipations)
print("Raw data: experiment1_raw_data.csv")
print("Trial results: experiment1_trial_results.csv")
print("--------------------------------")
