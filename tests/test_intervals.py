import datetime as dt
import json

from mil import store
from mil.sources import intervals as I

ACT = {"id": "i555", "name": "Casa", "type": "Run", "start_date_local": "2026-11-29T09:12:05",
       "distance": 8083.0, "moving_time": 2700, "elapsed_time": 2760, "average_heartrate": 151, "max_heartrate": 172,
       "total_elevation_gain": 40.0, "start_latlng": [42.3, -3.7], "icu_hr_zone_times": [600, 900, 700, 300, 150, 50, 0]}

FLOORS = [0, 134, 147, 159, 172]


def test_normalize_activity_no_gps_and_pace():
    a = I.normalize_activity(ACT)
    assert a["id"] == "intervals:i555" and a["date"] == "2026-11-29" and a["start"] == "2026-11-29T09:12:05"
    assert a["distance_km"] == 8.083 and a["pace_s_km"] == round(2700 / 8.083, 1)
    assert "Casa" not in json.dumps(a) and "42.3" not in json.dumps(a)


def test_normalize_filters_other_sports_and_tiny():
    assert I.normalize_activity({**ACT, "type": "Ride"}) is None
    assert I.normalize_activity({**ACT, "type": "WeightTraining"}) is None
    assert I.normalize_activity({**ACT, "distance": 50}) is None
    assert I.normalize_activity({**ACT, "type": "TrailRun"}) is not None
    assert I.normalize_activity({**ACT, "type": "VirtualRun"}) is not None


def test_zones_from_stream_uses_own_zones_and_time_gaps():
    s = [{"type": "time", "data": [0, 1, 2, 3, 63, 64]}, {"type": "heartrate", "data": [120, 140, 150, 165, 180, 180]}]
    z = I.zones_from_stream(s, FLOORS)
    # el hueco de 60 s (pausa) cuenta como 10 s como mucho; la última muestra cuenta 1 s
    assert z == [1.0, 1.0, 1.0, 10.0, 2.0]
    assert I.zones_from_stream([{"type": "watts", "data": [1]}], FLOORS) is None


def test_zones_from_icu_collapses_to_five():
    assert I.zones_from_icu(ACT) == [600, 900, 700, 300, 200]
    assert I.zones_from_icu({"icu_hr_zone_times": None}) is None


def test_wellness_and_profile():
    w = I.parse_wellness({"id": "2026-11-29", "restingHR": 52, "hrv": 61.0, "sleepSecs": 27000, "sleepScore": 81})
    assert w == {"rhr": 52, "hrv_last_night": 61.0, "sleep_h": 7.5, "sleep_score": 81}
    ath = {"sportSettings": [{"types": ["Ride"], "lthr": 160, "max_hr": 190}, {"types": ["Run", "TrailRun"], "lthr": 179, "max_hr": 204}]}
    p = I.parse_profile(ath, [{"id": "2026-11-28", "vo2max": 48.6}, {"id": "2026-11-29", "vo2max": 49.2}])
    assert p == {"fc_umbral": 179, "fc_max": 204, "vo2max": 49}


class Fake:
    def activities(self, a, b): return [ACT, {**ACT, "id": "i9", "type": "Ride"}]
    def streams(self, i): return [{"type": "heartrate", "data": [140] * 100}]
    def wellness(self, a, b): return [{"id": "2026-11-29", "restingHR": 53}]
    def athlete_info(self): raise RuntimeError("500")


def test_sync_with_fake_client():
    res = I.sync(Fake(), 3, FLOORS, today=dt.date(2026, 11, 30))
    assert len(res["activities"]) == 1 and res["activities"][0]["hr_zone_s"] == [0, 100.0, 0, 0, 0]
    assert res["wellness"]["2026-11-29"]["rhr"] == 53
    assert any("athlete" in x for x in res["log"])


def test_merge_dedupes_same_run_from_two_sources(tmp_path):
    (tmp_path / "data").mkdir()
    g = {"id": "garmin:1", "source": "garmin", "date": "2026-11-29", "start": "2026-11-29T09:12:00", "distance_km": 8.083,
         "duration_s": 2700, "hr_zone_s": [1, 2, 3, 4, 5]}
    assert store.merge_activities([g], tmp_path) == (1, 0)
    n = I.normalize_activity(ACT)
    store.merge_activities([n], tmp_path)
    acts = store.load_activities(tmp_path)
    assert len(acts) == 1 and acts[0]["id"] == "garmin:1" and acts[0]["source"] == "garmin"
    # otra carrera distinta el mismo día sí se añade
    store.merge_activities([{**n, "id": "intervals:x", "start": "2026-11-29T19:00:00"}], tmp_path)
    assert len(store.load_activities(tmp_path)) == 2


def test_intervals_profile_does_not_override_garmin(tmp_path, monkeypatch):
    import argparse
    from mil import cli
    (tmp_path / "data").mkdir()
    store.update_profile({"fc_max": 204, "fc_umbral": 179}, tmp_path)
    fake = {"activities": [], "wellness": {}, "profile": {"fc_max": 191, "fc_umbral": 173, "vo2max": 49}, "log": [], "raw": {}}
    monkeypatch.setattr(cli, "_fetch_intervals", lambda *a: fake)
    monkeypatch.setattr(cli, "cmd_resumen", lambda *a: None)
    cli.cmd_sync(argparse.Namespace(fuente="intervals", probe=False), tmp_path, {})
    p = store.load_profile(tmp_path)
    assert p["fc_max"] == 204 and p["fc_umbral"] == 179 and p["vo2max"] == 49


def test_types_count_for_the_goal(cfg):
    # Una carrera que llega por intervals.icu debe tener un tipo de tipos_actividad, o no suma km.
    for t in ["Run", "TrailRun", "VirtualRun", "TreadmillRun"]:
        assert I.normalize_activity({**ACT, "type": t})["type"] in cfg["tipos_actividad"], t
    assert I.normalize_activity({**ACT, "type": "Run"})["type"] == "running"
    assert I.normalize_activity({**ACT, "type": "Run", "trainer": True})["type"] == "treadmill_running"
