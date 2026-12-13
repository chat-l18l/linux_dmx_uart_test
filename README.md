# DMX via a USB-UART

This project sends DMX512 signals from a Linux computer to a light.
It uses a USB-UART adapter and Python.

Language note: this file uses ASD-STE100 Simplified Technical English.

## 1. What you need

| Item | Description |
|---|---|
| Computer | Ubuntu 24.04 (other Linux versions can also work) |
| USB-UART adapter | FTDI FT232R with an RS485 transceiver |
| Light | Generic RGBW LED par, 8 LEDs, DMX IN and DMX OUT |
| Cable | DMX cable (3-pin XLR) |
| Software | [pixi](https://pixi.sh) |

## 2. How DMX works

DMX512 is a serial signal on an RS485 line.
The computer sends the same frame again and again, approximately 40 times each second.

Each frame has these parts:

1. A BREAK. The line is low for minimum 88 µs.
2. A MARK AFTER BREAK. The line is high for minimum 8 µs.
3. A start code. The value is always 0.
4. Up to 512 channel values. Each value is from 0 to 255.

The serial settings are: 250000 baud, 8 data bits, no parity, 2 stop bits (8N2).

Each light uses some channels in the frame.
The light address tells the light where its first channel is.

The light stops when the signal stops.
Thus, the script sends the frame continuously from a background thread.

## 3. Connect the hardware

1. Connect the RS485 side of the adapter to DMX IN on the light.
2. Use these XLR pins:

   | XLR pin | Signal |
   |---|---|
   | 1 | Ground |
   | 2 | Data − (B) |
   | 3 | Data + (A) |

3. Connect the USB side of the adapter to the computer.
4. Make sure that the computer finds the adapter:

   ```bash
   ls -l /dev/serial/by-id/
   ```

   You must see a line with `FTDI_FT232R_USB_UART`.

5. Make sure that your user is in the `dialout` group:

   ```bash
   id
   ```

   If `dialout` is not in the list, do these steps:

   ```bash
   sudo usermod -aG dialout $USER
   ```

   Then log out and log in again.

**CAUTION:** If the light stays off, the A and B wires can be in the wrong position. Interchange the A and B wires.

## 4. Set the light

1. Push the MENU button on the light.
2. Set the DMX address to `d001`. This is address 1.
3. Make sure that the light uses the 8-channel mode (if the menu has this option).

## 5. DMX channels of the light

The light uses 8 channels. The address is 1, thus the light uses channels 1 to 8.

| Channel | Function | Values | Tested |
|---|---|---|---|
| 1 | Master dimmer | 0 = off, 255 = full | Yes |
| 2 | Red | 0 = off, 255 = full | Yes |
| 3 | Green | 0 = off, 255 = full | Yes |
| 4 | Blue | 0 = off, 255 = full | Yes |
| 5 | White | 0 = off, 255 = full | Yes |
| 6 | Strobe | 0 to 9 = no strobe, 10 to 255 = slow to fast | Yes |
| 7 | Function / mode (internal programs) | 0 = manual DMX control, other values = color programs | Partly |
| 8 | Speed (for channel 7, probably) | 0 to 255 | Partly |

Notes:

- The master dimmer (channel 1) controls all colors.
  If channel 1 is 0, the light is off. The values of channels 2 to 5 have no effect.
- Keep channel 7 at 0. Other values start internal programs of the light.
- Channels 7 and 8 have an effect. With channel 7 above 0, the light shows
  different colors and color changes. The exact ranges are not known.
- Similar lights often use these ranges for channel 7 (not confirmed for this light):

  | Value | Possible function |
  |---|---|
  | 0 to 50 | Manual DMX control (channels 1 to 6) |
  | 51 to 100 | Color select |
  | 101 to 150 | Color jump |
  | 151 to 200 | Color fade |
  | 201 to 250 | Pulse |
  | 251 to 255 | Sound control (microphone) |

- To find the ranges, use the tasks in section 7.5.

### Examples

| Result | Channel 1 to 6 |
|---|---|
| Light off | `0 0 0 0 0 0` |
| Full red | `255 255 0 0 0 0` |
| Full white (all LEDs) | `255 255 255 255 255 0` |
| Purple, half brightness | `128 255 0 255 0 0` |
| White with fast strobe | `255 0 0 0 255 240` |

## 6. Install the software

1. Install pixi (if it is not installed):

   ```bash
   curl -fsSL https://pixi.sh/install.sh | bash
   ```

2. Go to the project folder.
3. Install the Python environment:

   ```bash
   pixi install
   ```

The environment has Python 3.12 and `pyserial`.
You do not need a special DMX library. `pyserial` can send the BREAK.

## 7. Use the test script

### 7.1 Run the color test

```bash
pixi run test
```

The script does 11 steps. Each step is 3 seconds.
The screen shows the step and the channel values.

### 7.2 Find the channels of an unknown light

```bash
pixi run scan
```

The script sets each channel from 1 to 8 to 255, one at a time.
Then it does the same step again with channel 1 at 255.
Look at the light and write down what each channel does.

### 7.3 Set your own values

```bash
pixi run set 255 0 255 0 0 0
```

The numbers are the values for channel 1, 2, 3, and so on.
The script keeps the values until you push Ctrl-C.

### 7.4 Set all channels to 0

```bash
pixi run off
```

### 7.5 Test channel 7 and channel 8

```bash
pixi run test78
```

The script sets some values on channel 7 and channel 8. Each step is 6 seconds.
The base color is purple (red and blue). Thus, a change is easy to see.

```bash
pixi run sweep7
```

The script increases channel 7 from 0 to 255 in steps of 5. Each step is 3 seconds.
Channel 8 is 128. Write down the values where the light changes.

To test only a part, give a start value and an end value:

```bash
pixi run sweep7 100 160
```

## 8. Use the code in your program

```python
import time
from dmx_test import DmxUniverse, DEFAULT_PORT

dmx = DmxUniverse(DEFAULT_PORT)
dmx.set(1, 255)   # master dimmer full
dmx.set(2, 255)   # red full
time.sleep(5)
dmx.close()       # set all channels to 0 and stop
```

- `set(channel, value)` changes one channel. The first channel is 1.
- `set_many([...])` sets all channels. Channels that are not in the list go to 0.
- `close()` sets all channels to 0 and stops the signal.

## 9. Troubleshooting

| Problem | Possible cause | Action |
|---|---|---|
| `Permission denied` on the port | User is not in `dialout` | Do step 5 of section 3 |
| Port not found | Adapter not connected, or adapter has an other name | Do `ls /dev/serial/by-id/`. Use `--port` with the correct path |
| Wrong adapter used | More than one USB-UART connected | Use `--port /dev/serial/by-id/usb-FTDI_...` |
| Light stays off | A and B wires interchanged | Interchange the A and B wires |
| Light stays off | Wrong address on the light | Set the address to `d001` |
| Light shows its own program | Channel 7 is not 0 | Set channel 7 to 0 |
| Light flickers | Long cable, no terminator | Put a 120 Ω resistor between A and B at the last light |

## 10. Files

| File | Description |
|---|---|
| `pixi.toml` | Project settings, dependencies and tasks |
| `dmx_test.py` | DMX class and test script |
| `README.md` | This document |
| `LICENSE` | MIT license |
| `pixi.lock` | Exact versions of the installed packages |

## 11. License

This project uses the MIT license. Refer to the `LICENSE` file.
