"""Importação local e conservadora da aba Temporada Atual (CSV)."""

import argparse
import csv
import hashlib
import io
import math
import os
import re
import tempfile
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd

from career_core import GAME_COLUMNS, KEY, ROOT, STATS, validate_career
from game_source import MODES, ORIGINS, UNKNOWN, classify_note, explicit_class


class ImportErrorDetail(ValueError):
    """Arquivo ou registro que precisa de revisão antes da importação."""


ALIASES = {"A. Kirilenko": "Andrei Kirilenko", "D. Nowitzki": "Dirk Nowitzki", "E. Brand": "Elton Brand",
           "K. Garnett": "Kevin Garnett", "P. Gasol": "Pau Gasol", "R. Allen": "Ray Allen",
           "G. Payton": "Gary Payton", "K. Bryant": "Kobe Bryant", "S. O'Neal": "Shaquille O'Neal"}
STAT_HEADERS = dict(zip(STATS, ["pts", "reb", "ast", "fgm", "fga", "blk", "to", "stl", "impacto"]))
MISSING = {"", "-", "—", "–"}
NUMERIC = {"game", "team_points", "opp_points", *[f"{r}_{s}" for r in ("player", "companion", "rival") for s in STATS]}


def norm(value):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", str(value or "")) if not unicodedata.combining(c)).lower().split())


def clean(value):
    value = str(value or "").strip()
    return None if value in MISSING else value


def number(value, field, line):
    value = clean(value)
    if value is None:
        return None
    # A exportação pt-BR pode conter vírgula decimal ou ponto decimal.
    raw = value.replace("\u00a0", "").replace(" ", "")
    if "," in raw and "." in raw:
        raw = raw.replace(".", "").replace(",", ".") if raw.rfind(",") > raw.rfind(".") else raw.replace(",", "")
    else:
        raw = raw.replace(",", ".")
    try:
        n = float(raw)
        if not math.isfinite(n):
            raise ValueError
        if not field.endswith("impact"):
            if n < 0 or not n.is_integer():
                raise ValueError
            return int(n)
        return n
    except ValueError as exc:
        raise ImportErrorDetail(f"Linha {line}: valor inválido em {field}: {value!r}.") from exc


def _read_rows(content):
    if len(content) > 5_000_000:
        raise ImportErrorDetail("Arquivo maior que 5 MB. Exporte somente a aba Temporada Atual.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ImportErrorDetail("O arquivo não está em UTF-8. Baixe novamente o CSV diretamente do Google Sheets.") from exc
    for delimiter in [",", ";", "\t"]:
        rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
        if any(row and norm(row[0]) == "jogo" and "w/l" in [norm(v) for v in row] for row in rows):
            return rows
    raise ImportErrorDetail("Não encontrei os cabeçalhos de jogos. Exporte a aba Temporada Atual como CSV (não a planilha inteira em Excel).")


def _header_map(row, line):
    h = {norm(v): i for i, v in enumerate(row) if norm(v)}
    phase = "Playoffs" if "rodada" in h else "Temporada regular"
    required = {"game": "jogo", "opponent": "adversario", "venue": "casa/fora", "result": "w/l",
                "team_points": "pts time", "opp_points": "pts adversario", "companion_name": "companheiro destaque", "rival_name": "rival destaque"}
    if phase == "Playoffs":
        required["round"] = "rodada"
    elif "data" not in h:
        raise ImportErrorDetail(f"Linha {line}: não foi possível identificar a fase do cabeçalho.")
    for role, prefix in [("player", ""), ("companion", "c "), ("rival", "r ")]:
        for key, label in STAT_HEADERS.items():
            required[f"{role}_{key}"] = prefix + label
    missing = [label for label in required.values() if label not in h]
    if missing:
        raise ImportErrorDetail(f"Linha {line}: cabeçalho incompleto: {', '.join(missing)}.")
    fields = {field: h[label] for field, label in required.items()}
    for key, label in [("note", "nota / contexto"), ("mode", "modalidade"), ("origin", "origem do registro")]:
        if label in h:
            fields[key] = h[label]
    return phase, fields


def parse_current_season(content):
    """Recebe o CSV baixado do Sheets; ignora percentuais derivados e notas privadas."""
    rows = _read_rows(content)
    season = team = None
    for row in rows[:20]:
        if len(row) >= 4 and norm(row[0]) == "temporada" and norm(row[2]) == "equipe":
            season, team = clean(row[1]), clean(row[3])
            break
    if not season or not re.fullmatch(r"\d{4}-\d{2}", season) or int(season[-2:]) != (int(season[:4]) + 1) % 100 or not team:
        raise ImportErrorDetail("Temporada/equipe não identificadas no cabeçalho. Confirme a aba exportada.")
    phase = fields = None
    found_phases = set()
    games = []
    pending = 0
    for line, row in enumerate(rows, start=1):
        if not row or not any(clean(v) for v in row):
            continue
        first = norm(row[0])
        if first == "jogo" and "w/l" in [norm(v) for v in row]:
            phase, fields = _header_map(row, line)
            if phase in found_phases:
                raise ImportErrorDetail(f"Linha {line}: cabeçalho repetido para {phase}.")
            found_phases.add(phase)
            continue
        if phase is None:
            continue
        if not re.fullmatch(r"\d+(?:[.,]0+)?", first):
            # Títulos de seções separam tabelas; um jogo sem número, mas com placar, é erro.
            def cell(field):
                i = fields.get(field, -1)
                return clean(row[i]) if 0 <= i < len(row) else None
            if cell("result") in ("W", "L") or (cell("team_points") and cell("opp_points")):
                raise ImportErrorDetail(f"Linha {line}: partida sem número válido.")
            phase = fields = None
            continue
        def cell(field):
            i = fields.get(field, -1)
            return clean(row[i]) if 0 <= i < len(row) else None
        has_result = any(cell(k) is not None for k in NUMERIC - {"game"}) or cell("result") is not None
        if not has_result:
            pending += 1
            continue
        parsed = {field: None for field in GAME_COLUMNS}
        parsed.update(season=season, team=team, phase=phase)
        for field in fields:
            if field in ("note", "mode", "origin"):
                continue
            v = cell(field)
            parsed[field] = number(v, field, line) if field in NUMERIC else v
        mode, origin = classify_note(cell("note"))
        try:
            parsed["mode"] = explicit_class(cell("mode"), MODES) if cell("mode") is not None else mode
            parsed["origin"] = explicit_class(cell("origin"), ORIGINS) if cell("origin") is not None else origin
        except ValueError as exc:
            raise ImportErrorDetail(f"Linha {line}: {exc}") from exc
        if any(parsed[k] is None for k in ["opponent", "result", "team_points", "opp_points"]):
            raise ImportErrorDetail(f"Linha {line}: jogo {parsed['game']} ({phase}) incompleto: adversário, W/L e ambos os placares são obrigatórios.")
        if phase == "Playoffs" and not parsed["round"]:
            raise ImportErrorDetail(f"Linha {line}: informe a rodada dos playoffs.")
        if not 1 <= parsed["game"] <= (82 if phase == "Temporada regular" else 28):
            raise ImportErrorDetail(f"Linha {line}: número de jogo fora dos limites da fase.")
        parsed["result"] = parsed["result"].upper()
        parsed["venue"] = {"casa": "Casa", "fora": "Fora", "nao informado": "Não informado", "": "Não informado"}.get(norm(parsed["venue"]), parsed["venue"])
        for role in ("companion", "rival"):
            field = f"{role}_name"
            if parsed[field] is not None:
                parsed[field] = ALIASES.get(parsed[field], parsed[field])
            elif any(parsed[f"{role}_{s}"] is not None for s in STATS):
                raise ImportErrorDetail(f"Linha {line}: existem estatísticas de {role}, mas o nome do destaque está vazio.")
        games.append(parsed)
    if found_phases != {"Temporada regular", "Playoffs"}:
        raise ImportErrorDetail("O CSV precisa conter os dois cabeçalhos: temporada regular e playoffs.")
    if not games:
        raise ImportErrorDetail("Nenhuma partida concluída encontrada na exportação.")
    frame = pd.DataFrame(games, columns=GAME_COLUMNS)
    if frame.duplicated(KEY).any():
        raise ImportErrorDetail("O CSV contém jogos duplicados na mesma temporada e fase.")
    return frame, pending, season, team


def missing(value, field):
    return pd.isna(value) or (field == "venue" and value == "Não informado") or (field in ("mode", "origin") and value == UNKNOWN)


def equal(a, b, field):
    if missing(a, field) and missing(b, field):
        return True
    if missing(a, field) or missing(b, field):
        return False
    return math.isclose(float(a), float(b), rel_tol=0, abs_tol=1e-8) if field in NUMERIC else a == b


@dataclass
class Plan:
    proposed: pd.DataFrame
    additions: pd.DataFrame
    fills: pd.DataFrame
    conflicts: pd.DataFrame
    unchanged: int
    pending: int
    protected: int
    season: str
    team: str
    digest: str
    apply_conflicts: bool

    @property
    def changed(self):
        return len(self.additions) + len(self.fills) + (len(self.conflicts) if self.apply_conflicts else 0) > 0


def prepare_import(content, root=ROOT, apply_conflicts=False):
    root = Path(root)
    original = (root / "games.csv").read_bytes()
    raw = pd.read_csv(io.BytesIO(original))
    awards = pd.read_csv(root / "awards.csv")
    existing, _ = validate_career(raw, awards)
    imported, pending, season, team = parse_current_season(content)
    # Validate source first, including rows whose known values would otherwise be protected.
    imported, _ = validate_career(imported, awards)
    if season < existing.season.max():
        raise ImportErrorDetail("Esta exportação parece antiga. Use a aba da temporada mais recente; a importação não substitui temporadas arquivadas.")
    latest = existing.season.max()
    if int(season[:4]) > int(latest[:4]) + 1:
        raise ImportErrorDetail("A temporada exportada pula mais de um ano. Confira a identificação no cabeçalho.")
    known_teams = set(existing.loc[existing.season.eq(season), "team"])
    if known_teams and known_teams != {team}:
        raise ImportErrorDetail("A equipe do cabeçalho diverge do histórico dessa temporada. Mudanças de equipe durante a campanha ainda não são suportadas pela importação.")
    known = {tuple(row[k] for k in KEY): row for row in existing[GAME_COLUMNS].to_dict("records")}
    incoming = imported[GAME_COLUMNS].to_dict("records")
    additions, fills, conflicts = [], [], []
    unchanged = 0
    for new in incoming:
        key = tuple(new[k] for k in KEY)
        if key not in known:
            known[key] = new
            additions.append(new)
            continue
        old = known[key]
        changed = False
        # If a highlight's identity changes, never merge values from two different players.
        # The role becomes a single explicit correction; blank new stats remain blank.
        skip = set()
        for role in ("companion", "rival"):
            name = f"{role}_name"
            if not missing(old[name], name) and not missing(new[name], name) and not equal(old[name], new[name], name):
                group = [name] + [f"{role}_{s}" for s in STATS]
                for field in group:
                    if not equal(old[field], new[field], field):
                        conflicts.append(dict(zip(KEY, key), campo=field, atual=old[field], planilha=new[field]))
                        if apply_conflicts:
                            old[field] = new[field]
                changed = True
                skip.update(group)
        for field in GAME_COLUMNS:
            if field in KEY or field in skip or missing(new[field], field) or equal(old[field], new[field], field):
                continue
            record = dict(zip(KEY, key), campo=field, atual=old[field], planilha=new[field])
            if missing(old[field], field):
                fills.append(record)
                old[field] = new[field]
            else:
                conflicts.append(record)
                if apply_conflicts:
                    old[field] = new[field]
            changed = True
        if not changed:
            unchanged += 1
    data, _ = validate_career(pd.DataFrame(known.values(), columns=GAME_COLUMNS), awards)
    changes = KEY + ["campo", "atual", "planilha"]
    return Plan(data[GAME_COLUMNS], pd.DataFrame(additions, columns=GAME_COLUMNS), pd.DataFrame(fills, columns=changes),
                pd.DataFrame(conflicts, columns=changes), unchanged, pending, len(existing) - len(set(map(tuple, existing[KEY].to_numpy())) & set(map(tuple, imported[KEY].to_numpy()))),
                season, team, hashlib.sha256(original).hexdigest(), apply_conflicts)


def _snapshot_bytes(frame):
    # Mantém a convenção do snapshot anterior: valores não vazios entre aspas.
    def line(values):
        return ",".join('"' + v.replace('"', '""') + '"' if v else "" for v in values)
    lines = [line(GAME_COLUMNS)]
    for row in frame[GAME_COLUMNS].itertuples(index=False, name=None):
        values = []
        for field, value in zip(GAME_COLUMNS, row):
            if pd.isna(value):
                values.append("")
            elif field in NUMERIC and float(value).is_integer():
                values.append(str(int(value)))
            else:
                values.append(str(value))
        lines.append(line(values))
    return ("\n".join(lines) + "\n").encode("utf-8")


def save_plan(plan, root=ROOT, backup_dir=None):
    """Backup local + substituição atômica do CSV. Nunca altera a planilha ou os prêmios."""
    if not plan.changed:
        return None
    root = Path(root)
    target = root / "games.csv"
    original = target.read_bytes()
    if hashlib.sha256(original).hexdigest() != plan.digest:
        raise ImportErrorDetail("O histórico mudou desde a prévia. Recarregue o CSV e confira a proposta novamente.")
    validate_career(plan.proposed, pd.read_csv(root / "awards.csv"))
    backup_dir = Path(backup_dir) if backup_dir else root.parent / "data" / "career_backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / f"games_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.csv"
    backup.write_bytes(original)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=root, prefix=".games_", suffix=".tmp", delete=False) as f:
            temp_path = Path(f.name)
            f.write(_snapshot_bytes(plan.proposed))
            f.flush()
            os.fsync(f.fileno())
        if hashlib.sha256(target.read_bytes()).hexdigest() != plan.digest:
            raise ImportErrorDetail("O histórico mudou durante a atualização. Nada foi substituído.")
        os.replace(temp_path, target)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()
    return backup


def main():
    parser = argparse.ArgumentParser(description="Atualiza localmente o histórico a partir do CSV da aba Temporada Atual.")
    parser.add_argument("csv", type=Path)
    parser.add_argument("--apply", action="store_true", help="Salva após mostrar a proposta.")
    parser.add_argument("--apply-conflicts", action="store_true", help="Aceita também alterações de valores já preenchidos.")
    args = parser.parse_args()
    try:
        plan = prepare_import(args.csv.read_bytes(), apply_conflicts=args.apply_conflicts)
        print(f"{plan.season} | {plan.team} | Novos: {len(plan.additions)} | Campos completados: {len(plan.fills)} | Divergências: {len(plan.conflicts)} | Iguais: {plan.unchanged} | Pendente: {plan.pending} | Protegidos: {plan.protected}")
        for frame in (plan.additions[KEY + ["opponent", "team_points", "opp_points"]], plan.fills, plan.conflicts):
            if not frame.empty:
                print(frame.to_string(index=False))
        if args.apply:
            path = save_plan(plan)
            print(f"Atualizado. Backup: {path}" if path else "Sem alterações para salvar.")
        else:
            print("Somente prévia. Use --apply após a conferência.")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
