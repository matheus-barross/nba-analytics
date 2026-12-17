"""Verificações de integridade e resiliência para o checkpoint 1.0.0."""

from pathlib import Path
import unittest
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from career_core import ROOT, STATS, load_career, validate_career
from verify_career import audit
from version import VERSION


APP = Path(__file__).resolve().parents[1] / "career_app.py"


class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.games, cls.awards = load_career()

    def test_read_only_audit_reconciles_snapshot(self):
        before = {name: (ROOT / name).read_bytes() for name in ("games.csv", "awards.csv")}
        result = audit()
        self.assertEqual(result["version"], VERSION)
        self.assertEqual(result["games"], len(self.games))
        self.assertEqual(result["wins"], int(self.games.result.eq("W").sum()))
        self.assertEqual(result["wins"] + result["losses"], result["games"])
        self.assertEqual(result["venue_known"], int(self.games.venue.isin(["Casa", "Fora"]).sum()))
        self.assertEqual(sum(result["awards"].values()), len(self.awards))
        self.assertEqual(before, {name: (ROOT / name).read_bytes() for name in before})

    def test_reject_invalid_game_values(self):
        base = self.games.iloc[:1]
        for col, value in [("season", "2004-06"), ("game", 83), ("team", " "),
                           ("player_impact", float("inf")), ("rival_impact", float("-inf"))]:
            with self.subTest(col=col, value=value):
                games = base.assign(**{col: value})
                with self.assertRaises(ValueError):
                    validate_career(games, self.awards)
        playoff = self.games[self.games.phase.eq("Playoffs")].iloc[:1].assign(round=None)
        with self.assertRaises(ValueError):
            validate_career(playoff, self.awards)

    def test_invalid_award_schema_or_key_is_blocked(self):
        for awards in [self.awards.drop(columns="context"), self.awards.assign(award=" "),
                       self.awards.assign(season="2020-22"), self.awards.assign(status="Outro")]:
            with self.assertRaises(ValueError):
                validate_career(self.games, awards)

    def test_optional_fields_stay_missing(self):
        sample = self.games.iloc[:1].assign(player_impact=float("nan"), player_fgm=float("nan"), player_fga=float("nan"))
        validated, _ = validate_career(sample, self.awards)
        self.assertTrue(pd.isna(validated.player_impact.iloc[0]))
        self.assertTrue(pd.isna(validated.player_fgm.iloc[0]))
        self.assertTrue(pd.isna(validated.player_fga.iloc[0]))

    def test_empty_or_unavailable_history_is_graceful(self):
        with patch("career_core.load_career", return_value=(self.games.iloc[:0], self.awards)):
            app = AppTest.from_file(str(APP), default_timeout=60).run()
            self.assertEqual(len(app.exception), 0)
            self.assertTrue(any("não há partidas" in e.value for e in app.info))
        with patch("career_core.load_career", side_effect=ValueError("arquivo inválido")):
            app = AppTest.from_file(str(APP), default_timeout=60).run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(app.error), 1)
            self.assertTrue(any(VERSION in el.value for el in app.caption))

    def test_sparse_individual_data_does_not_break_any_tab(self):
        sample = self.games.copy()
        for stat in STATS:
            sample[f"player_{stat}"] = float("nan")
        with patch("career_core.load_career", return_value=(sample, self.awards)):
            app = AppTest.from_file(str(APP), default_timeout=60).run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(app.tabs), 7)
            self.assertTrue(any("Nenhum recorde individual" in e.value for e in app.info))
            self.assertEqual(next(m.value for m in app.metric if m.label == "Recorde: Pontos individuais"), "—")
            self.assertEqual(next(m.value for m in app.metric if m.label == "Total registrado: Pontos"), "—")


if __name__ == "__main__":
    unittest.main()
