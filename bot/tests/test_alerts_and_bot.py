import json

from drought_radar.alerts import GUIDANCE_NOTE, evaluate
from drought_radar.bot import HELP, STOPPED, FarmStore, Incoming, handle
from drought_radar.data import FarmReading, _first_mean, field_polygon, summarize_soil
from drought_radar.whatsapp_cloud import parse


def reading(scenes, soil_now=0.2, soil=0.2):
    return FarmReading(26.4, 43.7, soil_monthly=[("2026-01", soil)] * 12, soil_now=soil_now, scenes=scenes)


def test_green():
    a = evaluate(reading([{"date": "2026-12-08", "ndvi": 0.7, "ndmi": 0.3}, {"date": "2026-11-10", "ndvi": 0.72, "ndmi": 0.32}]))
    assert a.level == "green"


def test_red_when_greenness_falls_and_plant_dry():
    a = evaluate(reading([{"date": "2026-12-08", "ndvi": 0.45, "ndmi": -0.05}, {"date": "2026-11-10", "ndvi": 0.6, "ndmi": 0.2}]))
    assert a.level == "red"
    assert "زد الري" in a.text()


def test_amber_when_soil_low():
    a = evaluate(reading([{"date": "2026-12-08", "ndvi": 0.6, "ndmi": 0.2}, {"date": "2026-11-10", "ndvi": 0.6, "ndmi": 0.2}], soil_now=0.1))
    assert a.level == "amber"


def test_bare_and_unknown():
    assert evaluate(reading([{"date": "2026-12-08", "ndvi": 0.08, "ndmi": -0.2}])).level == "bare"
    assert evaluate(reading([])).level == "unknown"


def test_every_alert_has_actions_and_guidance_note():
    for scenes in ([], [{"date": "d", "ndvi": 0.7, "ndmi": 0.3}]):
        t = evaluate(reading(scenes)).text()
        assert "وش تسوي" in t and GUIDANCE_NOTE in t


def test_bot_flow(tmp_path):
    store = FarmStore(str(tmp_path / "farms.json"))
    fake = lambda lat, lon: reading([{"date": "d", "ndvi": 0.7, "ndmi": 0.3}])
    assert handle(Incoming("966500000000", text="مرحبا"), store, fake) == HELP
    out = handle(Incoming("966500000000", lat=26.45, lon=43.75), store, fake)
    assert "تم حفظ" in out and "الحقل بخير" in out
    assert "الحقل بخير" in handle(Incoming("966500000000", text="حالة"), store, fake)
    assert handle(Incoming("966500000000", text="إيقاف"), store, fake) == STOPPED
    assert store.get("966500000000") is None
    assert "خارج المملكة" in handle(Incoming("x", lat=48.8, lon=2.3), store, fake)


def test_soil_summary_and_helpers():
    hourly = {"time": ["2026-10-01T00:00", "2026-10-01T01:00", "2026-11-01T00:00"],
              "soil_moisture_0_to_7cm": [0.1, 0.2, None], "soil_moisture_28_to_100cm": [0.3, 0.3, 0.2]}
    top, deep, now = summarize_soil(hourly)
    assert top == [("2026-10", 0.15)] and deep[-1] == ("2026-11", 0.2) and now == 0.15
    assert _first_mean({"f": {"properties": {"statistics": {"b1": {"min": 0, "mean": 0.42}}}}}) == 0.42
    assert len(field_polygon(26, 44)["coordinates"][0]) == 5


def test_whatsapp_parse():
    payload = {"entry": [{"changes": [{"value": {"messages": [
        {"from": "9665", "type": "location", "location": {"latitude": 26.4, "longitude": 43.7}},
        {"from": "9665", "type": "text", "text": {"body": "حالة"}}]}}]}]}
    a, b = parse(payload)
    assert a.lat == 26.4 and b.text == "حالة"
