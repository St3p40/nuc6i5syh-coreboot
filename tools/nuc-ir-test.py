#!/usr/bin/env python3
"""nuc-ir-test.py — live NEC/NECX IR decoder for Intel NUC6i5SYB (IT8607 CIR).

Run with root on the NUC:

    sudo python3 ~/nuc-ir-test.py

Press buttons on the remote; each received NEC frame is printed with its
button name, command byte and the key the daemon would inject.  Ctrl+C stops.
Every line is also written to /tmp/nuc-ir-test.log.
"NEC repeat frame" lines are the short repeat frames the remote sends while
a button is held down (they carry no new command).

If nuc-ir.service (the background key injector) is active it is stopped for
the duration of the test and started again on exit.  The in-kernel ite-cir
driver is unbound (it does not deliver interrupts reliably on this board).
"""
import os
import signal
import subprocess
import sys
import time

CIR_BASE = 0x3E0
DIV = 32                   # 278 us per sample; FIFO (32 bytes) holds ~8.9 ms
US_PER_BIT = 8.6806 * DIV
SERVICE = "nuc-ir.service"
LOGFILE = "/tmp/nuc-ir-test.log"

# 24-key IR RGB LED strip remote: extended NEC, address 0x00EF, each key
# sends its index (0x00..0x17) and the inverted index.
# command: (button name on the RGB remote, key injected by the daemon)
CMD_INFO = {
    0x00: ("Light+", "KEY_VOLUMEUP"),
    0x01: ("Light-", "KEY_VOLUMEDOWN"),
    0x02: ("Off", "KEY_MUTE"),
    0x03: ("On", "KEY_PLAYPAUSE"),
    0x04: ("Red", "KEY_HOME"),
    0x05: ("Green", "KEY_UP"),
    0x06: ("Blue", "KEY_DOWN"),
    0x07: ("White", "KEY_ENTER"),
    0x08: ("Scarlet", "KEY_LEFT"),
    0x09: ("Light green", "KEY_RIGHT"),
    0x0A: ("Periwinkle", "KEY_BACK"),
    0x0B: ("Flash", "KEY_MENU"),
    0x0C: ("Orange", "KEY_1"),
    0x0D: ("Mint", "KEY_2"),
    0x0E: ("Purple", "KEY_3"),
    0x0F: ("Strobe", "KEY_4"),
    0x10: ("Tangerine", "KEY_5"),
    0x11: ("Sky", "KEY_6"),
    0x12: ("Rose", "KEY_7"),
    0x13: ("Fade", "KEY_8"),
    0x14: ("Yellow", "KEY_9"),
    0x15: ("Aqua", "KEY_0"),
    0x16: ("Pink", "KEY_ESC"),
    0x17: ("Smooth", "KEY_TAB"),
}

_logf = None


def out(msg):
    print(msg, flush=True)
    if _logf is not None:
        _logf.write(msg + "\n")
        _logf.flush()


def sh(*args):
    return subprocess.run(args, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=True).stdout.strip()


def bitrev8(v):
    r = 0
    for _ in range(8):
        r = (r << 1) | (v & 1)
        v >>= 1
    return r


def decode_bits(bits):
    address = bitrev8((bits >> 24) & 0xFF)
    not_address = bitrev8((bits >> 16) & 0xFF)
    command = bitrev8((bits >> 8) & 0xFF)
    not_command = bitrev8(bits & 0xFF)

    if (command ^ not_command) != 0xFF:
        return ("NEC32",
                (not_address << 24 | address << 16 |
                 not_command << 8 | command),
                address, not_address, command, not_command)
    if (address ^ not_address) != 0xFF:
        return ("NECX", address << 16 | not_address << 8 | command,
                address, not_address, command, not_command)
    return ("NEC", address << 8 | command,
            address, not_address, command, not_command)


class Timer:
    def __init__(self):
        self.t0 = time.monotonic()

    def stamp(self):
        s = time.monotonic() - self.t0
        return f"{int(s // 60):02d}:{s % 60:06.3f}"


class NecDecoder:
    IDLE, LEADER_SPACE, BIT_PULSE, BIT_SPACE, TRAILER_PULSE = range(5)

    def __init__(self, on_frame, on_repeat=None):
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
                    # NEC repeat frame: 9 ms + 2.25 ms + 0.56 ms pulse
                    self.state = self.TRAILER_PULSE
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
                    elif self.on_repeat:
                        self.on_repeat()
                self.state = self.IDLE
                self.nbits = 0
                self.bits = 0
            else:
                self.state = self.IDLE


def main():
    global _logf
    if os.geteuid() != 0:
        print("Run as root: sudo python3 nuc-ir-test.py", file=sys.stderr)
        sys.exit(1)

    try:
        _logf = open(LOGFILE, "w")
        os.chmod(LOGFILE, 0o644)
    except OSError:
        _logf = None

    restarted = False
    fd = None
    try:
        if sh("systemctl", "is-active", SERVICE) == "active":
            sh("systemctl", "stop", SERVICE)
            restarted = True
            time.sleep(0.4)

        drv = "/sys/bus/pnp/devices/00:00/driver"
        if os.path.exists(drv):
            try:
                with open(drv + "/unbind", "w") as f:
                    f.write("00:00")
                time.sleep(0.2)
            except OSError as e:
                out("warn: cannot unbind ite-cir: %s" % e)

        fd = os.open("/dev/port", os.O_RDWR)

        def inb(p):
            os.lseek(fd, p, os.SEEK_SET)
            return os.read(fd, 1)[0]

        def outb(p, v):
            os.lseek(fd, p, os.SEEK_SET)
            os.write(fd, bytes([v]))

        def clear_idle():
            outb(CIR_BASE + 2, 0x29)       # RXEN + clear RXACT + RXDCR=1
            outb(CIR_BASE + 3, inb(CIR_BASE + 3) | 0x80)

        b = CIR_BASE
        outb(b + 1, 0x00)
        outb(b + 1, 0x10)                  # baud divisor register
        outb(b + 5, DIV & 0xFF)
        outb(b + 6, (DIV >> 8) & 0xFF)
        outb(b + 1, 0x00)
        outb(b + 2, 0x29)                  # RXEN + RXACT clear + RXDCR=1
        outb(b + 3, inb(b + 3) | 0x80)     # FIFO clear

        timer = Timer()
        frames = 0
        repeats = 0
        last_cmd = None
        last_t = 0.0
        burst_has_frame = False

        def on_frame(bits):
            nonlocal frames, last_cmd, last_t, burst_has_frame
            proto, scancode, addr, naddr, cmd, ncmd = decode_bits(bits)
            label, key = CMD_INFO.get(cmd, ("?", "KEY_ENTER"))
            now = time.monotonic()
            dup = (cmd == last_cmd and now - last_t < 0.35)
            last_cmd, last_t = cmd, now
            frames += 1
            burst_has_frame = True
            out(f"{timer.stamp()}  {proto}  addr=0x{addr:02x} "
                f"~addr=0x{naddr:02x}  cmd=0x{cmd:02x} ~0x{ncmd:02x}  "
                f"({label})  scancode=0x{scancode:06x}  -> {key}"
                + ("  [repeat]" if dup else ""))

        def on_repeat():
            nonlocal repeats, burst_has_frame
            repeats += 1
            burst_has_frame = True
            out(f"{timer.stamp()}  NEC repeat frame")

        dec = NecDecoder(on_frame, on_repeat)

        def on_term(signum, frame):
            raise KeyboardInterrupt
        signal.signal(signal.SIGTERM, on_term)

        out("nuc-ir-test: ready. Aim the remote at the NUC and press "
            "buttons (Ctrl+C to stop). Log: " + LOGFILE)

        cur_bit = None
        cur_len = 0
        burst = []
        last_rx = time.monotonic()

        def finish_burst():
            nonlocal burst, burst_has_frame
            if burst and not burst_has_frame and any(not sp for sp, _ in burst):
                parts = [("S" if sp else "P") + f"{int(d)}"
                         for sp, d in burst[:80]]
                out(f"{timer.stamp()}  unknown IR burst (us): " +
                    " ".join(parts))
            burst = []
            burst_has_frame = False

        while True:
            n = inb(b + 6) & 0x3F
            if n:
                os.lseek(fd, b, os.SEEK_SET)
                data = os.read(fd, n)
                last_rx = time.monotonic()
                for byte in data:
                    for i in range(8):
                        bit = (byte >> i) & 1
                        if bit == cur_bit:
                            cur_len += 1
                        else:
                            if cur_bit is not None:
                                dur = cur_len * US_PER_BIT
                                burst.append((cur_bit == 1, dur))
                                if len(burst) > 100:
                                    burst = burst[:100]
                                dec.feed(cur_bit == 1, dur)
                            cur_bit = bit
                            cur_len = 1
                if (dec.state == NecDecoder.IDLE and cur_bit == 1 and
                        cur_len * US_PER_BIT > 15000):
                    # Frame/burst finished (long space): stop the 0xFF stream
                    # and report if it was not a known NEC frame.
                    if cur_len * US_PER_BIT < 1000000:
                        burst.append((True, cur_len * US_PER_BIT))
                    finish_burst()
                    clear_idle()
                    cur_bit = None
                    cur_len = 0
            else:
                if time.monotonic() - last_rx > 0.3:
                    finish_burst()
                    clear_idle()
                    last_rx = time.monotonic()
                    cur_bit = None
                    cur_len = 0
                time.sleep(0.0005)

    except KeyboardInterrupt:
        pass
    finally:
        try:
            if fd is not None:
                os.close(fd)
        except Exception:
            pass
        out("stopped")
        if restarted:
            sh("systemctl", "start", SERVICE)
            out(f"{SERVICE} restarted")
        if _logf is not None:
            _logf.close()


if __name__ == "__main__":
    main()
