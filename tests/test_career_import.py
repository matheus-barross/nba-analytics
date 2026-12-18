"""Importações verificadas em cópias temporárias: o histórico real não é gravado."""

import csv
import io
import shutil
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from career_core import GAME_COLUMNS, ROOT, STATS, load_career
from career_import import ImportErrorDetail, parse_current_season, prepare_import, save_plan


HEADERS = ["Jogo", "Data", "Adversário", "Casa/Fora", "W/L", "PTS", "REB", "AST", "FGM", "FGA", "FG%", "BLK", "TO", "STL", "Impacto",
           "Companheiro destaque", "C PTS", "C REB", "C AST", "C FGM", "C FGA", "C FG%", "C BLK", "C TO", "C STL", "C Impacto",
           "PTS Time", "PTS Adversário", "Rival destaque", "R PTS", "R REB", "R AST", "R FGM", "R FGA", "R FG%", "R BLK", "R TO", "R STL", "R Impacto", "Nota / contexto"]
PLAYOFF_HEADERS = ["Jogo", "Adversário", "Rodada", *HEADERS[3:]]


def as_cells(row, playoff=False):
    def value(v):
        if pd.isna(v):
            return ""
        if isinstance(v, (int, float)):
            return (str(int(v)) if float(v).is_integer() else str(v).replace(".", ","))
        return v
    def stats(role):
        vals = [value(row[f"{role}_{stat}"]) for stat in STATS]
        return vals[:5] + [""] + vals[5:]
    leading = [row["game"], row["opponent"], row["round"]] if playoff else [row["game"], "", row["opponent"]]
    return [*map(value, leading), value(row["venue"]), row["result"], *stats("player"), value(row["companion_name"]),
            *stats("companion"), value(row["team_points"]), value(row["opp_points"]), value(row["rival_name"]), *stats("rival"), "NOTA PRIVADA: NÃO ENTRA NO SNAPSHOT"]


def fixture(regular, playoffs, delimiter=",", season="2004-05", team="Los Angeles Lakers"):
    sio = io.StringIO(newline="")
    writer = csv.writer(sio, delimiter=delimiter)
    writer.writerows([["NBA 2K27 — TEMPORADA ATUAL"], ["Temporada", season, "Equipe", team], [], ["JOGOS — TEMPORADA REGULAR"], HEADERS])
    writer.writerows(regular)
    writer.writerows([[], ["METAS PLAYOFFS"], ["JOGOS — PLAYOFFS"], PLAYOFF_HEADERS])
    writer.writerows(playoffs)
    writer.writerow(["RANKING DE COMPANHEIROS"])
    return sio.getvalue().encode("utf-8-sig")


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "career_data"
        self.root.mkdir()
        shutil.copy(ROOT / "awards.csv", self.root / "awards.csv")
        # Fixture sintética, separada da carreira real e estável após futuras importações.
        row = dict.fromkeys(GAME_COLUMNS)
        row.update(season="2004-05", team="Los Angeles Lakers", phase="Temporada regular", game=1,
                   opponent="Equipe de teste", venue="Não informado", result="W", team_points=102, opp_points=68,
                   player_points=42, player_rebounds=16, player_assists=13, player_fgm=19, player_fga=26,
                   player_blocks=11, player_turnovers=9, player_steals=0, player_impact=100.3,
                   companion_name="Companheiro de teste", companion_points=27, companion_rebounds=8,
                   companion_assists=2, companion_fgm=12, companion_fga=25, companion_blocks=0,
                   companion_turnovers=0, companion_steals=1, companion_impact=42.2,
                   rival_name="Rival de teste", rival_points=27, rival_rebounds=5, rival_assists=0,
                   rival_fgm=11, rival_fga=30, rival_blocks=0, rival_turnovers=1, rival_steals=0, rival_impact=28.3)
        archived = {**row, "season": "2003-04"}
        playoff = {**row, "phase": "Playoffs", "round": "1ª Rodada", "venue": "Fora"}
        pd.DataFrame([archived, row, playoff], columns=GAME_COLUMNS).to_csv(self.root / "games.csv", index=False)
        self.original = (self.root / "games.csv").read_bytes()
        games, _ = load_career(self.root)
        self.current = games[games.season.eq("2004-05")]
        self.regular = [as_cells(r) for r in self.current[self.current.phase.eq("Temporada regular")].to_dict("records")]
        self.playoffs = [as_cells(r, True) for r in self.current[self.current.phase.eq("Playoffs")].to_dict("records")]

    def test_fixture_roundtrip(self):
        for delim in (",", ";", "\t"):
            plan = prepare_import(fixture(self.regular, self.playoffs + [[5], [6]], delim), self.root)
            self.assertEqual((plan.unchanged, plan.pending, plan.protected), (2, 2, 1))
            self.assertFalse(plan.changed)
            self.assertEqual(len(plan.proposed), 3)
            self.assertIsNone(save_plan(plan, self.root))
            self.assertEqual((self.root / "games.csv").read_bytes(), self.original)

    def test_classification_extracted_without_publishing_note(self):
        row = self.regular[0].copy()
        row[-1] = "Jogado manualmente. NOTA PRIVADA DE TESTE."
        plan = prepare_import(fixture([row], []), self.root)
        self.assertEqual(plan.fills.campo.tolist(), ["mode"])
        updated = plan.proposed[plan.proposed.season.eq("2004-05") & plan.proposed.phase.eq("Temporada regular")].iloc[0]
        self.assertEqual(updated['mode'], "Manual")
        self.assertNotIn("NOTA PRIVADA", plan.proposed.to_csv())
        row[-1] = "Jogo simulado (inferido: minutos)."
        self.assertFalse(prepare_import(fixture([row], []), self.root).changed)

    def test_append_and_backup_then_idempotent(self):
        new = self.playoffs[-1].copy()
        new[0], new[1], new[2] = "2", "Adversário de teste", "Rodada de teste"
        content = fixture(self.regular, self.playoffs + [new, [3]])
        plan = prepare_import(content, self.root)
        self.assertEqual(len(plan.additions), 1)
        self.assertEqual(len(plan.proposed), 4)
        self.assertEqual((self.root / "games.csv").read_bytes(), self.original)
        backup = save_plan(plan, self.root, Path(self.temp.name) / "backups")
        self.assertEqual(backup.read_bytes(), self.original)
        self.assertNotIn(b"NOTA PRIVADA", (self.root / "games.csv").read_bytes())
        self.assertEqual(len(load_career(self.root)[0]), 4)
        self.assertFalse(prepare_import(content, self.root).changed)

    def test_fills_and_conflicts_are_separate(self):
        row = self.regular[0].copy()
        row[3] = "Casa"         # mando antes não informado
        row[5] = "43"           # valor divergente, inicialmente 42
        row[14] = ""            # não apaga o impacto existente
        content = fixture([row], [])
        plan = prepare_import(content, self.root)
        self.assertEqual(len(plan.fills), 1)
        self.assertEqual(len(plan.conflicts), 1)
        new = plan.proposed[(plan.proposed.season.eq("2004-05")) & plan.proposed.phase.eq("Temporada regular") & plan.proposed.game.eq(1)].iloc[0]
        self.assertEqual((new.venue, new.player_points, new.player_impact), ("Casa", 42, 100.3))
        plan = prepare_import(content, self.root, apply_conflicts=True)
        new = plan.proposed[(plan.proposed.season.eq("2004-05")) & plan.proposed.phase.eq("Temporada regular") & plan.proposed.game.eq(1)].iloc[0]
        self.assertEqual(new.player_points, 43)

    def test_changed_highlight_never_combines_two_players(self):
        row = self.regular[0].copy()
        row[28] = "Outro destaque de teste"
        row[38] = ""  # impacto da nova pessoa desconhecido
        content = fixture([row], [])
        old = prepare_import(content, self.root)
        self.assertFalse(old.changed)
        corrected = prepare_import(content, self.root, apply_conflicts=True)
        game = corrected.proposed[corrected.proposed.season.eq("2004-05") & corrected.proposed.phase.eq("Temporada regular") & corrected.proposed.game.eq(1)].iloc[0]
        self.assertEqual(game.rival_name, "Outro destaque de teste")
        self.assertTrue(pd.isna(game.rival_impact))

    def test_reject_duplicate_partial_invalid_and_wrong_files(self):
        row = self.regular[0].copy()
        for content in [fixture([row, row], []), fixture([row[:6]], []), b"name,value\nx,1\n", fixture([row], [], season="2003-04"), fixture([row], [], team="Outro time")]:
            with self.assertRaises(ValueError):
                prepare_import(content, self.root)
        invalid = row.copy()
        invalid[26], invalid[27] = "55", "100"
        with self.assertRaises(ValueError):
            prepare_import(fixture([invalid], []), self.root)
        self.assertEqual((self.root / "games.csv").read_bytes(), self.original)

    def test_stale_preview_cannot_overwrite(self):
        row = self.regular[0].copy()
        row[3] = "Casa"
        plan = prepare_import(fixture([row], []), self.root)
        (self.root / "games.csv").write_bytes(self.original + b"\n")
        with self.assertRaises(ImportErrorDetail):
            save_plan(plan, self.root)
        self.assertEqual((self.root / "games.csv").read_bytes(), self.original + b"\n")

    def test_new_season_with_same_layout(self):
        plan = prepare_import(fixture([self.regular[0]], [], season="2005-06", team="Equipe de teste"), self.root)
        self.assertEqual(len(plan.additions), 1)
        self.assertEqual(plan.protected, 3)

    def test_update_screen_starts_without_writing(self):
        app = AppTest.from_file(str(ROOT.parent / "update_app.py"), default_timeout=30).run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(app.metric[0].value, str(len(load_career()[0])))

    def test_update_screen_preview_and_confirm_in_temporary_copy(self):
        new = self.playoffs[-1].copy()
        new[0] = "2"
        content = fixture(self.regular, self.playoffs + [new])
        uploaded = io.BytesIO(content)
        with patch("streamlit.file_uploader", return_value=uploaded), \
             patch("career_core.load_career", side_effect=lambda: load_career(self.root)), \
             patch("career_import.prepare_import", side_effect=lambda content, apply_conflicts=False: prepare_import(content, self.root, apply_conflicts)), \
             patch("career_import.save_plan", side_effect=lambda plan: save_plan(plan, self.root, Path(self.temp.name) / "backups")):
            app = AppTest.from_file(str(ROOT.parent / "update_app.py"), default_timeout=30).run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(load_career(self.root)[0]), 3)
            self.assertEqual(next(m.value for m in app.metric if m.label == "Novos jogos"), "1")
            app.button(key="save_update").click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(load_career(self.root)[0]), 4)
            self.assertEqual(len(list((Path(self.temp.name) / "backups").glob("*.csv"))), 1)


if __name__ == "__main__":
    unittest.main()
