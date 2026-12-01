"""MPHY0044 Part 1(ii) Recognition Reaction Time Experiment"""

# Use Pin to drive the LEDs and ADC to read the force sensor on the ESP32.
from machine import ADC, Pin
from os import listdir
from time import sleep_ms, ticks_ms, ticks_diff
import random

# Use the threshold measured on this box. A reading at or above it counts as a press.
F_threshold = 50
number_of_blocks = 5
trials_per_block = 20
total_trials = number_of_blocks * trials_per_block
gap_ms = 700
block_rest_ms = 5000

# Both target patterns require the same response: press Sensor 1.
targets = ("0101", "1011")

# Store the stimulus sequence on the device for reuse in later runs.
sequence_file = "recognition_sequence_100.txt"

if sequence_file in listdir():
    # Read comma-separated four-character strings so leading zeros are preserved.
    with open(sequence_file, "r") as f:
        patterns = f.read().strip().split(",")

else:
    # Start with 25 trials for each target.
    patterns = ["0101"] * 25 + ["1011"] * 25

    # The other 14 patterns are distractors. In 0000, all four LEDs are off.
    all_patterns = [
        "0000", "0001", "0010", "0011",
        "0100", "0110", "0111",
        "1000", "1001", "1010",
        "1100", "1101", "1110", "1111"
    ]

    # Draw 50 distractors with replacement, so the same pattern may appear more than once.
    for _ in range(50):
        index = random.randint(0, len(all_patterns) - 1)
        patterns.append(all_patterns[index])

    # Shuffle the 100 trials by swapping positions from right to left, then save the order.
    for i in range(len(patterns) - 1, 0, -1):
        j = random.randint(0, i)
        patterns[i], patterns[j] = patterns[j], patterns[i]

    with open(sequence_file, "w") as f:
        f.write(",".join(patterns))


# Print the loaded or generated order in the Shell and count target and distractor trials.
if len(patterns) != total_trials:
    raise ValueError("Expected 100 trials in recognition_sequence_100.txt")

print("Generated stimulus sequence:")

for i, pattern in enumerate(patterns, 1):
    print(i, pattern)

print("Total trials:", len(patterns))
print("0101 count:", patterns.count("0101"))
print("1011 count:", patterns.count("1011"))
print("Distractor count:", sum(
    1 for p in patterns if p not in targets
))


# Allow 1500 ms for a response and pause 10 ms between sensor polls.
window_ms = 1500
sample_interval_ms = 10


# The four top-row LEDs are red, yellow, green and blue from left to right. LED 5 is white.
led1 = Pin(10, Pin.OUT)
led2 = Pin(9, Pin.OUT)
led3 = Pin(26, Pin.OUT)
led4 = Pin(25, Pin.OUT)
led5 = Pin(27, Pin.OUT)

# This script reads Sensor 1 on GPIO 35. Only the top-row LEDs display stimulus patterns.
sensor1 = ADC(Pin(35))
leds = (led1, led2, led3, led4)
def show_pattern(pattern):
    """Display a four-bit pattern on the LEDs from left to right."""
    for led, bit in zip(leds, pattern):
        led.value(int(bit))


def classify(is_target, pressed):
    """Classify a trial using its target status and the recorded response."""
    if is_target:
        return "hit" if pressed else "miss"
    return "false_alarm" if pressed else "correct_rejection"


# Turn all LEDs off before starting.
led5.value(0)
show_pattern("0000")

# Find the first unused run number starting at 01 to preserve earlier CSV files.
files = listdir()
run = 1
while f"recognition_{run:02d}.csv" in files:
    run += 1

filename = f"recognition_{run:02d}.csv"
print("Saving to", filename)
print("Press Sensor 1 for 0101 or 1011. Release between trials.")
input("Press Enter when ready: ")

# Store one row per trial with the pattern, target and press flags, outcome and timings.
header = "trial,pattern,is_target,pressed,outcome,onset_ms,press_ms,latency_ms,block,trial_in_block"

with open(filename, "w") as output:
    output.write(header + "\n")
    start = ticks_ms()

    try:
        for trial, pattern in enumerate(patterns, 1):
            block = (trial - 1) // trials_per_block + 1
            trial_in_block = (trial - 1) % trials_per_block + 1
            # Use a 5-second rest before blocks 2 to 5, and the usual gap otherwise.
            if trial_in_block == 1 and block > 1:
                print("Rest before block", block)
                sleep_ms(block_rest_ms)
            else:
                sleep_ms(gap_ms)
            while sensor1.read() >= F_threshold:
                sleep_ms(sample_interval_ms)

            # Start timing just after displaying the pattern. None means no press has been detected.
            show_pattern(pattern)
            onset = ticks_ms()
            first_press = None

            # Poll during both target and distractor trials. Stop at the deadline and keep only the first press time.
            while True:
                value = sensor1.read()
                now = ticks_ms()

                if ticks_diff(now, onset) >= window_ms:
                    break

                if first_press is None and value >= F_threshold:
                    first_press = now

                sleep_ms(sample_interval_ms)

            show_pattern("0000")

            # Use the pattern category and the actual response to classify the trial.
            is_target = pattern in targets
            pressed = first_press is not None
            outcome = classify(is_target, pressed)

            # Measure onset and press times from the run start. Measure latency from stimulus onset and leave press time and latency blank if no press occurs.
            onset_ms = ticks_diff(onset, start)
            press_ms = ticks_diff(first_press, start) if pressed else ""
            latency_ms = ticks_diff(first_press, onset) if pressed else ""

            row = (
                f"{trial},{pattern},{int(is_target)},{int(pressed)},"
                f"{outcome},{onset_ms},{press_ms},{latency_ms},{block},{trial_in_block}"
            )
            # Write and flush each row and print it to the Shell.
            output.write(row + "\n")
            output.flush()
            print(row)

    # Turn the four stimulus LEDs off when the loop ends or is interrupted.
    finally:
        show_pattern("0000")

print(f"Finished {len(patterns)} trials:", filename)
