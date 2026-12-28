import json
import os
import sys
import unittest
import xml.dom.minidom
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import cards  # noqa: E402

SAMPLE = os.path.join(os.path.dirname(__file__), "..", "examples", "sample.json")


def day(d, n):
    return {"date": d, "contributionCount": n}


class StreakTests(unittest.TestCase):
    def test_current_streak_ignores_empty_today(self):
        days = [day("2026-01-01", 1), day("2026-01-02", 2), day("2026-01-03", 0)]
        self.assertEqual(cards.streaks(days, date(2026, 1, 3)), (2, 2))

    def test_streak_broken_by_empty_yesterday(self):
        days = [day("2026-01-01", 1), day("2026-01-02", 0), day("2026-01-03", 0)]
        self.assertEqual(cards.streaks(days, date(2026, 1, 3)), (0, 1))

    def test_longest_streak(self):
        days = [day("2026-01-0%d" % i, n) for i, n in enumerate([1, 1, 1, 0, 1, 1], start=1)]
        self.assertEqual(cards.streaks(days, date(2026, 1, 6)), (2, 3))

    def test_empty_calendar(self):
        self.assertEqual(cards.streaks([], date(2026, 1, 1)), (0, 0))


class SummaryTests(unittest.TestCase):
    def setUp(self):
        with open(SAMPLE) as f:
            self.user = json.load(f)

    def test_summary_numbers(self):
        s = cards.summarize(self.user)
        self.assertEqual(s["total"], 1542)
        self.assertEqual(s["private"], 1180)
        self.assertEqual(len(s["months"]), 12)

    def test_language_shares_sum_to_at_most_one(self):
        s = cards.summarize(self.user)
        self.assertLessEqual(sum(p for _, _, p in s["languages"]), 1.0001)
        self.assertEqual(s["languages"][0][0], "TypeScript")

    def test_user_without_repositories(self):
        self.user["repositories"] = {"nodes": []}
        s = cards.summarize(self.user)
        self.assertEqual(s["languages"], [])
        xml.dom.minidom.parseString(cards.languages_card(s, "bento-dark"))


class RenderTests(unittest.TestCase):
    def test_every_card_and_theme_is_valid_svg(self):
        with open(SAMPLE) as f:
            s = cards.summarize(json.load(f))
        for theme in cards.THEMES:
            for name, render in cards.RENDERERS.items():
                with self.subTest(theme=theme, card=name):
                    doc = xml.dom.minidom.parseString(render(s, theme))
                    self.assertEqual(doc.documentElement.tagName, "svg")

    def test_names_are_escaped(self):
        s = cards.summarize({
            "contributionsCollection": {"restrictedContributionsCount": 0,
                                        "contributionCalendar": {"totalContributions": 0, "weeks": []}},
            "repositories": {"nodes": [{"languages": {"edges": [
                {"size": 1, "node": {"name": "<script>&", "color": None}}]}}]},
        })
        svg = cards.languages_card(s, "glass")
        self.assertNotIn("<script>", svg)
        xml.dom.minidom.parseString(svg)
        xml.dom.minidom.parseString(cards.activity_card(s, "glass"))


if __name__ == "__main__":
    unittest.main()
