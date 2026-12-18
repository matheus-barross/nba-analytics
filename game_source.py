"""Classificação conservadora: nunca deduz modalidade a partir do desempenho."""

import re
import unicodedata

UNKNOWN = "Desconhecido"
MODES = ["Manual", "Simulado", UNKNOWN]
ORIGINS = ["Registro direto", "Reconstruído (prints)", "Reconstruído (parcial)", "Estimado", UNKNOWN]


def normalize(value):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", str(value or ""))
                            if not unicodedata.combining(c)).lower().split())


def classify_note(note):
    s = normalize(note)
    manual = bool(re.search(r"(?:^|[.!;]\s*)\s*(?:jogado manualmente\b|modalidade:\s*(?:jogado|manual)\b)", s))
    simulated = bool(re.search(r"(?:^|[.!;]\s*)\s*(?:jogo simulado\b|modalidade:\s*simulado\b)", s))
    mode = UNKNOWN if ("inferid" in s or "modalidade nao confirmada" in s or manual == simulated) else ("Manual" if manual else "Simulado")
    if s.startswith("reconstruido/estimado"):
        origin = "Estimado"
    elif s.startswith("reconstruido/parcial") or ("recuperadas em jogos recentes" in s and "indisponivel" in s):
        origin = "Reconstruído (parcial)"
    elif s.startswith("reconstruido de prints"):
        origin = "Reconstruído (prints)"
    else:
        origin = UNKNOWN
    return mode, origin


def explicit_class(value, options):
    """Colunas opcionais de classificação usam vocabulário fechado."""
    if not str(value or "").strip():
        return UNKNOWN
    mapping = {normalize(v): v for v in options}
    if options == MODES:
        mapping["jogado"] = "Manual"
    key = normalize(value)
    if key not in mapping:
        raise ValueError(f"Classificação inválida: {value!r}. Use {', '.join(options)}.")
    return mapping[key]
