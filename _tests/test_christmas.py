"""Walk through the holidays in Chromium without changing the system clock."""

import os
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from playwright.sync_api import sync_playwright


HTML = (Path(__file__).resolve().parents[1] / "index.html").read_text(encoding="utf-8")
GIFTS = (
    "A partridge in a pear tree", "Two turtle doves", "Three French hens",
    "Four calling birds", "Five gold rings", "Six geese a-laying",
    "Seven swans a-swimming", "Eight maids a-milking", "Nine ladies dancing",
    "Ten lords a-leaping", "Eleven pipers piping", "Twelve drummers drumming",
)
GREETINGS = {
    (12, 25): "Merry Christmas!",
    (12, 26): "Hope you had a magical Christmas!",
    (12, 31): "It’s New Year’s Eve!",
    (1, 1): "Happy New Year!",
    (1, 6): "Happy Little Christmas!",
}


class ChristmasTests(unittest.TestCase):
    def test_mobile(self):
        self.check_season(2026, "America/New_York", 320, "no-preference")

    def test_mobile_reduced_motion_into_leap_year(self):
        self.check_season(2027, "Pacific/Auckland", 390, "reduce")

    def test_desktop_after_leap_year(self):
        self.check_season(2028, "Europe/London", 1280, "no-preference")

    def check_season(self, year, timezone, width, motion):
        playwright = sync_playwright().start()
        self.addCleanup(playwright.stop)
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        self.addCleanup(browser.close)
        page = browser.new_page(
            viewport={"width": width, "height": 750},
            timezone_id=timezone, reduced_motion=motion,
        )
        page.route("**/*", lambda route: route.abort())
        start = datetime(year, 12, 17, 23, 59, 59, tzinfo=ZoneInfo(timezone))
        page.clock.install(time=start - timedelta(seconds=10))
        page.clock.pause_at(start)
        page.set_content(HTML)

        # Keep the same document open through every local midnight.
        notes = set()
        today = start.date()
        while today <= date(year + 1, 1, 7):
            with self.subTest(day=today):
                self.check_day(page, today, year, motion, notes)
            if today == date(year, 12, 31):
                page.clock.fast_forward(86_398_000)
                for seconds in ("02", "01"):
                    self.assertEqual(page.inner_text("#clock"), f"00:00:{seconds} until midnight!")
                    page.clock.run_for(1000)
            else:
                page.clock.fast_forward(1000 if today == start.date() else 86_400_000)
            today += timedelta(days=1)
        self.assertEqual(len(notes), 6)

        # Simulate returning to a suspended tab after missing midnight.
        page.clock.set_fixed_time(datetime(year + 1, 12, 29, 12, tzinfo=start.tzinfo))
        page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        self.assertEqual(page.inner_text("#giftDay"), "Day 5 of 12")
        self.assertEqual(page.inner_text("#giftName"), GIFTS[4])

    def check_day(self, page, today, year, motion, notes):
        key = today.month, today.day
        gift = (today - date(year, 12, 25)).days
        has_gift = 0 <= gift < len(GIFTS)
        snow = (12, 18) <= key <= (12, 24)
        decorated = snow or key in ((12, 25), (1, 1))

        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.assertEqual(page.is_visible("#decorations span:first-child"), decorated)
        self.assertEqual(bool(page.evaluate("document.getAnimations().length")),
                         decorated and motion != "reduce")
        self.assertEqual(page.is_visible("#clock"), key == (12, 31))
        self.assertEqual(page.is_visible("#gift"), has_gift)
        visible = page.inner_text("main")
        self.assertEqual([name for name in GIFTS if name in visible],
                         [GIFTS[gift]] if has_gift else [])
        if has_gift:
            self.assertEqual(page.inner_text("#giftDay"), f"Day {gift + 1} of 12")

        if has_gift or key == (1, 6):
            self.assertEqual(page.inner_text("h1"), GREETINGS.get(key, "The Twelve Days of Christmas"))
            self.assertEqual(page.inner_text("#sleeps"), "")
            self.assertEqual(page.inner_text("#message"), "")
            return

        sleeps = (date(today.year, 12, 25) - today).days
        self.assertEqual(page.inner_text("#sleeps"), str(sleeps))
        if key == (12, 24):
            self.assertIn("Christmas Eve", visible)
            self.assertEqual(page.inner_text("#message"), "MORE SLEEP!")
            for phrase in ("Santa is coming tonight!", "milk", "cookies", "carrot"):
                self.assertIn(phrase, visible)
        else:
            self.assertEqual(page.inner_text("#message"), "SLEEPS TO GO!")
            self.assertEqual(page.is_visible("#note"), snow)
            if snow:
                notes.add(page.inner_text("#note"))
