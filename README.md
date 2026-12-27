# reticulum-experiments

Moving files and messages between computers with [Reticulum](https://reticulum.network/),
with and without the internet: first over a local network, then over LoRa radio.

Reticulum is an encrypted networking stack that runs over many kinds of link.
The programs on top (`rncp` for files, LXMF for messages) work the same way
whichever link is underneath.

- **[Project page](https://edgecollective.io/reticulum-experiments/)**: results, full
  setup steps, radio firmware, and the repeater field test.
- **[INSTALL.md](INSTALL.md)**: install in one folder, how it interacts with your
  system, and how to uninstall. **AI agents: start here.**

## Results so far

| Date | Experiment | Link | Result |
|---|---|---|---|
| 2026-12-26 | Send a 106-byte text file, laptop → Pi | TCP over local WiFi | Worked, 1.0 s, checksums match |
| 2026-12-26 | Send a message, laptop → Pi | TCP over local WiFi | Delivered in 0.1 s, signature valid |
| 2026-12-26 | Send a message, Pi → laptop | TCP over local WiFi | Delivered in 0.9 s, signature valid |
| 2026-12-26 | Send the same file, laptop → Pi | **LoRa only** | Worked, 5.3 s, checksums match |
| 2026-12-26 | Send the same file, Pi → laptop | **LoRa only** | Worked, 6.2 s, checksums match |
| 2026-12-26 | Send a message, laptop → Pi | **LoRa only** | Delivered in 2.9 s, signature valid |
| 2026-12-26 | Send a message, Pi → laptop | **LoRa only** | Delivered in 3.4 s, signature valid |
| 2026-12-26 | 6 pings, laptop → Pi and back | **LoRa only**, direct | 6 of 6, 1 hop, about 0.9 s |
| 2026-12-26 | 6 pings, laptop → Pi and back | **LoRa, through a RAK4631 repeater** | 6 of 6, 2 hops, usually about 3 s |

These are single runs, so treat the times as rough. For the LoRa runs, every
other Reticulum link was disabled on both machines. The radios were close
together, so range has not been tested. For the repeater run, the laptop ignored
everything it heard directly from the Pi.
See [PLAN.md](PLAN.md) for what comes next.

## Current setup

```mermaid
flowchart LR
    subgraph laptop["Laptop (Linux)"]
        LA["rncp, NomadNet, MeshChat"] --> LR["rnsd<br/>TCP server, port 4242"]
    end
    subgraph pi["Raspberry Pi 5"]
        PR["rnsd<br/>TCP client"] --> PA["rncp, NomadNet"]
    end
    LR <-->|"TCP over local WiFi"| PR
    LR --- H3["Heltec v3<br/>RNode"]
    H3 <-->|"LoRa, 915 MHz"| H4["Heltec v4<br/>RNode"]
    H4 --- PR
```

| LoRa setting | Value |
|---|---|
| Frequency | 915 MHz |
| Bandwidth | 125 kHz |
| Spreading factor | 8 |
| Coding rate | 5 (4/5) |
| Transmit power | 7 dBm |
| Resulting data rate | 3.12 kbps |
| RNode firmware | 1.86 on both boards |

- `rnsd` runs in the background on both machines and owns the network links.
  Other Reticulum programs connect through it.
- Automatic discovery (`AutoInterface`) is enabled on both machines, but they do
  not find each other yet. The laptop's firewall is the likely cause.
- Versions tested: rns 1.2.4 and LXMF 0.9.7 (laptop), rns 1.2.2 and LXMF 0.9.6 (Pi).
  Use 1.2.4 for now: see [INSTALL.md](INSTALL.md) for why it can't talk to 1.6.2.

### What happens in a file transfer

```mermaid
sequenceDiagram
    participant L as Laptop (rncp)
    participant P as Pi (rncp -l)
    L->>P: Request path to the Pi's address
    P-->>L: Path found
    L->>P: Establish encrypted link and identify
    Note over P: Check sender is allowed
    L->>P: Send file
    P-->>L: Confirm receipt
```

### Where this is heading

```mermaid
flowchart LR
    Phone["Phone<br/>Sideband or similar"] -.->|WiFi| Laptop
    Laptop <-->|"WiFi (working)"| Pi["Raspberry Pi"]
    Laptop --- R1["RNode<br/>Heltec v3"]
    R1 <-->|"LoRa (working)"| R2["RNode<br/>Heltec v4"]
    R2 --- Pi
    R1 -.-> Rep["Repeater<br/>RAK4631"]
    Rep -.-> R2
```

Solid lines work today. Dotted lines are planned.

## Install

On each computer, with Python 3 and [pipx](https://pipx.pypa.io/):

    pipx install rns==1.2.4  # Reticulum, plus rnsd, rncp, rnstatus, rnodeconf
    pipx install nomadnet==1.0.3  # optional: terminal messaging app, includes LXMF
    pipx runpip nomadnet install rns==1.2.4 lxmf==0.9.7    # keep the versions matched

Run `rnsd` once to create `~/.reticulum/config`. Then add a link under
`[interfaces]`. On the first computer:

    [[TCP Server]]
      type = TCPServerInterface
      enabled = Yes
      listen_ip = 0.0.0.0
      listen_port = 4242

On the second:

    [[TCP Client]]
      type = TCPClientInterface
      enabled = Yes
      target_host = <first computer's address>
      target_port = 4242

Restart `rnsd` on both and check the link with `rnstatus`.

### Add a LoRa radio

Attach the antenna before powering the board. Flashing replaces whatever
firmware is on it. This asks for the board type and band:

    rnodeconf <serial port> --autoinstall

Then add this under `[interfaces]` on each computer and restart `rnsd`. Every
setting except `port` and `txpower` must match on both ends. Choose a frequency
and power that are legal where you are; 915 MHz suits the US.

    [[LoRa RNode]]
      type = RNodeInterface
      enabled = Yes
      port = /dev/serial/by-id/<your board>
      frequency = 915000000
      bandwidth = 125000
      txpower = 7
      spreadingfactor = 8
      codingrate = 5

To be sure a test really uses LoRa, set `enabled = No` on the other interfaces
at both ends, and check the route with `rnpath -t`.

If a Heltec v4 had to be put in bootloader mode by hand, `--autoinstall` can stop
with "RNode did not respond". Press RST, then set it up without reflashing:

    rnodeconf <port> --rom --platform ESP32 --product c3 --model c8 --hwrev 1
    rnodeconf <port> --firmware-hash <last 32 bytes of the firmware .bin, in hex>

| Software | What it is for |
|---|---|
| [Reticulum](https://github.com/markqvist/Reticulum) ([manual](https://reticulum.network/manual/), [PyPI](https://pypi.org/project/rns/)) | The network stack and command line tools |
| [LXMF](https://github.com/markqvist/LXMF) | The messaging format the apps below share |
| [NomadNet](https://github.com/markqvist/NomadNet) | Messaging in the terminal |
| [MeshChat](https://github.com/liamcottle/reticulum-meshchat) | Messaging in a web browser |
| [Sideband](https://github.com/markqvist/Sideband) | Messaging on Android and desktop |
| [RNode firmware](https://github.com/markqvist/RNode_Firmware) | Turns a supported LoRa board into a Reticulum radio |

## Try it

### Send a file

    rncp -p                                          # sender: note "Identity"
    rncp -l -v -a <sender identity> -s <save folder> # receiver: note "Listening on"
    rncp payloads/hello.txt <receiver address>       # sender

Compare `sha256sum` on both ends. When piping `rncp` output, set
`PYTHONUNBUFFERED=1`, or the output can be lost.

### Send a message

[scripts/lxmf_test.py](scripts/lxmf_test.py) sends one message and waits for
confirmed delivery. It needs the `lxmf` package, which NomadNet's environment has:

    PY=~/.local/share/pipx/venvs/nomadnet/bin/python
    $PY scripts/lxmf_test.py --timeout 60 receive             # receiver: prints its address
    $PY scripts/lxmf_test.py send <address> "hello there"     # sender

## Messaging from a phone

| Phone | App | Notes |
|---|---|---|
| Android | [Sideband 2.3.1](https://github.com/markqvist/Sideband/releases/tag/2.3.1) | By Reticulum's author. Install the `.apk`. Newer versions probably can't reach rns 1.2.4 |
| Android | [Columba](https://github.com/torlando-tech/columba) | Early access on [Google Play](https://play.google.com/store/apps/details?id=network.columba.app) |
| iPhone | [Retichat](https://apps.apple.com/us/app/retichat/id6762225314) | On the App Store, needs iOS 17.6. Mixed reviews |
| iPhone | [Ratspeak](https://testflight.apple.com/join/AzzW4Jg6) | TestFlight beta |

We have not tested any of these yet. To connect one, join the same WiFi and add a
TCP connection to the laptop's local address on port 4242. Then have the phone
and the laptop's messaging app each announce, and send a message.
