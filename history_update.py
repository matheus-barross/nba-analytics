"""Atualizador exclusivamente local de eventos e checkpoints do Scout."""

import hashlib
import pandas as pd
import streamlit as st
from career_core import ROOT, PHASES, load_career
from analysis_core import (EVENT_COLUMNS, EVENT_TYPES, load_events, validate_events, load_scouts,
                           scout_export, merge_scouts, save_context)
from version import VERSION


def main():
    st.set_page_config(page_title="NBA Analytics | Histórico", layout="wide")
    st.title("Atualizar histórico da carreira")
    st.caption(f"V{VERSION} · Apenas local. O GitHub não é atualizado automaticamente.")
    try:
        games, _ = load_career()
        if games.empty:
            raise ValueError("Histórico de jogos vazio.")
        events_path = ROOT / "events.csv"
        scouts_path = ROOT / "scout_history.csv"
        events_before = events_path.read_bytes() if events_path.exists() else b""
        scouts_before = scouts_path.read_bytes() if scouts_path.exists() else b""
        events = load_events(games)
        scouts = load_scouts()
    except (ValueError, OSError) as exc:
        st.error(f"Histórico indisponível: {exc}")
        return
    if st.session_state.get("context_success"):
        st.success(st.session_state.context_success)
    section = st.radio("Atualizar", ["Eventos", "Scouts"], horizontal=True)
    if section == "Eventos":
        st.caption("Só registre fatos confirmados do save. Após publicação no GitHub público, estas informações poderão ser consultadas por qualquer pessoa. Não inclua dados pessoais ou links privados.")
        season = st.selectbox("Temporada", sorted(games.season.unique(), reverse=True))
        phase = st.selectbox("Fase", ["Não informada"] + PHASES)
        phase_value = None if phase == "Não informada" else phase
        available = games[games.season.eq(season) & games.phase.eq(phase)]
        game = st.selectbox("Partida (opcional)", [None] + available.game.astype(int).tolist(), format_func=lambda x: "Sem jogo exato" if x is None else str(x))
        category = st.selectbox("Tipo", EVENT_TYPES)
        event = st.text_input("Evento confirmado")
        source = st.text_input("Fonte / referência", value="Registro pessoal confirmado")
        if st.button("Registrar evento local", type="primary"):
            try:
                if not event.strip() or not source.strip():
                    raise ValueError("Preencha o evento e a referência.")
                new = pd.DataFrame([dict(season=season, phase=phase_value, game=game, category=category, event=event.strip(), source=source.strip())], columns=EVENT_COLUMNS)
                proposed = validate_events(pd.concat([events, new], ignore_index=True), games)
                backup = save_context(proposed, events_path, events_before)
                st.session_state.context_success = f"Evento salvo. Backup: {backup.name}."
                st.rerun()
            except (OSError, ValueError) as exc:
                st.error(str(exc))
        st.dataframe(events, hide_index=True, width="stretch")
    else:
        st.caption("Exporte apenas a aba BD Scout em CSV. O importador descarta as colunas narrativas e acrescenta checkpoints novos, sem sobrescrever relatórios arquivados.")
        upload = st.file_uploader("CSV da aba BD Scout", type=["csv"])
        st.write(f"{len(scouts)} checkpoints armazenados.")
        if upload is None:
            return
        try:
            proposed, additions = merge_scouts(scouts, scout_export(upload.getvalue()))
        except (ValueError, OSError) as exc:
            st.error(str(exc))
            return
        if additions.empty:
            st.info("Nenhum checkpoint novo.")
            return
        st.dataframe(additions, hide_index=True, width="stretch")
        token = hashlib.sha256(upload.getvalue() + scouts_before).hexdigest()
        previous = st.session_state.get("scout_preview")
        st.session_state.scout_preview = token
        if st.button("Salvar novos Scouts localmente", type="primary"):
            if previous != token:
                st.warning("A prévia mudou. Confira e clique novamente.")
                return
            try:
                backup = save_context(proposed, scouts_path, scouts_before)
                st.session_state.context_success = f"Scouts salvos. Backup: {backup.name}."
                st.rerun()
            except (ValueError, OSError) as exc:
                st.error(str(exc))


if __name__ == "__main__":
    main()
