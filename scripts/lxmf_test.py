#!/usr/bin/env python3
"""Minimal LXMF message test, using the Reticulum instance already running.

  receive:  lxmf_test.py receive [--timeout 60]     (prints its address, exits after one message)
  send:     lxmf_test.py send <address> "text"      (exits 0 only once delivery is confirmed)

Needs the lxmf package. If NomadNet was installed with pipx, its Python has it:
  ~/.local/share/pipx/venvs/nomadnet/bin/python scripts/lxmf_test.py ...
Each run uses a fresh throwaway identity.
"""
import argparse, sys, tempfile, threading, time
import LXMF, RNS


def finish(code):
    sys.stdout.flush()
    RNS.exit(code)


def main():
    p = argparse.ArgumentParser(description="Minimal LXMF message test")
    p.add_argument("--timeout", type=float, default=30)
    sub = p.add_subparsers(dest="mode", required=True)
    sub.add_parser("receive")
    s = sub.add_parser("send")
    s.add_argument("address")
    s.add_argument("text")
    a = p.parse_args()

    RNS.Reticulum(loglevel=RNS.LOG_ERROR)
    with tempfile.TemporaryDirectory() as store:
        router = LXMF.LXMRouter(storagepath=store)
        me = router.register_delivery_identity(RNS.Identity(), display_name="lxmf-test")
        deadline = time.time() + a.timeout

        if a.mode == "receive":
            got = threading.Event()

            def on_message(m):
                print(f"received: {m.content_as_string()!r} "
                      f"signature_valid={m.signature_validated}", flush=True)
                got.set()

            router.register_delivery_callback(on_message)
            router.announce(me.hash)
            print(f"address: {me.hash.hex()}", flush=True)
            ok = got.wait(a.timeout)
            time.sleep(1)  # let the delivery proof go out
            if not ok:
                print("no message before timeout", flush=True)
            finish(0 if ok else 1)

        target = bytes.fromhex(a.address)
        # Announce first: the receiver needs our public key to verify the signature.
        router.announce(me.hash)
        time.sleep(2)
        start = time.time()
        if not RNS.Transport.has_path(target):
            RNS.Transport.request_path(target)
        while (identity := RNS.Identity.recall(target)) is None or not RNS.Transport.has_path(target):
            if time.time() > deadline:
                print("no path to address", flush=True)
                finish(1)
            time.sleep(0.1)
        dest = RNS.Destination(identity, RNS.Destination.OUT, RNS.Destination.SINGLE, "lxmf", "delivery")
        msg = LXMF.LXMessage(dest, me, a.text, title="test", desired_method=LXMF.LXMessage.DIRECT)
        router.handle_outbound(msg)
        while msg.state != LXMF.LXMessage.DELIVERED and time.time() < deadline:
            time.sleep(0.05)
        ok = msg.state == LXMF.LXMessage.DELIVERED
        print(f"{'delivered' if ok else 'NOT delivered'} after {time.time()-start:.1f}s, "
              f"hops={RNS.Transport.hops_to(target)}", flush=True)
        finish(0 if ok else 1)


if __name__ == "__main__":
    main()
