# reticulum-experiments

Moving files and messages between computers with [Reticulum](https://reticulum.network/),
with and without the internet: first over a local network, then over LoRa radio.

Reticulum is an encrypted networking stack that runs over many kinds of link.
The programs on top (`rncp` for files, LXMF for messages) work the same way
whichever link is underneath.

## Results so far

| Date | Experiment | Link | Result |
|---|---|---|---|
| 2026-12-26 | Send a 106-byte text file, laptop → Pi | TCP over local WiFi | Worked, 1.0 s, checksums match |
| 2026-12-26 | Send a message, laptop → Pi | TCP over local WiFi | Delivered in 0.1 s, signature valid |
| 2026-12-26 | Send a message, Pi → laptop | TCP over local WiFi | Delivered in 0.9 s, signature valid |

These are single runs, so treat the times as rough. The router was still online,
so running with the internet unplugged has not been tested yet.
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
```

- `rnsd` runs in the background on both machines and owns the network links.
  Other Reticulum programs connect through it.
- Automatic discovery (`AutoInterface`) is enabled on both machines, but they do
  not find each other yet. The laptop's firewall is the likely cause.
- Versions tested: rns 1.2.4 and LXMF 0.9.7 (laptop), rns 1.2.2 and LXMF 0.9.6 (Pi).
  Newer releases are available.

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
    Laptop -.- R1["RNode"]
    R1 -.->|"LoRa radio"| R2["RNode"]
    R2 -.- Pi
```

Solid lines work today. Dotted lines are planned.

## Install

On each computer, with Python 3 and [pipx](https://pipx.pypa.io/):

    pipx install rns         # Reticulum, plus rnsd, rncp, rnstatus, rnodeconf
    pipx install nomadnet    # optional: terminal messaging app, includes LXMF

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
    rncp -l -a <sender identity> -s <save folder>    # receiver: note "Listening on"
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
| Android | [Sideband](https://github.com/markqvist/Sideband/releases/latest) | By Reticulum's author. Install the `.apk` from the release page |
| Android | [Columba](https://github.com/torlando-tech/columba) | Early access on [Google Play](https://play.google.com/store/apps/details?id=network.columba.app) |
| iPhone | [Retichat](https://apps.apple.com/us/app/retichat/id6762225314) | On the App Store, needs iOS 17.6. Mixed reviews |
| iPhone | [Ratspeak](https://testflight.apple.com/join/AzzW4Jg6) | TestFlight beta |

We have not tested any of these yet. To connect one, join the same WiFi and add a
TCP connection to the laptop's local address on port 4242. Then have the phone
and the laptop's messaging app each announce, and send a message.
