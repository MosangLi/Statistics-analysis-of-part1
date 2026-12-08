from machine import ADC, Pin
from os import listdir
from time import sleep_ms, ticks_ms, ticks_diff
import random

F_threshold = 50
number_of_blocks = 5
trials_per_block = 20
total_trials = number_of_blocks * trials_per_block
gap_ms = 700
block_rest_ms = 5000

targets = ("0101", "1011")

sequence_file = "recognition_sequence_100.txt"

if sequence_file in listdir():
    with open(sequence_file, "r") as f:
        patterns = f.read().strip().split(",")

else:
    patterns = ["0101"] * 25 + ["1011"] * 25

    all_patterns = [
        "0000", "0001", "0010", "0011",
        "0100", "0110", "0111",
        "1000", "1001", "1010",
        "1100", "1101", "1110", "1111"
    ]

    for _ in range(50):
        index = random.randint(0, len(all_patterns) - 1)
        patterns.append(all_patterns[index])

    for i in range(len(patterns) - 1, 0, -1):
        j = random.randint(0, i)
        patterns[i], patterns[j] = patterns[j], patterns[i]

    with open(sequence_file, "w") as f:
        f.write(",".join(patterns))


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


window_ms = 1500
sample_interval_ms = 10


led1 = Pin(10, Pin.OUT)
led2 = Pin(9, Pin.OUT)
led3 = Pin(26, Pin.OUT)
led4 = Pin(25, Pin.OUT)
led5 = Pin(27, Pin.OUT)

sensor1 = ADC(Pin(35))
leds = (led1, led2, led3, led4)
def show_pattern(pattern):
    for led, bit in zip(leds, pattern):
        led.value(int(bit))


def classify(is_target, pressed):
    if is_target:
        return "hit" if pressed else "miss"
    return "false_alarm" if pressed else "correct_rejection"


led5.value(0)
show_pattern("0000")

files = listdir()
run = 1
while f"recognition_{run:02d}.csv" in files:
    run += 1

filename = f"recognition_{run:02d}.csv"
print("Saving to", filename)
print("Press Sensor 1 for 0101 or 1011. Release between trials.")

header = "trial,pattern,is_target,pressed,outcome,onset_ms,press_ms,latency_ms,block,trial_in_block"

with open(filename, "w") as output:
    output.write(header + "\n")
    start = ticks_ms()

    try:
        for trial, pattern in enumerate(patterns, 1):
            block = (trial - 1) // trials_per_block + 1
            trial_in_block = (trial - 1) % trials_per_block + 1
            if trial_in_block == 1 and block > 1:
                print("Rest before block", block)
                sleep_ms(block_rest_ms)
            else:
                sleep_ms(gap_ms)
            while sensor1.read() >= F_threshold:
                sleep_ms(sample_interval_ms)

            show_pattern(pattern)
            onset = ticks_ms()
            first_press = None

            while True:
                value = sensor1.read()
                now = ticks_ms()

                if ticks_diff(now, onset) >= window_ms:
                    break

                if first_press is None and value >= F_threshold:
                    first_press = now

                sleep_ms(sample_interval_ms)

            show_pattern("0000")

            is_target = pattern in targets
            pressed = first_press is not None
            outcome = classify(is_target, pressed)

            onset_ms = ticks_diff(onset, start)
            press_ms = ticks_diff(first_press, start) if pressed else ""
            latency_ms = ticks_diff(first_press, onset) if pressed else ""

            row = (
                f"{trial},{pattern},{int(is_target)},{int(pressed)},"
                f"{outcome},{onset_ms},{press_ms},{latency_ms},{block},{trial_in_block}"
            )
            output.write(row + "\n")
            output.flush()
            print(row)

    finally:
        show_pattern("0000")

print(f"Finished {len(patterns)} trials:", filename)
