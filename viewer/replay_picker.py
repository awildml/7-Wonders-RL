"""Sidebar file picker for the replay viewer's existing show_replay function."""

from pathlib import Path

import streamlit as st


def select_replay(replay_root):
    replay_root = Path(replay_root)
    latest = replay_root / "last_game.json"
    archived = sorted(
        (path for path in replay_root.rglob("*.json") if path != latest),
        key=lambda path: str(path.relative_to(replay_root)),
        reverse=True,
    )
    choices = ([latest] if latest.is_file() else []) + archived
    if not choices:
        return latest  # The viewer's existing missing-file message handles this.

    selected = st.sidebar.selectbox(
        "Replay",
        options=choices,
        format_func=lambda path: str(path.relative_to(replay_root)),
        key="training_replay_picker",
    )
    if st.session_state.get("loaded_replay_path") != str(selected):
        st.session_state.pop("replay_data", None)
        st.session_state["replay_index"] = 0
        st.session_state["replay_show_scores"] = False
        st.session_state["loaded_replay_path"] = str(selected)

    return selected
