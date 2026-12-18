"""Diagnóstico local de leitura: verifica o snapshot antes de uma publicação."""

from career_core import ROOT, STATS, load_career, team_summary, player_summary, season_summary
from version import VERSION


def audit(root=ROOT):
    games, awards = load_career(root)
    if games.empty:
        raise ValueError("Histórico sem partidas registradas.")
    scores = team_summary(games)
    gaps = []
    for (season, phase), group in games.groupby(["season", "phase"], sort=False):
        numbers = set(group.game)
        missing = sorted(set(range(1, max(numbers) + 1)) - numbers)
        if missing:
            gaps.append((season, phase, missing))
    return {"version": VERSION, "games": scores["games"], "wins": scores["wins"], "losses": scores["losses"],
            "campaigns": season_summary(games), "last": games.iloc[-1]["match"],
            "venue_known": int(games.venue.isin(["Casa", "Fora"]).sum()),
            "companion_known": int(games.companion_name.notna().sum()),
            "rival_known": int(games.rival_name.notna().sum()),
            "coverage": player_summary(games)["coverage"], "gaps": gaps,
            "awards": awards.status.value_counts().to_dict(), "modes": games['mode'].value_counts().to_dict(), "origins": games.origin.value_counts().to_dict()}


def main():
    print(f"NBA Analytics V{VERSION} | Diagnóstico somente leitura")
    try:
        result = audit()
    except (OSError, ValueError) as exc:
        print(f"FALHA: {exc}")
        return 1
    total = result["games"]
    print(f"Histórico válido: {total} partidas | {result['wins']} vitórias | {result['losses']} derrotas")
    print(f"Última partida: {result['last']}")
    print("\nCampanhas registradas:")
    for row in result["campaigns"].itertuples(index=False):
        print(f"  {row.season} | {row.phase}: {row.games} jogos ({row.wins}-{row.losses})")
    print(f"\nMando conhecido: {result['venue_known']}/{total}")
    print(f"Destaques registrados: companheiros {result['companion_known']}/{total}; rivais {result['rival_known']}/{total}")
    print("Modalidades: " + "; ".join(f"{k}: {v}" for k, v in result["modes"].items()))
    print("Origens: " + "; ".join(f"{k}: {v}" for k, v in result["origins"].items()))
    coverage = result["coverage"]
    partial = [f"{stat}: {coverage[stat]}/{total}" for stat in [*STATS, "fg_pct"] if coverage[stat] < total]
    print("Cobertura individual parcial: " + ("; ".join(partial) if partial else "nenhuma"))
    for season, phase, missing in result["gaps"]:
        print(f"ATENÇÃO: {season} | {phase}: números não registrados {', '.join(map(str, missing))}")
    print("Conquistas: " + "; ".join(f"{k}: {v}" for k, v in result["awards"].items()))
    print("\nOK: estrutura e regras básicas validadas. Ausências não foram preenchidas. Nenhum arquivo foi alterado.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
