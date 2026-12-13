#!/usr/bin/env python3
"""Minimal DMX512 test with an FTDI USB-UART and an RS485 transceiver.

DMX512 is a UART signal: 250000 baud, 8 data bits, no parity, 2 stop bits.
Each frame starts with a BREAK (minimum 88 us low) and a MARK AFTER BREAK
(minimum 8 us high). Then the start code 0x00 and up to 512 channel bytes.

Most low-cost lights stop when the signal stops. Thus, a background thread
sends the frame continuously (approximately 40 times each second).

Channels of the generic 8x RGBW LED par, 8-channel mode, address d001:
  1 master dimmer   2 red   3 green   4 blue   5 white
  6 strobe (0..9 = off)   7 function/mode (0 = manual DMX)   8 speed

Usage:
  pixi run test                 color test on channels 1..6
  pixi run scan                 set each channel 1..8 to 255, one at a time
  pixi run set 255 0 0 255 0 0  your own values for channel 1..N
  pixi run off                  all channels to 0
"""

import argparse
import threading
import time

import serial

# Same device as /dev/serial/by-id/usb-FTDI_FT232R_USB_UART_<serial>-if00-port0.
# Use --port with the by-id path if you have more than one USB-UART.
DEFAULT_PORT = "/dev/ttyUSB0"


class DmxUniverse:
    def __init__(self, port: str, channels: int = 512):
        self.ser = serial.Serial(
            port,
            baudrate=250000,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_TWO,
        )
        self.data = bytearray(channels)
        self.lock = threading.Lock()
        self.running = True
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def set(self, channel: int, value: int) -> None:
        """Set one channel. The first channel is 1, as on the light."""
        with self.lock:
            self.data[channel - 1] = max(0, min(255, value))

    def set_many(self, values: dict[int, int] | list[int]) -> None:
        """Set all channels. Channels that are not given go to 0."""
        if isinstance(values, list):
            values = {i + 1: v for i, v in enumerate(values)}
        with self.lock:
            self.data[:] = bytes(len(self.data))
            for ch, v in values.items():
                self.data[ch - 1] = max(0, min(255, v))

    def _send_frame(self) -> None:
        with self.lock:
            frame = b"\x00" + bytes(self.data)  # start code 0x00 + channels
        self.ser.break_condition = True
        time.sleep(0.0002)  # BREAK, much longer than 88 us
        self.ser.break_condition = False
        time.sleep(0.00002)  # MARK AFTER BREAK
        self.ser.write(frame)
        self.ser.flush()  # wait until all bytes are on the line

    def _loop(self) -> None:
        while self.running:
            self._send_frame()
            time.sleep(0.002)

    def close(self) -> None:
        """Set all channels to 0, then stop the signal."""
        self.set_many({})
        time.sleep(0.1)  # send some frames with zeros
        self.running = False
        self.thread.join()
        self.ser.close()


# (description, values for channel 1..8)
SEQUENCE = [
    ("all 0", [0, 0, 0, 0, 0, 0, 0, 0]),
    ("only channel 1 (dimmer) at 255", [255, 0, 0, 0, 0, 0, 0, 0]),
    ("dimmer + RED (channel 2)", [255, 255, 0, 0, 0, 0, 0, 0]),
    ("dimmer + GREEN (channel 3)", [255, 0, 255, 0, 0, 0, 0, 0]),
    ("dimmer + BLUE (channel 4)", [255, 0, 0, 255, 0, 0, 0, 0]),
    ("dimmer + WHITE (channel 5)", [255, 0, 0, 0, 255, 0, 0, 0]),
    ("dimmer + all RGBW", [255, 255, 255, 255, 255, 0, 0, 0]),
    ("RGBW at half dimmer (channel 1 = 128)", [128, 255, 255, 255, 255, 0, 0, 0]),
    ("RGBW + slow strobe (channel 6 = 50)", [255, 255, 255, 255, 255, 50, 0, 0]),
    ("RGBW + fast strobe (channel 6 = 240)", [255, 255, 255, 255, 255, 240, 0, 0]),
    ("no dimmer, RGBW on (light must stay off)", [0, 255, 255, 255, 255, 0, 0, 0]),
]

# Test for channel 7 (function/mode) and channel 8 (speed).
# Base color is red + blue (purple). Then a program change is easy to see.
# Typical ranges on generic lights: 0-50 manual, 51-100 color select,
# 101-150 color jump, 151-200 color fade, 201-250 pulse, 251-255 sound.
_P = [255, 255, 0, 255, 0, 0]  # channel 1..6: dimmer, red, blue
SEQUENCE_78 = [
    ("ch7 = 0 (manual, purple expected)", _P + [0, 0]),
    ("ch7 = 25", _P + [25, 128]),
    ("ch7 = 75", _P + [75, 128]),
    ("ch7 = 125", _P + [125, 128]),
    ("ch7 = 175", _P + [175, 128]),
    ("ch7 = 225", _P + [225, 128]),
    ("ch7 = 253", _P + [253, 128]),
    ("ch7 = 175, ch8 = 0 (slow?)", _P + [175, 0]),
    ("ch7 = 175, ch8 = 255 (fast?)", _P + [175, 255]),
    ("ch7 = 125, ch8 = 0 (slow?)", _P + [125, 0]),
    ("ch7 = 125, ch8 = 255 (fast?)", _P + [125, 255]),
    ("ch7 = 0, ch8 = 255 (ch8 alone, purple expected)", _P + [0, 255]),
]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", default=DEFAULT_PORT)
    ap.add_argument("--step", type=float, default=3.0, help="seconds for each step")
    ap.add_argument("--scan", action="store_true", help="set each channel 1..8 to 255, one at a time")
    ap.add_argument("--test78", action="store_true", help="test channel 7 (mode) and 8 (speed)")
    ap.add_argument(
        "--sweep7", nargs="*", type=int, metavar="N",
        help="channel 7 from START to END (default 0 255) in steps of 5, purple base, ch8 = 128",
    )
    ap.add_argument("--set", nargs="+", type=int, metavar="V", help="values for channel 1..N, keep until Ctrl-C")
    args = ap.parse_args()

    dmx = DmxUniverse(args.port)
    try:
        if args.set:
            dmx.set_many(args.set)
            print("channels:", " ".join(f"{i + 1}={v}" for i, v in enumerate(args.set)))
            print("push Ctrl-C to stop")
            while True:
                time.sleep(1)
        elif args.sweep7 is not None:
            start = args.sweep7[0] if len(args.sweep7) > 0 else 0
            end = args.sweep7[1] if len(args.sweep7) > 1 else 255
            values = list(range(start, end + 1, 5))
            if values[-1] != end:
                values.append(end)  # 255 is not a multiple of 5 from every start
            for n, v in enumerate(values, 1):
                print(f"[{n:2}/{len(values)}] channel 7 = {v:3}")
                dmx.set_many(_P + [v, 128])
                time.sleep(args.step)
        elif args.scan:
            for ch in range(1, 9):
                vals = [0] * 8
                vals[ch - 1] = 255
                print(f"channel {ch} = 255, other channels 0")
                dmx.set_many(vals)
                time.sleep(args.step)
                vals[0] = 255
                print(f"channel {ch} = 255, and channel 1 = 255")
                dmx.set_many(vals)
                time.sleep(args.step)
        else:
            seq = SEQUENCE_78 if args.test78 else SEQUENCE
            for n, (label, vals) in enumerate(seq, 1):
                print(f"[{n:2}/{len(seq)}] {label:50} {vals}")
                dmx.set_many(vals)
                time.sleep(args.step)
    except KeyboardInterrupt:
        pass
    finally:
        dmx.close()
        print("done, all channels at 0")


if __name__ == "__main__":
    main()
