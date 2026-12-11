"""Chat logic for a WhatsApp-style bot, independent of any messaging platform.

A farmer only needs to do one thing: send the farm's location pin.
Adapters (see whatsapp_cloud.py) turn platform webhooks into `Incoming`
and send back the text this module returns.
"""
from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass
from typing import Callable

from .alerts import evaluate
from .data import FarmReading, read_farm

HELP = (
    "هلا! أنا رادار الجفاف، مجاني.\n"
    "أرسل لي موقع مزرعتك: اضغط المشبك ثم «الموقع» ثم «إرسال موقعك الحالي» وأنت داخل الحقل.\n"
    "وأرسل لك كل أسبوع حالة الحقل ووش تسوي."
)
SAVED = "تم حفظ مزرعتك. بيوصلك تقرير كل أسبوع. لإيقاف التقارير اكتب: إيقاف"
STOPPED = "تم إيقاف التقارير. أرسل موقعك في أي وقت عشان ترجع."
NO_FARM = "ما عندي موقع مزرعتك. أرسل الموقع من داخل الحقل."

STATUS_WORDS = {"حالة", "الحالة", "تقرير", "status"}
STOP_WORDS = {"إيقاف", "ايقاف", "وقف", "stop"}


@dataclass
class Incoming:
    sender: str  # phone number or chat id
    text: str | None = None
    lat: float | None = None
    lon: float | None = None


class FarmStore:
    """Tiny JSON file store: {sender: {"lat":..,"lon":..}}. Swap for a DB later."""

    def __init__(self, path: str):
        self.path = path
        self._lock = threading.Lock()

    def _load(self) -> dict:
        if not os.path.exists(self.path):
            return {}
        with open(self.path, encoding="utf-8") as f:
            return json.load(f)

    def all(self) -> dict:
        with self._lock:
            return self._load()

    def get(self, sender: str):
        return self.all().get(sender)

    def put(self, sender: str, lat: float, lon: float) -> None:
        with self._lock:
            d = self._load()
            d[sender] = {"lat": lat, "lon": lon}
            self._save(d)

    def delete(self, sender: str) -> None:
        with self._lock:
            d = self._load()
            d.pop(sender, None)
            self._save(d)

    def _save(self, d: dict) -> None:
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)


def report_for(lat: float, lon: float, reader: Callable[[float, float], FarmReading] = read_farm) -> str:
    return evaluate(reader(lat, lon)).text()


def handle(msg: Incoming, store: FarmStore, reader: Callable[[float, float], FarmReading] = read_farm) -> str:
    if msg.lat is not None and msg.lon is not None:
        if not (16 <= msg.lat <= 33 and 34 <= msg.lon <= 56):
            return "الموقع هذا خارج المملكة. الخدمة حاليا للمزارع داخل السعودية."
        store.put(msg.sender, msg.lat, msg.lon)
        return SAVED + "\n\n" + report_for(msg.lat, msg.lon, reader)

    word = (msg.text or "").strip().lower()
    if word in STOP_WORDS:
        store.delete(msg.sender)
        return STOPPED
    if word in STATUS_WORDS:
        farm = store.get(msg.sender)
        if not farm:
            return NO_FARM
        return report_for(farm["lat"], farm["lon"], reader)
    return HELP
