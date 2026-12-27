#!/usr/bin/env python3
"""Range and repeater test over Reticulum.

  Fixed end:    range_test.py respond              prints an address, then confirms every ping
  Moving end:   range_test.py walk <address>       pings regularly and logs each result to a CSV

While walking, type a note ("at the oak tree") and press Enter to log it.
Needs only the rns package. If it was installed with pipx, run this with:
  ~/.local/share/pipx/venvs/rns/bin/python scripts/range_test.py ...
"""
import argparse, csv, os, sys, threading, time
import RNS

APP, ASPECT = "rangetest", "ping"


def respond(a):
    path = os.path.join(RNS.Reticulum.configdir, "range_test_identity")
    identity = RNS.Identity.from_file(path) if os.path.isfile(path) else None
    if identity is None:
        identity = RNS.Identity()
        identity.to_file(path)  # keep the same address between runs
    dest = RNS.Destination(identity, RNS.Destination.IN, RNS.Destination.SINGLE, APP, ASPECT)
    dest.set_proof_strategy(RNS.Destination.PROVE_ALL)
    dest.set_packet_callback(
        lambda data, pkt: print(f"{time.strftime('%H:%M:%S')}  ping {data.decode(errors='replace')}", flush=True))
    print(f"address: {dest.hash.hex()}", flush=True)
    while True:
        dest.announce()
        time.sleep(a.announce_every)


def walk(a, reticulum):
    target = bytes.fromhex(a.address)
    out = a.log or time.strftime("range-%Y%m%d-%H%M%S.csv")
    f = open(out, "w", newline="")
    log = csv.writer(f)
    log.writerow(["time", "ping", "result", "seconds", "hops", "rssi_dbm", "snr_db", "note"])
    lock = threading.Lock()

    def record(*row):
        with lock:
            log.writerow([time.strftime("%Y-%m-%dT%H:%M:%S"), *row])
            f.flush()

    def notes():
        for line in sys.stdin:
            if line.strip():
                record("", "note", "", "", "", "", line.strip())
                print(f"          noted: {line.strip()}", flush=True)

    threading.Thread(target=notes, daemon=True).start()
    print(f"logging to {out}; Ctrl-C to stop", flush=True)

    sent = ok = n = 0
    try:
        while a.count == 0 or n < a.count:
            n += 1
            began = time.time()
            result, secs, hops, rssi, snr = "no route", "", "", "", ""
            if not RNS.Transport.has_path(target):
                RNS.Transport.request_path(target)
                while not RNS.Transport.has_path(target) and time.time() - began < a.timeout:
                    time.sleep(0.1)
            identity = RNS.Identity.recall(target)
            if identity and RNS.Transport.has_path(target):
                hops = RNS.Transport.hops_to(target)
                dest = RNS.Destination(identity, RNS.Destination.OUT, RNS.Destination.SINGLE, APP, ASPECT)
                receipt = RNS.Packet(dest, str(n).encode()).send()
                until = time.time() + a.timeout
                while receipt and receipt.status != RNS.PacketReceipt.DELIVERED and time.time() < until:
                    time.sleep(0.05)
                if receipt and receipt.status == RNS.PacketReceipt.DELIVERED:
                    result, secs = "ok", round(receipt.get_rtt(), 2)
                    if receipt.proof_packet is not None:
                        h = receipt.proof_packet.packet_hash
                        rssi, snr = reticulum.get_packet_rssi(h), reticulum.get_packet_snr(h)
                        rssi, snr = ("" if v is None else v for v in (rssi, snr))
                else:
                    result = "lost"
            if result != "ok":
                # Forget the route so the next ping looks for a new one, e.g. via a repeater.
                reticulum.drop_path(target)
                RNS.Transport.expire_path(target)
            sent += 1
            ok += result == "ok"
            record(n, result, secs, hops, rssi, snr, "")
            print(f"{time.strftime('%H:%M:%S')}  #{n:<4} {result:<9} {secs!s:>5}s  hops={hops!s:<2} "
                  f"rssi={rssi!s:<5} snr={snr!s:<5} [{ok}/{sent} ok]", flush=True)
            if a.count == 0 or n < a.count:
                time.sleep(max(0, a.every - (time.time() - began)))
    except KeyboardInterrupt:
        pass
    print(f"\n{ok} of {sent} pings confirmed. Log: {out}", flush=True)
    return ok


def ignore_direct():
    """Drop packets that no repeater has forwarded, to rehearse being out of range."""
    inbound = RNS.Transport.inbound

    def filtered(raw, interface=None, *args, **kwargs):
        if type(interface).__name__ == "RNodeInterface" and len(raw) > 2 and raw[1] == 0:
            return
        return inbound(raw, interface, *args, **kwargs)

    RNS.Transport.inbound = staticmethod(filtered)


def main():
    p = argparse.ArgumentParser(description="Range and repeater test over Reticulum")
    p.add_argument("--config", help="alternative Reticulum config folder")
    sub = p.add_subparsers(dest="mode", required=True)
    r = sub.add_parser("respond", help="run at the fixed end")
    r.add_argument("--announce-every", type=float, default=120, metavar="SECONDS")
    w = sub.add_parser("walk", help="run at the moving end")
    w.add_argument("address")
    w.add_argument("--every", type=float, default=20, metavar="SECONDS")
    w.add_argument("--timeout", type=float, default=12, metavar="SECONDS")
    w.add_argument("--count", type=int, default=0, help="stop after this many pings (0 = keep going)")
    w.add_argument("--log", help="CSV file to write")
    w.add_argument("--only-via-repeater", action="store_true",
                   help="desk rehearsal: ignore anything heard directly. Needs --config with "
                        "share_instance = No, and rnsd stopped so the radio is free")
    a = p.parse_args()

    if a.mode == "walk" and a.only_via_repeater:
        ignore_direct()
    reticulum = RNS.Reticulum(configdir=a.config, loglevel=RNS.LOG_ERROR)
    if a.mode == "respond":
        try:
            respond(a)
        except KeyboardInterrupt:
            pass
        RNS.exit(0)
    if a.only_via_repeater and reticulum.is_connected_to_shared_instance:
        sys.exit("--only-via-repeater needs its own Reticulum instance; see --help")
    good = walk(a, reticulum)
    sys.stdout.flush()
    RNS.exit(0 if good else 1)


if __name__ == "__main__":
    main()
