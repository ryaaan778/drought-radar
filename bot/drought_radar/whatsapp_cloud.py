"""Adapter for the WhatsApp Business Cloud API (Meta). Not connected by default.

Needs these environment variables, from your own Meta developer app:
    WHATSAPP_TOKEN        access token
    WHATSAPP_PHONE_ID     phone number id
    WHATSAPP_VERIFY_TOKEN any secret string you also type in Meta's webhook settings
    FARMS_FILE            path of the JSON store (default farms.json)

Run the webhook:  pip install flask  &&  python -m drought_radar.whatsapp_cloud
See docs/whatsapp-setup.md.
"""
from __future__ import annotations

import json
import os
import urllib.request

from .bot import FarmStore, Incoming, handle

GRAPH = "https://graph.facebook.com/v21.0"


def send_text(to: str, text: str) -> None:
    token, phone_id = os.environ["WHATSAPP_TOKEN"], os.environ["WHATSAPP_PHONE_ID"]
    body = {"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": text[:4000]}}
    req = urllib.request.Request(
        f"{GRAPH}/{phone_id}/messages", data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=30).read()


def parse(payload: dict) -> list[Incoming]:
    """Turn a Cloud API webhook payload into Incoming messages."""
    out = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            for m in change.get("value", {}).get("messages", []):
                if m.get("type") == "location":
                    loc = m["location"]
                    out.append(Incoming(m["from"], lat=float(loc["latitude"]), lon=float(loc["longitude"])))
                elif m.get("type") == "text":
                    out.append(Incoming(m["from"], text=m["text"]["body"]))
                else:
                    out.append(Incoming(m["from"], text=""))
    return out


def create_app():
    from flask import Flask, request  # optional dependency

    app = Flask(__name__)
    store = FarmStore(os.environ.get("FARMS_FILE", "farms.json"))

    @app.get("/webhook")
    def verify():
        if request.args.get("hub.verify_token") == os.environ.get("WHATSAPP_VERIFY_TOKEN"):
            return request.args.get("hub.challenge", "")
        return "forbidden", 403

    @app.post("/webhook")
    def receive():
        for msg in parse(request.get_json(force=True, silent=True) or {}):
            send_text(msg.sender, handle(msg, store))
        return "ok"

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
