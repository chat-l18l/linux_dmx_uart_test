"""DMX512 output with an FTDI USB-UART and an RS485 transceiver.

DmxUniverse  sends the 512 channels continuously (approximately 40 frames/s).
DmxFixture   gives names to the channels of one light at a DMX address.
RgbwPar8     the generic 8x RGBW LED par in 8-channel mode.

Example:
    with DmxUniverse() as dmx:
        par = RgbwPar8(dmx, address=1)
        par.color(red=255, blue=255)   # purple
        time.sleep(2)
        par.set(strobe=200)            # fast strobe
        time.sleep(2)
"""

import threading
import time

import serial

# Same device as /dev/serial/by-id/usb-FTDI_FT232R_USB_UART_<serial>-if00-port0.
# Use the by-id path if you have more than one USB-UART.
DEFAULT_PORT = "/dev/ttyUSB0"


def _clamp(value: int) -> int:
    return max(0, min(255, int(value)))


class DmxUniverse:
    """One DMX line with 512 channels. The first channel is 1."""

    def __init__(self, port: str = DEFAULT_PORT, channels: int = 512):
        # DMX512: 250000 baud, 8 data bits, no parity, 2 stop bits.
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
        # Most low-cost lights stop when the signal stops. Thus, a
        # background thread sends the frame continuously.
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def set(self, channel: int, value: int) -> None:
        """Set one channel."""
        with self.lock:
            self.data[channel - 1] = _clamp(value)

    def get(self, channel: int) -> int:
        return self.data[channel - 1]

    def update(self, values: dict[int, int]) -> None:
        """Set some channels in the same frame. Other channels do not change."""
        with self.lock:
            for ch, v in values.items():
                self.data[ch - 1] = _clamp(v)

    def set_many(self, values: dict[int, int] | list[int]) -> None:
        """Set all channels. Channels that are not given go to 0."""
        if isinstance(values, list):
            values = {i + 1: v for i, v in enumerate(values)}
        with self.lock:
            self.data[:] = bytes(len(self.data))
            for ch, v in values.items():
                self.data[ch - 1] = _clamp(v)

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
        if not self.running:
            return
        self.set_many({})
        time.sleep(0.1)  # send some frames with zeros
        self.running = False
        self.thread.join()
        self.ser.close()

    def __enter__(self) -> "DmxUniverse":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


class DmxFixture:
    """One light at a DMX address, with names for its channels.

    A subclass gives CHANNELS: channel name -> offset from the address
    (the first channel of the light has offset 0).
    """

    CHANNELS: dict[str, int] = {}

    def __init__(self, universe: DmxUniverse, address: int = 1):
        last = address + max(self.CHANNELS.values(), default=0)
        if address < 1 or last > len(universe.data):
            raise ValueError(f"address {address} is out of range")
        self.universe = universe
        self.address = address

    def channel(self, name: str) -> int:
        """DMX channel number for a channel name."""
        try:
            return self.address + self.CHANNELS[name]
        except KeyError:
            names = ", ".join(self.CHANNELS)
            raise KeyError(f"unknown channel {name!r}, use one of: {names}") from None

    def set(self, **values: int) -> None:
        """Set channels by name, for example: set(red=255, dimmer=128)."""
        self.universe.update({self.channel(n): v for n, v in values.items()})

    def get(self, name: str) -> int:
        return self.universe.get(self.channel(name))

    def state(self) -> dict[str, int]:
        return {name: self.get(name) for name in self.CHANNELS}

    def off(self) -> None:
        """Set all channels of this light to 0."""
        self.set(**{name: 0 for name in self.CHANNELS})

    def __repr__(self) -> str:
        return f"{type(self).__name__}(address={self.address}, {self.state()})"


class RgbwPar8(DmxFixture):
    """Generic 8x RGBW LED par, 8-channel mode (display shows d001 for address 1).

    Channel 7 (mode): 0 = manual DMX control. Other values start internal
    color programs. The exact ranges are not known.
    Channel 8 (speed): speed of the internal programs.
    """

    CHANNELS = {
        "dimmer": 0,  # master dimmer for all colors
        "red": 1,
        "green": 2,
        "blue": 3,
        "white": 4,
        "strobe": 5,  # 0..9 = no strobe, higher = faster
        "mode": 6,  # 0 = manual DMX control
        "speed": 7,
    }

    def color(self, red: int = 0, green: int = 0, blue: int = 0, white: int = 0, dimmer: int = 255) -> None:
        """Set a fixed color. Strobe off and manual mode."""
        self.set(dimmer=dimmer, red=red, green=green, blue=blue, white=white, strobe=0, mode=0, speed=0)

    def strobe(self, speed: int) -> None:
        """Strobe speed: 0 = off, 1..255 = slow to fast."""
        # Values 0..9 are "no strobe", thus map 1..255 into 10..255.
        self.set(strobe=0 if speed <= 0 else 10 + (_clamp(speed) - 1) * 245 // 254)

    def program(self, mode: int, speed: int = 128) -> None:
        """Start an internal program (channel 7 > 0)."""
        self.set(dimmer=255, mode=mode, speed=speed)


def demo(port: str = DEFAULT_PORT) -> None:
    """Short demo of RgbwPar8 at address 1."""
    with DmxUniverse(port) as dmx:
        par = RgbwPar8(dmx, address=1)
        for name, rgbw in [("red", (255, 0, 0, 0)), ("green", (0, 255, 0, 0)),
                           ("blue", (0, 0, 255, 0)), ("white", (0, 0, 0, 255)),
                           ("purple", (255, 0, 255, 0)), ("warm white", (255, 80, 0, 255))]:
            print(f"color: {name}")
            par.color(*rgbw)
            time.sleep(1.5)
        print("fade white up and down with the dimmer")
        par.color(white=255, dimmer=0)
        for v in list(range(0, 256, 5)) + list(range(255, -1, -5)):
            par.set(dimmer=v)
            time.sleep(0.03)
        print("blue with strobe, slow to fast")
        par.color(blue=255)
        for s in (40, 120, 255):
            par.strobe(s)
            time.sleep(2)
        par.strobe(0)
        print("internal program (mode = 175)")
        par.program(175)
        time.sleep(4)
        print(par)
        par.off()
    print("done, all channels at 0")


if __name__ == "__main__":
    demo()
