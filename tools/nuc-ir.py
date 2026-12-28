#!/usr/bin/env python3
"""Userspace NEC/NECX IR receiver daemon for the Intel NUC6i5SYB (IT8607 CIR).

The in-kernel ite-cir driver does not deliver the CIR interrupt reliably on
this board (the IRQ stays pending and the FIFO fills with 0xFF), so this
daemon unbinds it, drives the CIR block directly through /dev/port, decodes
NEC/NECX frames and injects key events via /dev/uinput.

The remote seen on this NUC is extended NEC: 9 ms pulse + 4.5 ms space,
32 bits LSB-first, address 0x00, inverse 0xef.  Command -> key mapping is
just a sane default; every received frame is logged to the journal.
"""
import fcntl
import os
import struct
import time

CIR_BASE = 0x3E0
DIV = 32                  # 8.68 us * 32 = 278 us per sample (FIFO holds 8.9 ms)
US_PER_BIT = 8.6806 * DIV

# uinput ioctls
UI_DEV_CREATE = 0x5501
UI_SET_EVBIT = 0x40045564
UI_SET_KEYBIT = 0x40045565
UI_DEV_SETUP = 0x405C5503
EV_SYN, EV_KEY = 0, 1

KEY = {
    "ESC": 1, "1": 2, "2": 3, "3": 4, "4": 5, "5": 6, "6": 7, "7": 8,
    "8": 9, "9": 10, "0": 11, "TAB": 15, "ENTER": 28, "UP": 103,
    "DOWN": 108, "LEFT": 105, "RIGHT": 106, "MUTE": 113,
    "VOLUMEDOWN": 114, "VOLUMEUP": 115, "MENU": 139, "BACK": 158,
    "PLAYPAUSE": 164, "HOME": 172,
}

# 24-key IR RGB LED strip remote: extended NEC, address 0x00EF, each key
# sends its index (0x00..0x17) and the inverted index.
# command: (button name on the RGB remote, key injected into the NUC)
CMD_INFO = {
    0x00: ("Light+", "VOLUMEUP"),
    0x01: ("Light-", "VOLUMEDOWN"),
    0x02: ("Off", "MUTE"),
    0x03: ("On", "PLAYPAUSE"),
    0x04: ("Red", "HOME"),
    0x05: ("Green", "UP"),
    0x06: ("Blue", "DOWN"),
    0x07: ("White", "ENTER"),
    0x08: ("Scarlet", "LEFT"),
    0x09: ("Light green", "RIGHT"),
    0x0A: ("Periwinkle", "BACK"),
    0x0B: ("Flash", "MENU"),
    0x0C: ("Orange", "1"),
    0x0D: ("Mint", "2"),
    0x0E: ("Purple", "3"),
    0x0F: ("Strobe", "4"),
    0x10: ("Tangerine", "5"),
    0x11: ("Sky", "6"),
    0x12: ("Rose", "7"),
    0x13: ("Fade", "8"),
    0x14: ("Yellow", "9"),
    0x15: ("Aqua", "0"),
    0x16: ("Pink", "ESC"),
    0x17: ("Smooth", "TAB"),
}


class CirPort:
    def __init__(self):
        self.fd = os.open("/dev/port", os.O_RDWR)
        self.configure()

    def inb(self, p):
        os.lseek(self.fd, p, os.SEEK_SET)
        return os.read(self.fd, 1)[0]

    def outb(self, p, v):
        os.lseek(self.fd, p, os.SEEK_SET)
        os.write(self.fd, bytes([v]))

    def configure(self):
        b = CIR_BASE
        self.outb(b + 1, 0x00)              # IER: interrupts off
        self.outb(b + 1, 0x10)              # BR=1: baud divisor registers
        self.outb(b + 5, DIV & 0xFF)        # BDLR
        self.outb(b + 6, (DIV >> 8) & 0xFF) # BDHR
        self.outb(b + 1, 0x00)              # BR=0
        self.outb(b + 2, 0x29)              # RXEN|RXACT clear|RXDCR=1
        self.outb(b + 3, self.inb(b + 3) | 0x80)  # FIFO clear

    def clear_idle(self):
        """Stop streaming spaces and drop FIFO; the next pulse re-arms RX."""
        self.outb(CIR_BASE + 2, 0x29)       # RXEN + clear RXACT + RXDCR=1
        self.outb(CIR_BASE + 3, self.inb(CIR_BASE + 3) | 0x80)


def setup_uinput():
    fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
    fcntl.ioctl(fd, UI_SET_EVBIT, EV_KEY)
    for code in set(KEY.values()):
        fcntl.ioctl(fd, UI_SET_KEYBIT, code)
    # struct uinput_setup: input_id(8) + name[80] + ff_effects_max(4)
    setup = struct.pack("HHHH80sI", 0x03, 0x1234, 0x5678, 1,
                        b"nuc6i5syh-ir", 0)
    fcntl.ioctl(fd, UI_DEV_SETUP, setup)
    fcntl.ioctl(fd, UI_DEV_CREATE)
    return fd


_EV = struct.Struct("qqHHi")


def key_press(fd, code):
    os.write(fd, _EV.pack(0, 0, EV_KEY, code, 1) +
             _EV.pack(0, 0, EV_SYN, 0, 0))


def key_release(fd, code):
    os.write(fd, _EV.pack(0, 0, EV_KEY, code, 0) +
             _EV.pack(0, 0, EV_SYN, 0, 0))


def bitrev8(v):
    r = 0
    for _ in range(8):
        r = (r << 1) | (v & 1)
        v >>= 1
    return r


def unbind_kernel_driver():
    drv = "/sys/bus/pnp/devices/00:00/driver"
    if os.path.exists(drv):
        try:
            with open(drv + "/unbind", "w") as f:
                f.write("00:00")
            time.sleep(0.05)
        except OSError as e:
            print("cannot unbind ITE CIR driver:", e, flush=True)


class NecDecoder:
    """Timing state machine for NEC / extended NEC frames."""

    IDLE = 0
    LEADER_SPACE = 1
    BIT_PULSE = 2
    BIT_SPACE = 3
    TRAILER_PULSE = 4

    def __init__(self, on_frame, on_repeat):
        self.state = self.IDLE
        self.bits = 0
        self.nbits = 0
        self.on_frame = on_frame
        self.on_repeat = on_repeat

    def feed(self, is_space, dur_us):
        st = self.state
        if is_space:
            if st == self.LEADER_SPACE:
                if 3200 <= dur_us <= 5200:
                    self.state = self.BIT_PULSE
                elif 1800 <= dur_us <= 2800:
                    self.state = self.TRAILER_PULSE    # NEC repeat frame
                else:
                    self.state = self.IDLE
            elif st == self.BIT_SPACE:
                if 280 <= dur_us <= 1000:
                    bit = 0
                elif 1000 < dur_us <= 2600:
                    bit = 1
                else:
                    self.state = self.IDLE
                    return
                self.bits = (self.bits << 1) | bit
                self.nbits += 1
                self.state = (self.TRAILER_PULSE if self.nbits == 32
                              else self.BIT_PULSE)
            else:
                self.state = self.IDLE
        else:
            if st == self.IDLE:
                if 7500 <= dur_us <= 11000:
                    self.bits = 0
                    self.nbits = 0
                    self.state = self.LEADER_SPACE
            elif st == self.BIT_PULSE:
                self.state = (self.BIT_SPACE
                              if 280 <= dur_us <= 950 else self.IDLE)
            elif st == self.TRAILER_PULSE:
                if 280 <= dur_us <= 950:
                    if self.nbits == 32:
                        self.on_frame(self.bits)
                    else:
                        self.on_repeat()
                self.state = self.IDLE
                self.nbits = 0
                self.bits = 0
            else:
                self.state = self.IDLE


def decode_bits(bits):
    address = bitrev8((bits >> 24) & 0xFF)
    not_address = bitrev8((bits >> 16) & 0xFF)
    command = bitrev8((bits >> 8) & 0xFF)
    not_command = bitrev8(bits & 0xFF)

    if (command ^ not_command) != 0xFF:
        return "NEC32", (not_address << 24 | address << 16 |
                         not_command << 8 | command), command
    if (address ^ not_address) != 0xFF:
        return "NECX", (address << 16 | not_address << 8 | command), command
    return "NEC", (address << 8 | command), command


def main():
    unbind_kernel_driver()
    ufd = setup_uinput()
    time.sleep(0.1)
    cir = CirPort()
    print("nuc-ir: ready (NEC/NECX receiver, uinput 'nuc6i5syh-ir')",
          flush=True)

    last_cmd = None
    last_key = None
    last_emit = 0.0
    held_code = None          # key currently pressed in uinput
    release_at = 0.0
    TAP_TIME = 0.035          # key hold time for one tap
    DUP_TIME = 0.10           # ignore duplicate full frames within 100 ms
    REPEAT_TIME = 0.07        # minimum interval between repeat-frame taps

    def tap(code):
        nonlocal held_code, release_at
        if held_code is not None:
            key_release(ufd, held_code)
        key_press(ufd, code)
        held_code = code
        release_at = time.monotonic() + TAP_TIME

    def on_frame(bits):
        nonlocal last_cmd, last_key, last_emit
        proto, scancode, command = decode_bits(bits)
        now = time.monotonic()
        if command == last_cmd and now - last_emit < DUP_TIME:
            return
        last_cmd = command
        last_emit = now
        label, key = CMD_INFO.get(command, ("?", "ENTER"))
        code = KEY[key]
        last_key = code
        tap(code)
        print(f"IR {proto} scancode=0x{scancode:06x} cmd=0x{command:02x}"
              f" ({label}) -> KEY_{key}", flush=True)

    def on_repeat():
        nonlocal last_emit
        if last_key is None:
            return
        now = time.monotonic()
        if now - last_emit < REPEAT_TIME:
            return
        last_emit = now
        tap(last_key)

    dec = NecDecoder(on_frame, on_repeat)

    cur_bit = None
    cur_len = 0
    last_rx = time.monotonic()
    while True:
        try:
            # Non-blocking key release: the read loop never stalls.
            if held_code is not None and time.monotonic() >= release_at:
                key_release(ufd, held_code)
                held_code = None
            n = cir.inb(CIR_BASE + 6) & 0x3F
            if n:
                os.lseek(cir.fd, CIR_BASE, os.SEEK_SET)
                data = os.read(cir.fd, n)
                last_rx = time.monotonic()
                for byte in data:
                    for i in range(8):
                        bit = (byte >> i) & 1
                        if bit == cur_bit:
                            cur_len += 1
                        else:
                            if cur_bit is not None:
                                dec.feed(cur_bit == 1,
                                         cur_len * US_PER_BIT)
                            cur_bit = bit
                            cur_len = 1
                if (dec.state == NecDecoder.IDLE and cur_bit == 1 and
                        cur_len * US_PER_BIT > 15000):
                    # Frame finished (long trailing space): stop the 0xFF
                    # stream until the next pulse.
                    cir.clear_idle()
                    cur_bit = None
                    cur_len = 0
            else:
                if time.monotonic() - last_rx > 0.3:
                    cir.clear_idle()
                    last_rx = time.monotonic()
                    cur_bit = None
                    cur_len = 0
                time.sleep(0.0015)
        except OSError as e:
            print("nuc-ir: port error:", e, flush=True)
            time.sleep(0.5)
            try:
                cir = CirPort()
            except OSError:
                pass


if __name__ == "__main__":
    main()
