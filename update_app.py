"""Tela de atualização LOCAL; não é a entrada da demonstração hospedada."""

import hashlib

import pandas as pd
import streamlit as st

from career_core import KEY, PHASES, load_career
from career_import import prepare_import, save_plan
from version import VERSION


def change_table(frame):
    if frame.empty:
        return
    show = frame.copy()
    for col in ("atual", "planilha"):
        show[col] = show[col].map(lambda v: "—" if pd.isna(v) else str(v))
    st.dataframe(show.rename(columns={"season": "Temporada", "phase": "Fase", "game": "Jogo", "campo": "Campo", "atual": "Valor atual", "planilha": "Valor da planilha"}), hide_index=True, width="stretch")


def main():
    st.set_page_config(page_title="NBA Analytics | Atualizar dados", page_icon="🏀", layout="wide")
    st.title("Atualizar NBA Analytics")
    st.caption(f"V{VERSION} · Importação local · A planilha permanece como fonte dos dados")
    if st.session_state.get("update_success"):
        st.success(st.session_state.update_success)
    try:
        games, _ = load_career()
    except (OSError, ValueError) as e:
        st.error(f"Não consegui abrir o histórico atual: {e}")
        return
    if games.empty:
        st.error("O histórico inicial está vazio. Restaure um snapshot válido antes de importar novas partidas.")
        return
    latest = games.season.max()
    c1, c2, c3 = st.columns(3)
    c1.metric("Partidas armazenadas", len(games))
    c2.metric("Temporada mais recente", latest)
    c3.metric("Playoffs da temporada", int((games.season.eq(latest) & games.phase.eq("Playoffs")).sum()))
    st.markdown("**1.** No Google Sheets, abra a aba **Temporada Atual**. Vá em **Arquivo → Fazer download → Valores separados por vírgulas (.csv, página atual)**.\n\n**2.** Selecione esse arquivo abaixo e confira a proposta. Só depois salve.")
    upload = st.file_uploader("CSV da aba Temporada Atual", type=["csv"], key="season_csv")
    if upload is None:
        st.info("Nenhum dado será modificado até que você confirme uma atualização.")
        return
    accept = st.checkbox("Aplicar também correções de valores já preenchidos", value=False, key="apply_conflicts",
                         help="Desmarcado: preserva os valores conhecidos. Marcado: aplica as divergências exibidas na prévia. Revise cada uma antes de salvar.")
    try:
        plan = prepare_import(upload.getvalue(), apply_conflicts=accept)
    except (ValueError, OSError) as e:
        st.error(f"Importação bloqueada: {e}")
        return
    st.subheader(f"Prévia · {plan.season} · {plan.team}")
    for col, label, value in zip(st.columns(4), ["Novos jogos", "Campos completados", "Divergências", "Jogos sem mudanças"],
                                 [len(plan.additions), len(plan.fills), len(plan.conflicts), plan.unchanged]):
        col.metric(label, value)
    st.caption(f"{plan.pending} espaços sem partida concluída ignorados · {plan.protected} partidas fora do CSV preservadas · {len(plan.proposed)} partidas após a atualização")
    if not plan.additions.empty:
        st.subheader("Partidas novas")
        st.dataframe(plan.additions[KEY + ["round", "opponent", "venue", "result", "team_points", "opp_points", "player_points", "player_rebounds", "player_assists"]].rename(columns={
            "season": "Temporada", "phase": "Fase", "game": "Jogo", "round": "Rodada", "opponent": "Adversário", "venue": "Mando", "result": "W/L", "team_points": "Pontos do time", "opp_points": "Pontos rival", "player_points": "PTS", "player_rebounds": "REB", "player_assists": "AST"}), hide_index=True, width="stretch")
    if not plan.fills.empty:
        st.subheader("Campos antes vazios")
        change_table(plan.fills)
    if not plan.conflicts.empty:
        st.subheader("Divergências com o histórico")
        st.warning("As divergências serão substituídas se você salvar. Se o jogador destaque mudar, as antigas estatísticas dele não serão atribuídas ao novo nome." if accept else "As divergências serão preservadas; somente novos jogos e campos antes vazios serão incorporados.")
        change_table(plan.conflicts)
    for phase in PHASES:
        numbers = set(plan.proposed.loc[plan.proposed.season.eq(plan.season) & plan.proposed.phase.eq(phase), "game"].astype(int))
        gaps = sorted(set(range(1, max(numbers) + 1)) - numbers) if numbers else []
        if gaps:
            st.warning(f"{phase}: jogos não registrados entre os existentes: {', '.join(map(str, gaps))}. Não serão inventados nem preenchidos automaticamente.")
    if not plan.changed:
        st.success("Nenhuma alteração selecionada. O histórico já está atualizado para os dados deste CSV.")
        return
    token = (hashlib.sha256(upload.getvalue()).hexdigest(), plan.digest, accept)
    reviewed_token = st.session_state.get("reviewed_import")
    st.session_state.reviewed_import = token
    st.info("Salvar modifica somente o arquivo local de partidas e cria um backup. Prêmios, planilha original e hospedagem não são alterados automaticamente.")
    if st.button("Salvar atualização local", type="primary", key="save_update"):
        if reviewed_token != token:
            st.warning("A prévia mudou desde a última exibição. Confira os novos valores e clique novamente se estiver de acordo.")
            return
        try:
            backup = save_plan(plan)
            st.session_state.update_success = f"Última atualização salva: {len(plan.proposed)} partidas. Backup local: {backup.name}. Para atualizar o site, revise os dados e publique pelo Git."
            st.rerun()
        except (ValueError, OSError) as e:
            st.error(f"Não foi possível salvar: {e}")


if __name__ == "__main__":
    main()
