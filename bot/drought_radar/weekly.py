"""Weekly job: read every saved farm and send its report.

Run from cron or a scheduled GitHub Action:
    python -m drought_radar weekly --store farms.json            # dry run, prints
    python -m drought_radar weekly --store farms.json --send     # sends through WhatsApp Cloud API
"""
from __future__ import annotations

import time

from .bot import FarmStore, report_for


def run(store_path: str, send: bool = False, pause: float = 1.0) -> int:
    store = FarmStore(store_path)
    sender = None
    if send:
        from .whatsapp_cloud import send_text  # imported only when really sending
        sender = send_text
    n = 0
    for phone, farm in store.all().items():
        text = report_for(farm["lat"], farm["lon"])
        if sender:
            sender(phone, text)
        else:
            print(f"--- {phone} ---\n{text}\n")
        n += 1
        time.sleep(pause)  # be gentle with the free data services
    return n
