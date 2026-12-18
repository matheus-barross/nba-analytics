from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest

from demo_app import load_demo_data
from career_core import load_career
from nba_core import summarize


ROOT = Path(__file__).resolve().parents[1]


class DemoTests(unittest.TestCase):
    def test_demo_dataset(self):
        games, records = load_demo_data(ROOT / "demo_data")
        self.assertEqual(len(games), 99)
        self.assertEqual(len(records), 99)
        self.assertEqual(summarize(games).wins, 91)
        self.assertEqual(summarize(games).losses, 8)

    def test_demo_interface_is_read_only(self):
        app = AppTest.from_file(str(ROOT / "demo_app.py"), default_timeout=30).run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual([tab.label for tab in app.tabs], ["Desempenho coletivo", "Meu jogador", "Rivais", "Franquias", "Companheiros", "Sala de troféus", "Recordes", "Histórico e dados"])
        self.assertEqual(len(app.button), 0)
        career, _ = load_career()
        self.assertEqual(app.metric[0].value, str(int(career.season.eq(career.season.max()).sum())))
        app.selectbox(key="filter_season").set_value("2003-04").run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(app.metric[0].value, "99")
        app.selectbox(key="filter_phase").set_value("Playoffs").run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(app.metric[0].value, "17")


if __name__ == "__main__":
    unittest.main()
