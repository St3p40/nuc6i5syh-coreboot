#!/usr/bin/env python3
"""Fan control for the Intel NUC6i5SYB (IT8607E HWM, PWM2 / fan2).

Fan stays completely off while the smoothed CPU/PCH temperature is below
65 C, then starts gently (~25% PWM) and ramps smoothly to full speed at
90 C.  The EMA filter, rate-limited duty changes and a minimum on-time
with hysteresis keep the fan from cycling under short CPU bursts.
An instant-temperature safety override kicks in at 80 C.
"""
import glob
import os
import time

HWM_INDEX = 0x0A45
HWM_DATA = 0x0A46
FAN_ON_TEMP = 65.0
FAN_OFF_TEMP = 60.0
FAN_SAFETY_TEMP = 80.0
FAN_MAX_TEMP = 90.0
DUTY_START = 64
DUTY_FULL = 255
DUTY_STEP = 8
MIN_ON_TIME = 15.0
POLL_INTERVAL = 1.0
TEMP_ALPHA = 0.15

fd = None


def hwm_read(reg):
    os.lseek(fd, HWM_INDEX, os.SEEK_SET)
    os.write(fd, bytes([reg]))
    time.sleep(0.002)
    os.lseek(fd, HWM_DATA, os.SEEK_SET)
    return os.read(fd, 1)[0]


def hwm_write(reg, val):
    os.lseek(fd, HWM_INDEX, os.SEEK_SET)
    os.write(fd, bytes([reg]))
    time.sleep(0.002)
    os.lseek(fd, HWM_DATA, os.SEEK_SET)
    os.write(fd, bytes([val]))
    time.sleep(0.002)


def read_temp():
    temps = []
    for h in glob.glob("/sys/class/hwmon/hwmon*"):
        try:
            name = open(os.path.join(h, "name")).read().strip()
        except OSError:
            continue
        if name not in ("coretemp", "pch_skylake"):
            continue
        try:
            val = int(open(os.path.join(h, "temp1_input")).read().strip())
        except (OSError, ValueError):
            continue
        temps.append(val / 1000.0)
    return max(temps) if temps else None


def target_duty(ctrl_temp):
    if ctrl_temp <= FAN_ON_TEMP:
        return DUTY_START
    frac = min(max((ctrl_temp - FAN_ON_TEMP) /
                   (FAN_MAX_TEMP - FAN_ON_TEMP), 0.0), 1.0)
    return int(round(DUTY_START + frac * (DUTY_FULL - DUTY_START)))


def main():
    global fd
    while True:
        fd = os.open("/dev/port", os.O_RDWR)
        if read_temp() is not None:
            break
        os.close(fd)
        time.sleep(1.0)

    # Ensure HWM monitoring and fan control are in the expected state.
    hwm_write(0x00, (hwm_read(0x00) & 0x3E) | 0x01)
    hwm_write(0x13, hwm_read(0x13) | 0x70)
    hwm_write(0x14, 0x87)
    hwm_write(0x16, 0x00)

    fan_on = False
    on_since = 0.0
    duty = 0
    last_log_duty = 0
    ema = read_temp()

    while True:
        temp = read_temp()
        if temp is None:
            time.sleep(POLL_INTERVAL)
            continue
        ema += TEMP_ALPHA * (temp - ema)

        now = time.monotonic()
        new_duty = duty
        if not fan_on:
            if ema >= FAN_ON_TEMP or temp >= FAN_SAFETY_TEMP:
                fan_on = True
                on_since = now
                new_duty = DUTY_START
        if fan_on:
            if (ema <= FAN_OFF_TEMP and temp <= FAN_ON_TEMP and
                    (now - on_since) >= MIN_ON_TIME):
                fan_on = False
                new_duty = 0
            else:
                ctrl_temp = ema
                if temp >= FAN_SAFETY_TEMP:
                    ctrl_temp = max(ctrl_temp, temp)
                tgt = target_duty(ctrl_temp)
                if tgt > new_duty:
                    new_duty = min(tgt, new_duty + DUTY_STEP)
                elif tgt < new_duty:
                    new_duty = max(tgt, new_duty - DUTY_STEP)

        if new_duty != duty:
            duty = new_duty
            hwm_write(0x6B, duty)
            if not fan_on:
                print(f"fan OFF: temp={temp:.1f}C ema={ema:.1f}C duty=0",
                      flush=True)
            elif abs(duty - last_log_duty) >= 32 or duty == DUTY_START:
                print(f"fan ON: temp={temp:.1f}C ema={ema:.1f}C "
                      f"duty={duty}", flush=True)
                last_log_duty = duty
        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
