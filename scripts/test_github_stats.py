import datetime as dt
import unittest
import xml.etree.ElementTree as ET
from github_stats import stats_card, languages_card, THEMES

class Cards(unittest.TestCase):
    def test_dark_and_light_and_escaping(self):
        for theme in THEMES:
            for card in (stats_card([("A&B", 1234)], theme, dt.date(2027, 1, 1)),
                         languages_card([("A&B", 60), ("C", 40)], theme, dt.date(2027, 1, 1))):
                ET.fromstring(card)
                self.assertIn("A&amp;B", card)
    def test_empty_language_data(self):
        self.assertIn("No public source languages found",
                      languages_card([], "light", dt.date(2027, 1, 1)))
    def test_other_and_percentages(self):
        card = languages_card([(f"L{i}", 10) for i in range(10)], "dark", dt.date(2027, 1, 1))
        self.assertIn("Other", card)
        self.assertIn("30.0%", card)
        self.assertNotIn("L9", card)

if __name__ == '__main__':
    unittest.main()
