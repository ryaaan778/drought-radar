"""Command line:
    python -m drought_radar check 26.45 43.75     report for one point
    python -m drought_radar chat                  try the bot in the terminal
    python -m drought_radar weekly --store farms.json [--send]
"""
from __future__ import annotations

import argparse

from .alerts import evaluate
from .bot import FarmStore, Incoming, handle
from .data import read_farm


def main() -> None:
    p = argparse.ArgumentParser(prog="drought_radar")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check"); c.add_argument("lat", type=float); c.add_argument("lon", type=float)
    ch = sub.add_parser("chat"); ch.add_argument("--store", default="farms.json")
    w = sub.add_parser("weekly"); w.add_argument("--store", default="farms.json"); w.add_argument("--send", action="store_true")
    a = p.parse_args()

    if a.cmd == "check":
        r = read_farm(a.lat, a.lon)
        print(evaluate(r).text())
        if r.errors:
            print("\n[errors]", *r.errors, sep="\n")
    elif a.cmd == "chat":
        store = FarmStore(a.store)
        print("اكتب رسالة، أو أرسل موقع بهالشكل:  26.45,43.75   (Ctrl+C للخروج)")
        while True:
            t = input("> ").strip()
            parts = t.replace("،", ",").split(",")
            try:
                msg = Incoming("local", lat=float(parts[0]), lon=float(parts[1]))
            except (ValueError, IndexError):
                msg = Incoming("local", text=t)
            print(handle(msg, store), "\n")
    elif a.cmd == "weekly":
        from .weekly import run
        print(f"{run(a.store, send=a.send)} farms")


if __name__ == "__main__":
    main()
