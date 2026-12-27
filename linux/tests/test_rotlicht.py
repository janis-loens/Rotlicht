"""Tests without a real screen. Run with: python3 -m unittest discover -s linux/tests"""

import re
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "linux"))

from rotlicht import curve, language  # noqa: E402
from rotlicht.backlight import Backlight  # noqa: E402
from rotlicht.filter import DisplayFilter  # noqa: E402
from rotlicht.schedule import Schedule, parse_number, parse_time  # noqa: E402
from rotlicht.settings import Settings  # noqa: E402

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
        plan = Schedule(True, 1200, 420, 60, 2500)
        for minute, expected in [
            (720, 6500), (1200, 6500), (1230, 4500), (1260, 2500), (1439.9, 2500),
            (0, 2500), (420, 2500), (450, 4500), (480, 6500),
        ]:
            self.assertAlmostEqual(plan.kelvin_at_minute(minute), expected, msg=minute)

    def test_no_transition(self):
        plan = Schedule(True, 1200, 420, 0, 2500)
        self.assertEqual(plan.kelvin_at_minute(1200), 2500)
        self.assertEqual(plan.kelvin_at_minute(420), 6500)

    def test_short_night(self):
        plan = Schedule(True, 60, 90, 60, 2500)
        self.assertEqual(plan.kelvin_at_minute(75), 4500)
        self.assertEqual(plan.kelvin_at_minute(90), 2500)
        self.assertEqual(Schedule(True, 60, 60, 60, 2500).kelvin_at_minute(60), 6500)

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
            ("24:00", None), ("12:60", None), ("abc", None), ("", None),
        ]:
            self.assertEqual(parse_time(text), expected, text)
        for text, expected in [
            ("5000", 5000), ("5000K", 5000), ("5.000 K", 5000), ("42,5 %", 42.5), ("", None), ("abc", None), ("-5", None),
        ]:
            self.assertEqual(parse_number(text), expected, text)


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

    def test_broken_settings(self):
        for text in ["", "[]", '{"kelvin": "x", "brightness": 99, "schedule.evening_minute": 5000}']:
            self.path.write_text(text)
            app = self.make()
            app.start()
            self.assertEqual((app.kelvin, app.brightness), (2700, 1))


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
