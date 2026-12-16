"""Teste da interface sem alterar o banco de dados da campanha real."""

from pathlib import Path
import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from nba_core import list_games
from player_core import list_player_stats


class InterfaceTests(unittest.TestCase):
    def test_register_and_filter(self):
        with TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "interface.db"
            with patch.dict(os.environ, {"NBA_ANALYTICS_DB": str(db_path)}):
                app = AppTest.from_file(
                    str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30
                ).run()
                self.assertEqual(len(app.exception), 0)
                self.assertEqual(app.metric[0].value, "0")

                app.text_input[0].set_value("Denver Nuggets")
                app.number_input[1].set_value(102)
                app.number_input[2].set_value(76)
                app.button[0].click().run()
                self.assertEqual(len(app.exception), 0)
                self.assertEqual(len(list_games(db_path)), 1)
                self.assertEqual(app.metric[0].value, "1")
                self.assertEqual(app.metric[1].value, "1")
                self.assertEqual(app.metric[2].value, "0")
                self.assertEqual(app.metric[3].value, "100,0%")
                phase_filter = next(widget for widget in app.selectbox if widget.label == "Filtrar por fase")
                phase_filter.set_value("Playoffs").run()
                self.assertEqual(len(app.exception), 0)
                self.assertEqual(app.metric[0].value, "0")
                self.assertEqual(len(list_games(db_path)), 1)

    def test_register_individual_stats(self):
        with TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "individual.db"
            with patch.dict(os.environ, {"NBA_ANALYTICS_DB": str(db_path)}):
                app = AppTest.from_file(
                    str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30
                ).run()
                app.checkbox(key="include_player").check().run()
                app.text_input[0].set_value("Denver Nuggets")
                app.number_input[1].set_value(102)
                app.number_input[2].set_value(76)
                app.number_input(key="player_points").set_value(35)
                app.number_input(key="player_rebounds").set_value(9)
                app.number_input(key="player_assists").set_value(8)
                app.number_input(key="player_fgm").set_value(14)
                app.number_input(key="player_fga").set_value(20)
                app.button[0].click().run()
                self.assertEqual(len(app.exception), 0)
                record = list_player_stats(db_path)[("Temporada regular", 1)]
                self.assertEqual(record.points, 35)
                self.assertIsNone(record.blocks)
                metrics = {m.label: m.value for m in app.metric}
                self.assertEqual(metrics["PTS / jogo"], "35,0")
                self.assertEqual(metrics["FG%"], "70,0%")


if __name__ == "__main__":
    unittest.main()
