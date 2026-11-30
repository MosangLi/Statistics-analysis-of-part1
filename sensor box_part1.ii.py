"""MPHY0044 Part 1(ii) Recognition reaction time"""

# Drive the LEDs using Pin and read the force sensor through the ESP32 ADC.
from machine import ADC, Pin
from os import listdir
from time import sleep_ms, ticks_ms, ticks_diff
import random

# Readings at or above the threshold count as a press.
F_threshold = 50
number_of_blocks = 5
trials_per_block = 20
total_trials = number_of_blocks * trials_per_block
gap_ms = 700
block_rest_ms = 5000

# Both target patterns require a press on Sensor 1.
targets = ("0101", "1011")

# Reuse the saved sequence so participants see the same stimuli in the same order.
sequence_file = "recognition_sequence_100.txt"

if sequence_file in listdir():
    # Read the four-bit strings without losing leading zeros.
    with open(sequence_file, "r") as f:
        patterns = f.read().strip().split(",")

else:
    # Include 25 trials for each target.
    patterns = ["0101"] * 25 + ["1011"] * 25

    # The other 14 patterns are distractors. All LEDs are off for 0000.
    all_patterns = [
        "0000", "0001", "0010", "0011",
        "0100", "0110", "0111",
        "1000", "1001", "1010",
        "1100", "1101", "1110", "1111"
    ]

    # Draw 50 distractors with replacement. An individual pattern may recur.
    for _ in range(50):
        index = random.randint(0, len(all_patterns) - 1)
        patterns.append(all_patterns[index])

    # Shuffle the 100 trials by swapping positions, then save the sequence.
    for i in range(len(patterns) - 1, 0, -1):
        j = random.randint(0, i)
        patterns[i], patterns[j] = patterns[j], patterns[i]

    with open(sequence_file, "w") as f:
        f.write(",".join(patterns))


if len(patterns) != total_trials:
    raise ValueError("Expected 100 trials in recognition_sequence_100.txt")

# Print the sequence and the target and distractor counts in the Shell.
print("Generated stimulus sequence:")

for i, pattern in enumerate(patterns, 1):
    print(i, pattern)

print("Total trials:", len(patterns))
print("0101 count:", patterns.count("0101"))
print("1011 count:", patterns.count("1011"))
print("Distractor count:", sum(
    1 for p in patterns if p not in targets
))


# The response window is 1500 ms. Wait 10 ms between sensor polls.
window_ms = 1500
sample_interval_ms = 10


# The top row runs red, yellow, green, blue from left to right. LED 5 is white.
led1 = Pin(10, Pin.OUT)
led2 = Pin(9, Pin.OUT)
led3 = Pin(26, Pin.OUT)
led4 = Pin(25, Pin.OUT)
led5 = Pin(27, Pin.OUT)

# Sensor 1 uses GPIO 35. Only the top four LEDs display the pattern.
sensor1 = ADC(Pin(35))
leds = (led1, led2, led3, led4)
def show_pattern(pattern):
    """Display one bit on each LED, from left to right."""
    for led, bit in zip(leds, pattern):
        led.value(int(bit))


def classify(is_target, pressed):
    """Classify the trial by target status and whether a press was detected."""
    if is_target:
        return "hit" if pressed else "miss"
    return "false_alarm" if pressed else "correct_rejection"


# Turn the lights off and accept participant ID P01 or P02.
led5.value(0)
show_pattern("0000")

participant = input("Participant (P01/P02): ").strip().upper()
while participant not in ("P01", "P02"):
    participant = input("Enter P01 or P02: ").strip().upper()

# Find the first unused run number to preserve previous results.
files = listdir()
run = 1
while f"recognition_{participant}_{run:02d}.csv" in files:
    run += 1

filename = f"recognition_{participant}_{run:02d}.csv"
print("Saving to", filename)
print("Press Sensor 1 for 0101 or 1011. Release between trials.")
input("Press Enter when ready: ")

# Write one CSV row per trial, including timings, block number and trial within the block.
header = "participant,trial,pattern,is_target,pressed,outcome,onset_ms,press_ms,latency_ms,block,trial_in_block"

with open(filename, "w") as output:
    output.write(header + "\n")
    start = ticks_ms()

    try:
        for trial, pattern in enumerate(patterns, 1):
            block = (trial - 1) // trials_per_block + 1
            trial_in_block = (trial - 1) % trials_per_block + 1

            # Before blocks 2 through 5, use a 5-second rest in place of the usual 700 ms gap.
            if trial_in_block == 1 and block > 1:
                print("Rest before block", block)
                sleep_ms(block_rest_ms)
            else:
                sleep_ms(gap_ms)

            # Wait for release if the sensor is still pressed.
            while sensor1.read() >= F_threshold:
                sleep_ms(sample_interval_ms)

            # Display the pattern and record its onset. None means no press yet.
            show_pattern(pattern)
            onset = ticks_ms()
            first_press = None

            # Poll on both target and distractor trials and keep the first qualifying press within the window.
            while True:
                value = sensor1.read()
                now = ticks_ms()

                if ticks_diff(now, onset) >= window_ms:
                    break

                if first_press is None and value >= F_threshold:
                    first_press = now

                sleep_ms(sample_interval_ms)

            show_pattern("0000")

            # Use the stimulus category and response to distinguish hits, misses, false alarms and correct rejections.
            is_target = pattern in targets
            pressed = first_press is not None
            outcome = classify(is_target, pressed)

            # Onset and press times are relative to run start. Latency is relative to onset. Leave response times blank if there is no press.
            onset_ms = ticks_diff(onset, start)
            press_ms = ticks_diff(first_press, start) if pressed else ""
            latency_ms = ticks_diff(first_press, onset) if pressed else ""

            row = (
                f"{participant},{trial},{pattern},{int(is_target)},{int(pressed)},"
                f"{outcome},{onset_ms},{press_ms},{latency_ms},{block},{trial_in_block}"
            )
            # Save each trial immediately and echo its CSV row to the Shell.
            output.write(row + "\n")
            output.flush()
            print(row)

    # Switch off the stimulus LEDs on completion or interruption.
    finally:
        show_pattern("0000")

print(f"Finished {len(patterns)} trials:", filename)
