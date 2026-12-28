"""Testes de origem, tendência, histórico e transparência da V1.1."""

import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest
from career_core import load_career, ROOT, validate_career
from game_source import classify_note, UNKNOWN
from analysis_core import (filter_source, rolling_trends, series_summary, coverage_summary, load_scouts,
                           scout_outcomes, load_events, timeline_events, validate_events, save_context,
                           scout_export, merge_scouts, SCOUT_EXPORT_HEADERS, EVENT_COLUMNS)


class AnalysisV11Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.games, cls.awards = load_career()

    def test_classifier_is_conservative_and_independent(self):
        for note, expected in [("Jogado manualmente.", ("Manual", UNKNOWN)), ("Jogo simulado.", ("Simulado", UNKNOWN)),
                               ("Modalidade: jogado — exemplo", ("Manual", UNKNOWN)), ("Jogo simulado (inferido: minutos).", (UNKNOWN, UNKNOWN)),
                               ("Modalidade não confirmada.", (UNKNOWN, UNKNOWN)), ("Jogo simulado. Jogado manualmente.", (UNKNOWN, UNKNOWN)),
                               ("RECONSTRUÍDO/ESTIMADO — exemplo", (UNKNOWN, "Estimado")), ("Reconstruído de prints de histórico", (UNKNOWN, "Reconstruído (prints)"))]:
            self.assertEqual(classify_note(note), expected)

    def test_snapshot_classification_reconciles_and_preserves_totals(self):
        games = self.games
        current = games[games.season.eq("2004-05") & games.game.le(82)]
        self.assertGreaterEqual(current['mode'].eq("Manual").sum(), 26)
        self.assertGreaterEqual(current['mode'].eq("Simulado").sum(), 52)
        self.assertEqual(int(games[games.season.eq("2003-04")].origin.eq("Estimado").sum()), 7)
        self.assertEqual(len(filter_source(games, origin="Sem estimativas")), len(games) - games.origin.eq("Estimado").sum())
        self.assertEqual(sum(games['mode'].value_counts()), len(games))
        legacy, _ = validate_career(games.drop(columns=["mode", "origin"]), self.awards)
        self.assertTrue(legacy['mode'].eq(UNKNOWN).all())

    def test_rolling_windows_reset_and_weight_fg(self):
        first = self.games.iloc[:10].copy()
        first["player_points"] = list(range(1, 11))
        first["player_fgm"] = list(range(1, 11))
        first["player_fga"] = [10] * 10
        second = first.iloc[:4].assign(season="2005-06")
        data = pd.concat([first, second], ignore_index=True)
        rolled = rolling_trends(data, "player_points")
        self.assertTrue(rolled.ma5.iloc[:4].isna().all())
        self.assertEqual(rolled.ma5.iloc[4], 3)
        self.assertEqual(rolled.ma10.iloc[9], 5.5)
        self.assertTrue(rolled.ma5.iloc[10:].isna().all())
        data.loc[0, "player_fga"] = 20
        weighted = rolling_trends(data, "fg_pct")
        self.assertAlmostEqual(weighted.ma5.iloc[4], 100 * 15 / 60)
        data.loc[1, "player_points"] = float('nan')
        self.assertTrue(pd.isna(rolling_trends(data, "player_points").ma5.iloc[4]))

    def test_playoff_and_coverage_totals(self):
        all_series = series_summary(self.games)
        self.assertEqual(all_series.games.sum(), self.games.phase.eq("Playoffs").sum())
        self.assertGreaterEqual(len(all_series[all_series.opponent.eq("Dallas Mavericks")]), 2)
        cover = coverage_summary(self.games)
        self.assertEqual(cover.games.sum(), len(self.games))
        self.assertEqual(cover.estimated.sum(), self.games.origin.eq("Estimado").sum())
        self.assertEqual(cover.venue_known.sum(), self.games.venue.ne("Não informado").sum())

    def test_scout_checkpoints_and_narrative_not_published(self):
        scouts = load_scouts()
        self.assertGreaterEqual(len(scouts), 13)
        self.assertEqual(len(scouts.columns), 16)
        outcomes = scout_outcomes(scouts, self.games, self.awards)
        self.assertEqual(len(outcomes), len(scouts))
        last = outcomes[(outcomes.season.eq("2004-05")) & outcomes.report.eq(4)].iloc[0]
        self.assertEqual(last.checkpoint, 79)
        self.assertEqual(last.record_actual, "74–5")
        self.assertEqual(last.later_games, len(self.games[self.games.season.eq("2004-05")]) - 79)
        self.assertEqual(last.mvp_result, "Conquistado")
        self.assertEqual(last.title_result, "Conquistado")
        end = outcomes[(outcomes.season.eq("2004-05")) & outcomes.report.eq(6)].iloc[0]
        self.assertEqual(end.checkpoint, 102)
        self.assertEqual(end.record_actual, "93–9")
        self.assertEqual(end.later_games, 0)
        self.assertTrue(outcomes.check_status.eq("Recorde reconciliado").all())

    def test_new_scout_export_drops_private_text_and_preserves_history(self):
        text = io.StringIO()
        writer = csv.writer(text)
        writer.writerow(SCOUT_EXPORT_HEADERS + ["Narrativa"])
        writer.writerow(["2004-05", "5", "13/12/2026 20:00", "Playoffs", "82", "4", "77–5", "81–5", "22,3", "96", "S", "96", "98", "98", "100", "100", "NOTA PRIVADA NÃO PUBLICAR"])
        parsed = scout_export(text.getvalue().encode())
        self.assertNotIn("NOTA PRIVADA", parsed.to_csv())
        initial = load_scouts()
        # No matter how many checkpoints are later appended, exact reimport is idempotent.
        old = initial[~(initial.season.eq("2004-05") & initial.report.eq(5))]
        full, additions = merge_scouts(old, parsed)
        self.assertEqual(len(additions), 1)
        _, again = merge_scouts(full, parsed)
        self.assertTrue(again.empty)

    def test_events_derived_and_atomic_local_copy(self):
        events = load_events(self.games)
        timeline = timeline_events(self.games, self.awards, events)
        self.assertGreaterEqual(len(timeline[timeline.category.eq("Conquista")]), self.awards.status.eq("Conquistado").sum())
        self.assertFalse(timeline.source.str.contains("Estimado", na=False).any())
        row = self.games.iloc[0]
        new = pd.DataFrame([[row.season, row.phase, row.game, "Lesão", "Evento de teste", "Fonte de teste"]], columns=EVENT_COLUMNS)
        valid = validate_events(new, self.games)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "career_data" / "events.csv"
            path.parent.mkdir()
            path.write_text(",".join(EVENT_COLUMNS) + "\n", encoding="utf-8")
            before = path.read_bytes()
            backup = save_context(valid, path, before)
            self.assertEqual(backup.read_bytes(), before)
            with self.assertRaises(ValueError):
                save_context(valid, path, before)

    def test_dashboard_modes_scouts_and_timeline(self):
        app = AppTest.from_file(str(ROOT.parent / "demo_app.py"), default_timeout=90).run()
        self.assertEqual(len(app.exception), 0)
        charts = [json.loads(el.proto.spec) for el in app.get("vega_lite_chart")]
        percent = next(spec for spec in charts if spec.get("title") == "Aproveitamento acumulado no recorte")
        self.assertEqual(percent["encoding"]["y"]["axis"]["format"], ".0f")
        self.assertEqual(percent["encoding"]["y"]["scale"]["domain"], [0, 100])
        app.selectbox(key="filter_mode").set_value("Manual").run()
        self.assertEqual(len(app.exception), 0)
        expected = self.games[(self.games.season.eq(self.games.season.max())) & self.games['mode'].eq("Manual")]
        self.assertEqual(app.metric[0].value, str(len(expected)))
        app.selectbox(key="history_section").set_value("Histórico dos Scouts").run()
        self.assertEqual(len(app.exception), 0)
        app.selectbox(key="history_section").set_value("Linha do tempo").run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(len(app.button), 0)
        updater = AppTest.from_file(str(ROOT.parent / "history_update.py"), default_timeout=60).run()
        self.assertEqual(len(updater.exception), 0)


if __name__ == "__main__":
    unittest.main()
