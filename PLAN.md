# Reticulum file transfer experiments

Goal: move the same text file between two machines over progressively more
"off-grid" links. The transfer command (`rncp`) stays the same throughout;
only the Reticulum interface underneath changes.

## Starting state (2026-12-26)

| | Laptop | Pi (`iris.local`) |
|---|---|---|
| Hardware | ThinkPad T540 | Raspberry Pi 5 |
| rns version | 1.2.4 | 1.2.2 |
| rnsd | user service `reticulum.service` | user service `reticulum.service` |
| Link | TCP server on 4242 | TCP client to the laptop's LAN IP |
| AutoInterface | up, 0 peers | up, 0 peers |
| Firewall | ufw active | none active |
| bleak (for BLE RNodes) | not installed | not installed |

## Experiments

| # | Link | Needs internet? | Needs router? | Status |
|---|---|---|---|---|
| 1 | TCP over LAN | no | yes | **done**: 106 bytes in 1.0 s, checksums match |
| 2 | Same, with the router's internet uplink unplugged | no | yes | to do |
| 3 | AutoInterface over WiFi/Ethernet (IPv6 link-local) | no | not with a direct cable | probably blocked by ufw |
| 4 | LoRa via two RNodes (Heltec v3 and v4) | no | no | **done** at close range: file both ways, checksums match |
| 5 | Bluetooth PAN between the machines | no | no | optional |
| 6 | TCP across the real internet (different networks) | yes | yes | optional |
| 7 | LXMF messages, laptop and Pi, over LAN TCP | no | yes | **done**: both directions, signatures valid |
| 8 | LXMF messages, phone and laptop | no | yes | waiting on phone app |
| 9 | LXMF messages over LoRa | no | no | **done** at close range: both directions |
| 10 | LoRa range test: move one end away, vary SF and power | no | no | to do |
| 11 | LoRa through a RAK4631 repeater, on the desk | no | no | **done**: 6 of 6 pings at 2 hops, direct packets ignored |
| 12 | LoRa through the repeater, ends out of direct range | no | no | planned for 2026-12-27, steps on the project page |
| 13 | Second repeater, 3 hops | no | no | to do |

For each run, record: link, file size, elapsed time, checksum match, and
(for LoRa) frequency, bandwidth, SF, CR, TX power, distance.

### Isolating a link
Reticulum picks a path by itself, so a "LoRa" test can silently go over WiFi.
Disable the other interfaces in `~/.reticulum/config` on both ends, restart
rnsd, and confirm with `rnpath <destination>` and the `rnstatus` counters.

### LoRa
Two radios are needed, one per machine, on the same band and with matching
frequency, bandwidth, SF and CR. Attach antennas before powering on.
`rnodeconf --autoinstall` flashes supported boards, which replaces the
firmware already on them (Meshtastic, MeshCore, ...).
Start with small files: LoRa runs at roughly 1-20 kbps depending on settings.

### Repeater
An RNode alone is only a radio. A repeater ("transport node") also needs
Reticulum running behind it: either a small computer with
`enable_transport = Yes`, or a board running the third-party
[microReticulum firmware](https://github.com/attermann/microReticulum_Firmware)
in transport mode.

- RAK4631: in use, running microReticulum 1.86 in transport mode. Restart it once
  after setup: on its first start it could not save routes.
- To do: solder a screen to the RAK4631 (128x64 SSD1306, I2C address 0x3C).
- To do: add a RAK15001 flash module before leaving it unattended. It has only
  28 KB of storage, and others report failures after a few days without the module.
- Spare Heltec: usable if it is a v3 or v4, with higher power draw.
- Heltec T096: not listed by the official RNode firmware or microReticulum.

Radio settings must match the other nodes. `rnpath -t` should show an extra hop.

### Bluetooth
Reticulum has no native computer-to-computer Bluetooth interface. It can:
- reach an RNode over Bluetooth instead of USB (`port = ble://`, needs `bleak`)
- run over a Bluetooth PAN, which is just another network interface
- in principle, use an RFCOMM serial device with SerialInterface (untested)

## Sending a file

    rncp -p                                    # sender: note "Identity"
    rncp -l -a <sender identity> -s <folder>   # receiver: note "Listening on"
    rncp payloads/hello.txt <receiver hash>    # sender

When piping `rncp` output, set `PYTHONUNBUFFERED=1` or it can be lost.
