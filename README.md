# DMX via a USB-UART

This project sends DMX512 signals from a Linux computer to a light.
It uses a USB-UART adapter and Python.

Language note: this file uses ASD-STE100 Simplified Technical English.

## Why this project

This project is a preparation for the next project: a Raspberry Pi Pico that sends DMX.

Before you write firmware for the Pico, you must know that the other parts operate correctly:

- the light,
- the cable and the connectors,
- the termination of the line.

This project uses a known transmitter: a PC, an FTDI adapter and a tested Python script.
If the light operates with this transmitter, the light, the cable and the termination are good.
Then, if the Pico does not operate, the cause is in the Pico part (hardware or firmware).
You do not have to look at all parts at the same time.

This method is "divide and conquer": make one part known-good, then add the next part.

## How we work

Many online tutorials show a fast result first and explain later, or never.
That can be fun for a first start. But when something does not operate,
you do not know where to look. Then it is easy to say "the cable is bad",
and to change parts and solder again without a reason.

In the higher semesters, we expect that you work as an engineer.
We think that you can do this, and this project helps you to practise it.

### Work step by step

Keep a log book. For each problem, write down these items:

| Item | Question | Example from this project |
|---|---|---|
| Known | What do I know? How do I know it (measurement, datasheet)? | The adapter is an FT232RL. `lsusb` shows it. |
| Assumption | What do I think, but did not make sure of? | "The adapter has no terminator." |
| Hypothesis | Which statement can I test? | "The resistance between A+ and B− on the adapter is more than 1 kΩ." |
| Test | Which measurement proves or disproves the hypothesis? | Multimeter between A+ and B−, power off. |
| Result | What did I measure? What is my conclusion? | 120 Ω. The hypothesis is wrong: the adapter has a terminator. |

The example in the table is real. Our first assumption was wrong. A measurement of 10 seconds found it.
This is normal. A wrong assumption is not a problem. An assumption that you do not test is a problem.

Rules:

1. Change one item at a time. Then measure again.
2. Write down the result, also when the result is "no change".
3. Do not change a part (cable, connector, component) without a measurement that shows a defect.
4. A web search can give an idea. It is not a measurement. Write down the source, then make sure with a test.

### Use the instruments

You have the instruments. Use them before you change hardware or code.

| Instrument | Use it to |
|---|---|
| Multimeter | Measure continuity of the cable, pin to pin. Measure the termination (section 3.4). |
| Oscilloscope | Look at the differential signal between Data+ and Data−. Look for reflections, slow edges and noise. |
| Logic analyzer | Decode the DMX frames. Measure the BREAK, the MARK AFTER BREAK, the baud rate and the frame rate. Compare with the standard. |

For the logic analyzer, [sigrok PulseView](https://sigrok.org/wiki/PulseView) has a DMX512 decoder.
Connect the logic analyzer to Data+ and GND, or to the UART TX signal before the RS485 transceiver.
Measure the signal of this project first. Then you have a reference for the Pico.

## 1. What you need

| Item | Description |
|---|---|
| Computer | Ubuntu 24.04 (other Linux versions can also work) |
| USB-RS485 adapter | Waveshare industrial USB to RS485 converter (FT232RL + SP485E), screw terminal A+, B−, GND |
| Light | Generic RGBW LED par, 8 LEDs, DMX IN and DMX OUT |
| Cable | 3-wire cable from the adapter to a 3-pin XLR female plug, or a DMX cable |
| Terminator | 120 Ω resistor in a 3-pin XLR male plug (refer to section 3.3) |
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

![Connection diagram](docs/connection.svg)

![The light with the Waveshare adapter](docs/fixture.jpg)

The photo shows the back of the light: DMX IN (with the cable), DMX OUT, the display with `d001`
and the four buttons (MENU, UP, DOWN, ENTER). On the right is the Waveshare adapter with the terminal GND, A+, B−.
The pin numbers 1, 2 and 3 are on the DMX OUT connector.

### 3.1 Connect the wires

The adapter has a screw terminal with three pins: A+, B− and GND.
Connect each pin to a 3-pin XLR female plug. Use this table:

| Adapter pin | Wire color (this project) | XLR female pin | DMX signal |
|---|---|---|---|
| A+ | White | 3 | Data+ |
| B− | Red | 2 | Data− |
| GND | Black | 1 | Common (ground) |

The pin numbers are on the XLR plug. Look at the plug before you solder.
On the front of the female plug, pin 3 is the bottom hole in the center.

Then do these steps:

1. Connect the XLR female plug to DMX IN on the light.
2. Connect the USB side of the adapter to the computer.

**CAUTION:** Do not interchange A+ and B−. If A+ and B− are interchanged, the light does not react. There is no damage.

### 3.2 Why a DMX line needs a terminator

DMX uses an RS485 line. The line is a twisted pair with an impedance of approximately 120 Ω.
At the end of the line, the signal reflects back if there is no resistor.
The reflection adds to the signal and can cause bit errors.
The result is a light that flickers or changes color at random.

A terminator is a 120 Ω resistor between Data+ and Data− (pin 3 and pin 2).
It stops the reflections. It also gives a known load to the transmitter.

With a short cable and one light, the line can operate without a terminator.
This project operates without a terminator.
But that is luck, not good design. With a long cable or more lights, errors can occur.

### 3.3 The correct termination

The rules for DMX512 (ANSI E1.11) are:

1. Put one 120 Ω terminator at the end of the line.
   The end of the line is the DMX OUT of the last light.
2. Do not put a terminator in a light in the middle of the line.
3. Connect the lights in a chain: DMX OUT of a light to DMX IN of the next light.
   Do not use a Y-split cable.

For the transmitter end, there are two correct possibilities:

| Transmitter end | Resistance pin 2 – pin 3 (power off) | Comment |
|---|---|---|
| No terminator | Approximately 120 Ω | Standard DMX method: one terminator at the far end only |
| 120 Ω terminator | Approximately 60 Ω | Standard RS485 method: a terminator at the two ends. Also correct for DMX |

A value of 60 Ω is the minimum. The RS485 transmitter is made for this load (minimum 54 Ω).
Do not put more than two terminators on the line.

To make a terminator plug:

1. Get a 3-pin XLR male plug.
2. Solder a 120 Ω resistor (0.25 W, 1 %) between pin 2 and pin 3.
3. Do not connect pin 1.
4. Put the plug in DMX OUT of the last light.

### 3.4 What we found in this project

| Part | Terminator | How we know |
|---|---|---|
| RGBW LED par | No | Checked |
| Waveshare adapter | Yes, 120 Ω | Measured: approximately 120 Ω between A+ and B−. The Waveshare wiki also says this (resistor marked "121"). There is no switch for it |

To measure the termination:

1. Disconnect the USB cable. Disconnect the power of all lights.
2. Set the multimeter to resistance (Ω).
3. Measure between pin 2 and pin 3 of the XLR plug.
4. Compare the value with this table:

| Measured value | Meaning |
|---|---|
| More than 1 kΩ | No terminator on the line |
| Approximately 120 Ω | One terminator |
| Approximately 60 Ω | Two terminators |
| Less than 50 Ω | Too many terminators, or a short circuit |

Result for this project:

**IMPORTANT:** For reliable operation, you must add a 120 Ω terminator at the end of the DMX chain.
The light operates now without a terminator, but this is not reliable.

- The adapter has a 120 Ω resistor. Thus, the transmitter end is terminated.
- The light has no terminator. Thus, the far end of the line is not terminated.
- Put one 120 Ω terminator plug at the DMX OUT of the last light.
  Then the line measures approximately 60 Ω. This is correct (a terminator at the two ends).
- Do not add a terminator at the adapter. The adapter already has one.

### 3.5 Make sure that the computer finds the adapter

1. Do this command:

   ```bash
   ls -l /dev/serial/by-id/
   ```

   You must see a line with `FTDI_FT232R_USB_UART`.

2. Make sure that your user is in the `dialout` group:

   ```bash
   id
   ```

   If `dialout` is not in the list, do this command:

   ```bash
   sudo usermod -aG dialout $USER
   ```

   Then log out and log in again.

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

The file `dmx.py` has three classes:

| Class | Description |
|---|---|
| `DmxUniverse` | Sends the 512 DMX channels continuously |
| `DmxFixture` | Gives names to the channels of one light at a DMX address |
| `RgbwPar8` | The RGBW light of this project (8-channel mode) |

### 8.1 Run the demo

```bash
pixi run demo
```

The demo shows some colors, a dimmer fade, the strobe and an internal program.

### 8.2 Control the light with channel names

```python
import time
from dmx import DmxUniverse, RgbwPar8

with DmxUniverse() as dmx:            # default port: /dev/ttyUSB0
    par = RgbwPar8(dmx, address=1)    # address 1 = d001 on the display
    par.color(red=255, blue=255)      # purple, full dimmer
    time.sleep(2)
    par.set(dimmer=60)                # change one channel by its name
    time.sleep(2)
    par.strobe(200)                   # strobe: 0 = off, 1 to 255 = slow to fast
    time.sleep(2)
    print(par)                        # show all channel values
# At the end of the "with" block, all channels go to 0 and the signal stops.
```

Methods of `RgbwPar8`:

| Method | Description |
|---|---|
| `color(red, green, blue, white, dimmer=255)` | Set a fixed color. Strobe off, manual mode |
| `set(name=value, ...)` | Set one or more channels by name |
| `get(name)` | Get the value of one channel |
| `strobe(speed)` | 0 = no strobe, 1 to 255 = slow to fast |
| `program(mode, speed=128)` | Start an internal program (channel 7) |
| `off()` | Set all channels of the light to 0 |
| `state()` | Get all channel values as a dictionary |

Channel names: `dimmer`, `red`, `green`, `blue`, `white`, `strobe`, `mode`, `speed`.

### 8.3 Use more lights

Give each light a different address. The 8-channel light uses 8 channels.
Thus, the second light starts at address 9:

```python
left = RgbwPar8(dmx, address=1)    # display: d001
right = RgbwPar8(dmx, address=9)   # display: d009
```

Connect DMX OUT of the first light to DMX IN of the second light.

### 8.4 Add a different light

Make a subclass of `DmxFixture`. Give the channel names and the offsets.
The first channel of the light has offset 0.

```python
from dmx import DmxFixture

class RgbPar4(DmxFixture):
    CHANNELS = {"red": 0, "green": 1, "blue": 2, "dimmer": 3}
```

### 8.5 Use the channel numbers directly

```python
dmx.set(1, 255)          # one channel (the first channel is 1)
dmx.update({2: 255, 4: 255})  # some channels, other channels do not change
dmx.set_many([255, 0, 0, 255])  # all channels, other channels go to 0
```

## 9. Troubleshooting

### 9.1 Find a fault step by step

Do the steps in this sequence. Start at the light and go back to the software.
Do not go to the next step before the current step is correct. Write down each result.

| Step | Check | How | Correct result |
|---|---|---|---|
| 1 | Light has power | Look at the display | Display shows `d001` |
| 2 | Light operates alone | Use the internal program of the light (menu) | LEDs come on |
| 3 | DMX address | Look at the display | `d001` (or the address in your code) |
| 4 | Cable continuity | Multimeter, pin to pin, cable not connected | Pin 1–1, 2–2, 3–3 less than 1 Ω. No connection between pins |
| 5 | Polarity | Multimeter, adapter to XLR | A+ to pin 3, B− to pin 2, GND to pin 1 |
| 6 | Termination | Multimeter between pin 2 and pin 3, power off (section 3.4) | Approximately 60 Ω or 120 Ω |
| 7 | Computer finds the adapter | `ls -l /dev/serial/by-id/` | Line with `FTDI_FT232R_USB_UART` |
| 8 | Adapter sends | TXD LED on the adapter | LED flashes or is on |
| 9 | Signal on the line | Oscilloscope between Data+ and Data− | Square signal, approximately ±2 V or more, clean edges |
| 10 | DMX timing | Logic analyzer with DMX512 decoder | BREAK ≥ 88 µs, MARK AFTER BREAK ≥ 8 µs, 250 kbit/s, 2 stop bits, start code 0 |
| 11 | Channel values | Logic analyzer, decoded frame | Values are the same as in your code |

If all steps are correct and the light does not operate, the cause is in the light or in its settings.

### 9.2 Known problems


| Problem | Possible cause | Action |
|---|---|---|
| `Permission denied` on the port | User is not in `dialout` | Do step 2 of section 3.5 |
| Port not found | Adapter not connected, or adapter has an other name | Do `ls /dev/serial/by-id/`. Use `--port` with the correct path |
| Wrong adapter used | More than one USB-UART connected | Use `--port /dev/serial/by-id/usb-FTDI_...` |
| Light stays off | A and B wires interchanged | Measure continuity: A+ to XLR pin 3, B− to XLR pin 2. Then correct the wires |
| Light stays off | Wrong address on the light | Set the address to `d001` |
| Light shows its own program | Channel 7 is not 0 | Set channel 7 to 0 |
| Light flickers or changes color at random | No terminator, long cable | Put a 120 Ω terminator at the DMX OUT of the last light (section 3.3) |

## 10. Files

| File | Description |
|---|---|
| `pixi.toml` | Project settings, dependencies and tasks |
| `dmx.py` | DMX classes: `DmxUniverse`, `DmxFixture`, `RgbwPar8` |
| `dmx_test.py` | Test script for the channels |
| `README.md` | This document |
| `docs/connection.svg` | Connection diagram |
| `docs/fixture.jpg` | Photo of the light and the adapter |
| `LICENSE` | MIT license |
| `pixi.lock` | Exact versions of the installed packages |

## 11. License

This project uses the MIT license. Refer to the `LICENSE` file.
