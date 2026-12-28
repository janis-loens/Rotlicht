"""Tests without a real screen. Run with: python3 -m unittest discover -s linux/tests"""

import os
import re
import socket
import struct
import sys
import tempfile
import threading
import time
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "linux"))

from rotlicht import clock, curve, language, places  # noqa: E402
from rotlicht.backlight import Backlight  # noqa: E402
from rotlicht.filter import DisplayFilter  # noqa: E402
from rotlicht.schedule import Schedule, parse_number  # noqa: E402
from rotlicht.settings import Settings  # noqa: E402
from rotlicht.sun import sun_times  # noqa: E402
from rotlicht.wayland import WaylandError, WlrGamma  # noqa: E402

LINEAR = tuple(curve.ramp(256, 1.0) for _ in range(3))


class FakeRamps:
    def __init__(self):
        self.stored = {1: LINEAR}
        self.writes = 0

    def displays(self):
        return list(self.stored)

    def read(self, display):
        return self.stored[display]

    def write(self, display, ramps):
        self.stored[display] = ramps
        self.writes += 1

    def top(self, display=1):
        """The factors that are in effect."""
        return tuple(round(channel[-1] / 65535, 3) for channel in self.stored[display])


class FakeBacklight:
    def __init__(self, level):
        self.value = level

    def level(self):
        return self.value

    def set(self, level):
        self.value = level
        return True


class CurveTest(unittest.TestCase):
    def test_limits(self):
        self.assertEqual(curve.gains(500, 1), (1, 0, 0))
        self.assertEqual(curve.gains(6500, 1), (1, 1, 1))
        self.assertEqual(curve.gains(100, 0), curve.gains(500, 0.1))
        self.assertEqual(curve.gains(9000, 2), (1, 1, 1))

    def test_between_anchors(self):
        for actual, expected in zip(curve.gains(650, 0.5), (0.5, 0.05275, 0)):
            self.assertAlmostEqual(actual, expected)

    def test_all_platforms_use_the_same_anchors(self):
        for name in ["Sources/Rotlicht/FilterCurve.swift", "windows/Rotlicht/FilterCurve.cs"]:
            rows = re.findall(r"\((\d+), (\d\.\d+), (\d\.\d+)\)", (ROOT / name).read_text())
            self.assertEqual([(int(k), float(g), float(b)) for k, g, b in rows], curve.ANCHORS, name)


class ScheduleTest(unittest.TestCase):
    """The same cases as ScheduleCheck.swift."""

    def test_warmth(self):
        plan = Schedule(True, 1200, 420, 60, night_kelvin=2500)
        for minute, expected in [
            (720, 6500), (1200, 6500), (1230, 4500), (1260, 2500), (1439.9, 2500),
            (0, 2500), (420, 2500), (450, 4500), (480, 6500),
        ]:
            self.assertAlmostEqual(plan.kelvin_at_minute(minute), expected, msg=minute)

    def test_own_day_warmth(self):
        plan = Schedule(True, 1200, 420, 60, day_kelvin=5000, night_kelvin=2500)
        for minute, expected in [(720, 5000), (1230, 3750), (480, 5000)]:
            self.assertAlmostEqual(plan.kelvin_at_minute(minute), expected, msg=minute)

    def test_no_transition(self):
        plan = Schedule(True, 1200, 420, 0, night_kelvin=2500)
        self.assertEqual(plan.kelvin_at_minute(1200), 2500)
        self.assertEqual(plan.kelvin_at_minute(420), 6500)

    def test_short_night(self):
        plan = Schedule(True, 60, 90, 60, night_kelvin=2500)
        self.assertEqual(plan.kelvin_at_minute(75), 4500)
        self.assertEqual(plan.kelvin_at_minute(90), 2500)
        self.assertEqual(Schedule(True, 60, 60, 60, night_kelvin=2500).kelvin_at_minute(60), 6500)

    def test_next_change(self):
        def date(day, hour):
            return datetime(2026, 12, day, hour)

        plan = Schedule(True)
        self.assertEqual(plan.next_change(date(27, 12)), date(27, 20))
        self.assertEqual(plan.next_change(date(27, 23)), date(28, 7))
        self.assertEqual(plan.next_change(date(27, 20)), date(28, 7))

    def test_input(self):
        for text, expected in [
            ("20:30", 1230), ("20.30", 1230), ("2030", 1230), ("7", 420), ("7 Uhr", 420), ("0:00", 0),
            ("8:30 pm", 1230), ("8pm", 1200), ("12 AM", 0), ("12:15 p.m.", 735), ("7 a", 420), ("13 pm", None), ("0 am", None),
            ("24:00", None), ("12:60", None), ("abc", None), ("", None),
        ]:
            self.assertEqual(clock.parse_time(text), expected, text)
        for text, expected in [
            ("5000", 5000), ("5000K", 5000), ("5.000 K", 5000), ("42,5 %", 42.5), ("", None), ("abc", None), ("-5", None),
        ]:
            self.assertEqual(parse_number(text), expected, text)


# Sunrise and sunset in UTC, calculated with the library astral. All platforms check the same cases.
SUN_CASES = [
    ("2026-12-27", 52.52, 13.41, "2026-12-27 07:17", "2026-12-27 14:57"),
    ("2026-06-21", 52.52, 13.41, "2026-06-21 02:43", "2026-06-21 19:32"),
    ("2026-03-20", 50.78, 6.08, "2026-03-20 05:38", "2026-03-20 17:48"),
    ("2026-09-30", 40.71, -74.01, "2026-09-30 10:51", "2026-09-30 22:39"),
    ("2026-12-21", -33.87, 151.21, "2026-12-20 18:40", "2026-12-21 09:05"),
    ("2027-02-10", 64.15, -21.94, "2027-02-10 09:40", "2027-02-10 17:44"),
    ("2026-07-01", 1.35, 103.82, "2026-06-30 23:02", "2026-07-01 11:14"),
]


class SunTest(unittest.TestCase):
    def test_known_times(self):
        for day, latitude, longitude, *expected in SUN_CASES:
            times = sun_times(date.fromisoformat(day), latitude, longitude)
            for actual, text in zip(times, expected):
                difference = actual - datetime.fromisoformat(text).replace(tzinfo=timezone.utc)
                self.assertLess(abs(difference), timedelta(minutes=3), (day, latitude, actual))

    def test_polar_day_and_night(self):
        self.assertIsNone(sun_times(date(2026, 6, 21), 69.65, 18.96))
        self.assertIsNone(sun_times(date(2026, 12, 21), 69.65, 18.96))

    def test_search(self):
        for text, expected in [("koln", "Köln"), ("Cologne", "Köln"), ("münch", "München"), ("Aachen", "Aachen"), ("Rom", "Rom")]:
            self.assertEqual(places.search(text)[0].german, expected, text)
        self.assertEqual(places.search("Hamburg")[0].label, "Hamburg, Germany")
        self.assertIn("Friedberg, Germany (Augsburg)", [place.label for place in places.search("Friedberg")])
        self.assertEqual(places.search(" "), [])
        self.assertEqual(places.search("xyzxyz"), [])

    def test_places(self):
        self.assertEqual(places.time_zone_place("Europe/Berlin").german, "Berlin")
        self.assertIsNone(places.time_zone_place("UTC"))
        place = places.search("Köln")[0]
        self.assertEqual(places.parse_place(place.line), place)
        for line in [None, "", "Köln", "a\tb\tc\t99\t0", "a\tb\tc\tx\t0"]:
            self.assertIsNone(places.parse_place(line), line)

    def test_schedule(self):
        def restore():
            os.environ.pop("TZ", None)
            time.tzset()

        self.addCleanup(restore)
        os.environ["TZ"] = "Europe/Berlin"
        time.tzset()
        plan = Schedule(is_on=True, follows_sun=True)
        winter, summer = datetime(2026, 12, 27, 12), datetime(2026, 6, 21, 12)
        for now, evening in [(winter, 16 * 60), (summer, 21 * 60 + 33)]:
            change = plan.next_change(now)
            self.assertAlmostEqual(change.hour * 60 + change.minute, evening, delta=3)
            self.assertEqual(plan.kelvin_at(now), 6500)
            self.assertEqual(plan.kelvin_at(change + timedelta(hours=1)), 2700)
        # A city further west, and one without sunset, where the fixed times apply.
        west = Schedule(is_on=True, follows_sun=True, place=places.search("Aachen")[0].line)
        self.assertGreater(west.next_change(winter), plan.next_change(winter) + timedelta(minutes=20))
        north = Schedule(is_on=True, follows_sun=True, place="Tromsø\tTromsø\tNO\t69.65\t18.96")
        self.assertEqual(north.next_change(winter), datetime(2026, 12, 27, 20))


class ClockTest(unittest.TestCase):
    def test_formats(self):
        self.addCleanup(clock.set_time_format, "24", True)
        for choice, system_is_24h, expected in [
            ("24", False, ["00:00", "07:05", "12:00", "20:00"]),
            ("12", True, ["12:00 AM", "7:05 AM", "12:00 PM", "8:00 PM"]),
            (None, True, ["00:00", "07:05", "12:00", "20:00"]),
            (None, False, ["12:00 AM", "7:05 AM", "12:00 PM", "8:00 PM"]),
        ]:
            clock.set_time_format(choice, system_is_24h)
            texts = [clock.format_time(minute) for minute in (0, 425, 720, 1200)]
            self.assertEqual(texts, expected)
            self.assertEqual([clock.parse_time(text) for text in texts], [0, 425, 720, 1200])


class FilterTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "settings.json"
        self.now = datetime(2026, 12, 27, 12)
        self.ramps = FakeRamps()
        self.backlight = FakeBacklight(0.5)

    def make(self):
        return DisplayFilter(self.ramps, self.backlight, Settings(self.path), lambda: self.now)

    def wait(self, **time):
        self.now += timedelta(**time)

    def test_warmth_brightness_and_stop(self):
        app = self.make()
        app.start()
        self.assertEqual(self.ramps.top(), (1, 0.736, 0.424))
        app.set_kelvin(500)
        app.set_brightness(0.1)
        self.assertEqual(self.ramps.top(), (0.1, 0, 0))
        app.stop()
        self.assertEqual(self.ramps.stored[1], LINEAR)

    def test_off_switch(self):
        app = self.make()
        app.start()
        app.set_enabled(False)
        self.assertEqual(self.ramps.stored[1], LINEAR)
        app.set_kelvin(500)
        self.assertEqual(self.ramps.stored[1], LINEAR)
        self.assertFalse(self.make().is_enabled)

    def test_repairs_replaced_ramps_and_new_displays(self):
        app = self.make()
        app.start()
        writes = self.ramps.writes
        app.check()
        self.assertEqual(self.ramps.writes, writes)
        self.ramps.stored = {1: LINEAR, 2: LINEAR}
        app.check()
        self.assertEqual(self.ramps.top(1), (1, 0.736, 0.424))
        self.assertEqual(self.ramps.top(2), (1, 0.736, 0.424))

    def test_writes_again_after_sleep(self):
        app = self.make()
        app.start()
        writes = self.ramps.writes
        self.wait(hours=1)
        app.check()
        self.assertGreater(self.ramps.writes, writes)

    def test_flicker_free_keeps_visible_brightness(self):
        app = self.make()
        app.start()
        app.set_flicker_free(True)
        self.assertEqual(self.backlight.value, 1)
        self.assertAlmostEqual(app.brightness ** 2.2, 0.5)
        self.backlight.value = 0.3
        app.check()
        self.assertEqual(self.backlight.value, 1)
        app.set_flicker_free(False)
        self.assertEqual(self.backlight.value, 0.5)
        self.assertAlmostEqual(app.brightness, 1)

    def test_flicker_free_survives_a_crash(self):
        app = self.make()
        app.start()
        app.set_flicker_free(True)
        # No stop. The next start finds the backlight at 100 %.
        app = self.make()
        app.start()
        self.assertTrue(app.is_flicker_free)
        app.stop()
        self.assertEqual(self.backlight.value, 0.5)

    def test_schedule_and_manual_setting(self):
        app = self.make()
        app.start()
        app.set_schedule(is_on=True)
        self.assertEqual(app.kelvin, 6500)
        self.wait(hours=8, minutes=30)
        app.check()
        self.assertEqual(app.kelvin, 4600)
        app.set_kelvin(1500)
        self.assertEqual(app.manual_until, datetime(2026, 12, 28, 7))
        self.wait(hours=1)
        app.check()
        self.assertEqual(app.kelvin, 1500)
        # The manual setting is still there after a restart.
        app = self.make()
        app.start()
        self.assertEqual(app.kelvin, 1500)
        self.wait(hours=12)
        app.check()
        self.assertEqual(app.kelvin, 6500)
        self.assertIsNone(app.manual_until)

    def test_own_day_warmth_after_a_night(self):
        app = self.make()
        app.start()
        app.set_schedule(is_on=True, day_kelvin=5000)
        self.assertEqual(app.kelvin, 5000)
        self.wait(hours=12)
        # The value is still there after a restart.
        app = self.make()
        app.start()
        self.assertEqual(app.kelvin, 2700)
        self.wait(hours=12)
        app.check()
        self.assertEqual(app.kelvin, 5000)

    def test_broken_settings(self):
        for text in ["", "[]", '{"kelvin": "x", "brightness": 99, "schedule.evening_minute": 5000}']:
            self.path.write_text(text)
            app = self.make()
            app.start()
            self.assertEqual((app.kelvin, app.brightness), (2700, 1))


class FakeCompositor(threading.Thread):
    """Answers like a compositor with one display. Checks the messages of the app on the way."""

    def __init__(self, path, has_gamma=True):
        super().__init__(daemon=True)
        self.server = socket.socket(socket.AF_UNIX)
        self.server.bind(path)
        self.server.listen()
        self.has_gamma = has_gamma
        self.objects = {1: "display"}
        self.control = None
        self.controls = 0
        self.table = None
        self.start()

    def event(self, target, opcode, body=b""):
        self.client.sendall(struct.pack("=II", target, (8 + len(body)) << 16 | opcode) + body)

    def add_global(self, name, interface):
        text = interface.encode() + b"\0"
        text += b"\0" * (-len(text) % 4)
        self.event(self.registry, 0, struct.pack("=II", name, len(interface) + 1) + text + struct.pack("=I", 1))

    def run(self):
        self.client, _ = self.server.accept()
        buffer, files = b"", []
        while True:
            data, new_files, _, _ = socket.recv_fds(self.client, 65536, 4)
            if not data:
                return
            buffer, files = buffer + data, files + new_files
            while buffer:
                target, header = struct.unpack_from("=II", buffer)
                body, buffer = buffer[8:header >> 16], buffer[header >> 16:]
                self.handle(self.objects[target], header & 0xFFFF, body, files)

    def handle(self, kind, opcode, body, files):
        if kind == "display" and opcode == 0:
            self.event(struct.unpack("=I", body)[0], 0, struct.pack("=I", 0))
        elif kind == "display":
            self.registry = struct.unpack("=I", body)[0]
            self.objects[self.registry] = "registry"
            self.add_global(7, "wl_output")
            self.add_global(8, "wl_seat")
            if self.has_gamma:
                self.add_global(9, "zwlr_gamma_control_manager_v1")
        elif kind == "registry":
            name = struct.unpack_from("=I", body)[0]
            self.objects[struct.unpack_from("=I", body, len(body) - 4)[0]] = {7: "output", 9: "manager"}[name]
        elif kind == "manager":
            self.control, output = struct.unpack("=II", body)
            assert self.objects[output] == "output"
            self.objects[self.control] = "control"
            self.controls += 1
            self.event(self.control, 0, struct.pack("=I", 256))
        elif kind == "control" and opcode == 0:
            file = files.pop(0)
            values = struct.unpack("=768H", os.read(file, 2000))
            self.table = tuple(list(values[i:i + 256]) for i in (0, 256, 512))
            os.close(file)


class WaylandTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = f"{folder.name}/wayland-9"
        patch = mock.patch.dict(os.environ, {"XDG_RUNTIME_DIR": folder.name, "WAYLAND_DISPLAY": "wayland-9"})
        patch.start()
        self.addCleanup(patch.stop)

    def test_writes_ramps(self):
        compositor = FakeCompositor(self.path)
        gamma = WlrGamma()
        self.addCleanup(gamma.close)
        self.assertEqual(gamma.displays(), [7])
        self.assertEqual(gamma.read(7), LINEAR)
        warm = tuple(curve.ramp(256, gain) for gain in curve.gains(2700, 0.6))
        gamma.write(7, warm)
        self.assertEqual(compositor.table, warm)
        self.assertEqual(gamma.read(7), warm)

    def test_takes_a_display_back(self):
        compositor = FakeCompositor(self.path)
        gamma = WlrGamma()
        self.addCleanup(gamma.close)
        gamma.displays()
        gamma.write(7, tuple(curve.ramp(256, 0.5) for _ in range(3)))
        # Another program took over, so the next check asks again and starts from normal colors.
        compositor.event(compositor.control, 1)
        gamma.displays()
        self.assertEqual(gamma.displays(), [7])
        self.assertEqual(gamma.read(7), LINEAR)
        self.assertEqual(compositor.controls, 2)

    def test_displays_come_and_go(self):
        compositor = FakeCompositor(self.path)
        gamma = WlrGamma()
        self.addCleanup(gamma.close)
        gamma.displays()
        compositor.event(compositor.registry, 1, struct.pack("=I", 7))
        self.assertEqual(gamma.displays(), [])
        compositor.add_global(7, "wl_output")
        gamma.displays()
        self.assertEqual(gamma.displays(), [7])

    def test_compositor_without_the_protocol(self):
        FakeCompositor(self.path, has_gamma=False)
        self.assertRaises(WaylandError, WlrGamma)

    def test_no_compositor(self):
        self.assertRaises(WaylandError, WlrGamma)


class LanguageTest(unittest.TestCase):
    def test_follows_the_system(self):
        for environment, expected in [
            ({"LANG": "de_DE.UTF-8"}, "de"), ({"LANG": "de_AT.UTF-8"}, "de"), ({"LANG": "en_US.UTF-8"}, "en"),
            ({"LANG": "fr_FR.UTF-8"}, "en"), ({}, "en"), ({"LANG": "C.UTF-8", "LANGUAGE": "de"}, "en"),
            ({"LANG": "en_US.UTF-8", "LANGUAGE": "de:en"}, "de"), ({"LANG": "de_DE.UTF-8", "LC_ALL": "en_US.UTF-8"}, "en"),
        ]:
            with mock.patch.dict("os.environ", environment, clear=True):
                self.assertEqual(language.system_language(), expected, environment)

    def test_choice(self):
        self.addCleanup(language.set_language, None)
        with mock.patch.dict("os.environ", {"LANG": "de_DE.UTF-8"}, clear=True):
            for choice, expected in [("en", "Day"), ("de", "Tag"), (None, "Tag"), ("xx", "Tag")]:
                language.set_language(choice)
                self.assertEqual(language.tr("Day", "Tag"), expected, choice)


class BacklightTest(unittest.TestCase):
    def test_picks_the_recommended_device(self):
        with tempfile.TemporaryDirectory() as folder:
            for name, kind, value in [("a_raw", "raw", 10), ("b_platform", "platform", 60)]:
                device = Path(folder) / name
                device.mkdir()
                (device / "type").write_text(kind + "\n")
                (device / "brightness").write_text(f"{value}\n")
                (device / "max_brightness").write_text("100\n")
            self.assertEqual(Backlight(Path(folder)).level(), 0.6)

    def test_no_backlight(self):
        with tempfile.TemporaryDirectory() as folder:
            backlight = Backlight(Path(folder))
            self.assertIsNone(backlight.level())
            self.assertFalse(backlight.set(1))


if __name__ == "__main__":
    unittest.main()
