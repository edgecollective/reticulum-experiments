# Install Reticulum in one folder, and remove it cleanly

For a person or an AI agent who wants to try Reticulum as a contained experiment,
without changing the rest of the computer. Nothing here needs `sudo` except USB
radio access. Written for Linux, including Raspberry Pi OS.

For a permanent install, radio flashing and the experiments themselves, see
[the project page](https://edgecollective.io/reticulum-experiments/) or `index.html`.

## Rules for agents

- Keep everything in the folder you cloned. Pass `--config "$PWD/rnsconfig"` to
  **every** Reticulum command. Without it, they create and use `~/.reticulum`.
- Before starting, run the checks below. If Reticulum is already in use, leave
  its config, service and processes alone.
- Ask the person before: flashing a radio (it erases the board's firmware and
  keys), transmitting by radio (they must confirm the antenna is attached and the
  frequency is legal there), opening a firewall port, connecting to a public
  Reticulum network, using `sudo`, or installing a background service.
- Never commit `rnsconfig/`. It holds private keys. `.gitignore` already covers it.
- Stop only processes you started.

## 1. Check first

    python3 --version                                  # we tested 3.12
    python3 -m venv --help >/dev/null && echo venv ok  # else: sudo apt install python3-venv
    ls -d ~/.reticulum /etc/reticulum ~/.config/reticulum 2>/dev/null   # existing config?
    pgrep -af rnsd                                     # already running?
    ss -ltn | grep -E ':(4242|4343) '                  # ports in use?

## 2. Install

    git clone https://github.com/edgecollective/reticulum-experiments.git
    cd reticulum-experiments
    python3 -m venv .venv
    .venv/bin/pip install rns==1.2.4 lxmf==0.9.7

This takes about 50 MB.

**Use the same version as the people you want to reach. Ours is 1.2.4.** From 1.6.2,
Reticulum refuses traffic that lacks a proof-of-work "stamp", which versions before
1.6 don't send ([changelog](https://github.com/markqvist/Reticulum/blob/master/Changelog.md)).
The failure is silent: routes aren't found, or links time out. File transfers in our
tests on 2026-12-26, between two instances on one computer:

| Versions | Result |
|---|---|
| 1.2.4 with 1.2.4, 1.2.9 with 1.2.9, 1.5.7 with 1.5.7 | Works |
| 1.2.4 with 1.5.7, or with 1.6.1, either direction | Works |
| 1.6.2 with 1.6.2 | Works, once the stamp is ready |
| 1.2.4 with 1.6.2, either direction | Fails |
| 1.5.7 sending to 1.6.2 | Fails |

- From 1.6.1, each new address computes its stamp once before it can be reached. It
  took 27 seconds on our laptop and will take longer on a small computer.
- **Don't use `rnsh` (remote shell) with 1.2.4.** Version 1.3.9 fixed a critical
  security flaw in it. Nothing in this project uses it.

## 3. Prove it works

    scripts/selftest.sh

This runs two temporary instances on this computer, sends a file between them and
cleans up. It takes about 15 seconds and should print `PASS`. With
version 1.6.1 or newer it can take two minutes, while it computes a stamp. It uses no radio,
and no network beyond this computer.

## 4. Configure

    mkdir -p rnsconfig received
    cat > rnsconfig/config <<'CONF'
    [reticulum]
      enable_transport = No
      share_instance = Yes
      instance_name = rns-experiment
      shared_instance_port = 47428
      instance_control_port = 47429

    [logging]
      loglevel = 3

    [interfaces]
    CONF

The separate `instance_name` (Linux) and ports (macOS, Windows) keep it apart from
any other Reticulum on the computer. It has no links yet, so it can't talk to
anything. Add one or more under `[interfaces]`:

**Accept a connection from another computer on the local network**

      [[TCP Server]]
        type = TCPServerInterface
        enabled = Yes
        listen_ip = 0.0.0.0
        listen_port = 4343

**Connect to that computer**

      [[TCP Client]]
        type = TCPClientInterface
        enabled = Yes
        target_host = OTHER_COMPUTER_ADDRESS
        target_port = 4343

**Use a LoRa radio** already flashed with RNode firmware. Every setting except
`port` and `txpower` must match on all radios:

      [[LoRa RNode]]
        type = RNodeInterface
        enabled = Yes
        port = /dev/serial/by-id/YOUR-BOARD
        frequency = 915000000
        bandwidth = 125000
        txpower = 7
        spreadingfactor = 8
        codingrate = 5

## 5. Run

    .venv/bin/rnsd --config "$PWD/rnsconfig"                # leave open; Ctrl-C stops it
    .venv/bin/rnstatus --config "$PWD/rnsconfig"            # in a second terminal

Send a file:

    .venv/bin/rncp --config "$PWD/rnsconfig" -p                              # sender: note Identity
    .venv/bin/rncp --config "$PWD/rnsconfig" -l -v -a SENDER_IDENTITY -s received   # receiver: note address
    .venv/bin/rncp --config "$PWD/rnsconfig" payloads/hello.txt RECEIVER_ADDRESS    # sender

Range and repeater test:

    .venv/bin/python scripts/range_test.py --config "$PWD/rnsconfig" respond         # fixed end
    .venv/bin/python scripts/range_test.py --config "$PWD/rnsconfig" walk ADDRESS    # moving end

When capturing output from these tools in a script, set `PYTHONUNBUFFERED=1`, or it
can be lost.

## How it interacts with the system

| What | Effect |
|---|---|
| Files | All in this folder: programs in `.venv/`, settings and private keys in `rnsconfig/`. pip also keeps its usual download cache in `~/.cache/pip` |
| `~/.reticulum` | Untouched, as long as every command has `--config` |
| Background services | None. It runs only while `rnsd` is open, and doesn't start at boot |
| Network ports | None until you add a link. The TCP server above opens 4343 to the local network. Reticulum's default config also turns on `AutoInterface`, which announces itself on the local network over UDP; the config above leaves it out |
| Local sockets | `@rns/rns-experiment` on Linux |
| Internet | Only for installing and downloading firmware. It joins no public network unless you add one |
| Firewall | Unchanged. If one is active, incoming connections on 4343 need allowing |
| USB radio | One program can use a radio at a time. Your user needs permission for serial ports: `sudo usermod -aG dialout $USER`, then log in again |
| Radio | With the LoRa link enabled, it transmits whenever there is something to send, including announcements |
| `rnodeconf` (flashing) | Writes firmware downloads and signing keys to `~/.config/rnodeconf`, not this folder. To keep them here, run it as `HOME="$PWD/rnsconfig" .venv/bin/rnodeconf ...` |
| Other apps | It doesn't change how other programs use the network. It isn't a VPN and adds no network device |

### On a Farm Hack Box

Clone this into its own folder, such as one in your home folder, not into
`/srv/farmhack`. The [Farmhackbox-peek](https://github.com/FarmHack/Farmhackbox-peek)
site is static pages and doesn't need changing for any of this. We haven't tested on
a Farm Hack Box, so run the checks in step 1 there first.

## Uninstall

1. Stop `rnsd` and any other command from this folder with Ctrl-C.
2. Copy anything you want to keep, such as `received/` or `range-*.csv`. Deleting
   `rnsconfig/` permanently deletes this install's keys, and so its addresses.
3. Delete the folder:

       cd .. && rm -r reticulum-experiments

4. Only if you did these things:
   - ran `rnodeconf` without changing `HOME`: `~/.config/rnodeconf` holds its files.
     Look before deleting, because another Reticulum install may use it.
   - joined the `dialout` group: `sudo gpasswd -d $USER dialout`
   - opened a firewall port: remove that rule.
   - ran a command without `--config`: it created `~/.reticulum`. Delete that only
     if step 1 showed it didn't exist before.

A flashed radio keeps its new firmware. To go back, flash the old firmware with its
own installer.
