"""Turn a FarmReading into one simple Arabic alert with what to do.

Rules are deliberately simple so a farmer (and a reviewer) can understand them.
Satellite vegetation (NDVI / NDMI) is the main signal for irrigated fields;
ERA5-Land soil moisture is a ~9 km regional signal, so it only supports the call.
"""
from __future__ import annotations

from dataclasses import dataclass

from .data import FarmReading

LEVELS = ("green", "amber", "red", "bare", "unknown")

TITLES = {
    "green": "الحقل بخير",
    "amber": "انتبه للحقل",
    "red": "تنبيه جفاف",
    "bare": "ما في زرع واضح",
    "unknown": "ما قدرنا نقرأ الأرض",
}

# General, well-established water-saving practices. No fertilizer or pesticide advice.
ACTIONS = {
    "green": [
        "استمر على جدول الري الحالي.",
        "افحص خطوط التنقيط مرة في الأسبوع.",
    ],
    "amber": [
        "اسقِ في الليل أو الصبح بدري عشان يقل التبخر.",
        "افحص خطوط التنقيط والرشاشات وصلّح أي تسريب.",
    ],
    "red": [
        "زد الري على هذا الحقل هالأسبوع، ويكون في الليل أو الصبح بدري.",
        "افحص المضخة وخطوط الري اليوم، وغطِّ التربة حول النبات بقش أو مخلفات نباتية عشان تحفظ الرطوبة.",
    ],
    "bare": [
        "إذا كان الحقل مزروع، تأكد من الموقع وأرسله من وسط الحقل.",
    ],
    "unknown": [
        "بنحاول مرة ثانية الأسبوع الجاي.",
    ],
}

GUIDANCE_NOTE = "هذي نصائح عامة. لنصيحة تناسب محصولك تواصل مع مكتب الإرشاد الزراعي في وزارة البيئة والمياه والزراعة."


@dataclass
class Alert:
    level: str
    title: str
    reason: str
    actions: list[str]
    ndvi: float | None = None
    ndmi: float | None = None
    soil_now: float | None = None
    soil_avg: float | None = None
    scene_date: str | None = None

    def text(self, farm_name: str = "مزرعتك") -> str:
        lines = [f"رادار الجفاف: {farm_name}", f"الحالة: {self.title}", self.reason, "", "وش تسوي:"]
        lines += [f"{i}. {a}" for i, a in enumerate(self.actions, 1)]
        lines += ["", GUIDANCE_NOTE]
        return "\n".join(lines)


def evaluate(r: FarmReading) -> Alert:
    scenes = [s for s in r.scenes if s.get("ndvi") is not None]
    soil_avg = None
    if r.soil_monthly:
        vals = [v for _, v in r.soil_monthly]
        soil_avg = sum(vals) / len(vals)
    soil_low = r.soil_now is not None and soil_avg and r.soil_now < 0.7 * soil_avg

    if not scenes:
        return Alert("unknown", TITLES["unknown"], "الغيوم أو عطل مؤقت منعنا نشوف الحقل هالمرة.",
                     ACTIONS["unknown"], soil_now=r.soil_now, soil_avg=soil_avg)

    now = scenes[0]
    old = scenes[-1] if len(scenes) > 1 else None
    ndvi, ndmi = now["ndvi"], now.get("ndmi")
    drop = (old["ndvi"] - ndvi) if old else 0.0
    common = dict(ndvi=ndvi, ndmi=ndmi, soil_now=r.soil_now, soil_avg=soil_avg, scene_date=now["date"])

    if ndvi < 0.15 and (old is None or old["ndvi"] < 0.15):
        return Alert("bare", TITLES["bare"], "الأرض في هذا الموقع شكلها بدون زرع حاليا.", ACTIONS["bare"], **common)

    dry_plant = ndmi is not None and ndmi < 0.0
    if (dry_plant and drop > 0.08) or drop > 0.15 or (soil_low and drop > 0.05):
        reason = f"خضرة الحقل نزلت {round(drop * 100)}% في آخر أسابيع، والنبات يبين عليه العطش."
        return Alert("red", TITLES["red"], reason, ACTIONS["red"], **common)

    if drop > 0.05 or (ndmi is not None and ndmi < 0.1) or soil_low:
        reason = "النبات بدأ يبين عليه شوية عطش، أو التربة أجف من العادة."
        return Alert("amber", TITLES["amber"], reason, ACTIONS["amber"], **common)

    return Alert("green", TITLES["green"], "الخضرة ورطوبة النبات طبيعية.", ACTIONS["green"], **common)
