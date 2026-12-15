# TODO: 
# 1. Display game position
# 2. Game history record 
# 3. Replay controls 
# 4. Automatic playback
# 5. Card & wonder styling 

"""Display an initial position or browse a recorded game.

Place this file at viewer/app.py, alongside the game_env package.
Run from the project root: python -m streamlit run viewer/app.py
"""

from html import escape
import json
from pathlib import Path

from types import SimpleNamespace
from game_env.scoring import score 

import base64
import mimetypes

import streamlit as st
from replay_picker import select_replay
from configs.ppo_config import EXPERIMENT, get_output_roots

ASSET_DIR = Path(__file__).resolve().parent / "assets"
IMAGE_MAP_PATH = ASSET_DIR / "image_map.json"

if IMAGE_MAP_PATH.is_file():
    with IMAGE_MAP_PATH.open(encoding="utf-8") as file: 
        IMAGE_MAP = json.load(file) 
else: 
    IMAGE_MAP = {} 

PROJECT_ROOT = Path(__file__).resolve().parents[1]

OUTPUT_ROOTS = get_output_roots(EXPERIMENT, PROJECT_ROOT)
REPLAY_PATH = OUTPUT_ROOTS["replays_root"] / "last_game.json"

DEFAULT_WONDERS = (("Alexandria", "A"), ("Ephesos", "A"), ("Gizah", "A"))
CARD_COLOURS = {
    "brown": "#8b5e3c", "grey": "#64748b", "yellow": "#c18b10",
    "blue": "#2672bd", "green": "#27835b", "red": "#bb4545", "purple": "#8253b3",
}
SPECIAL_LABELS = {
    "L_discount_common": "Buy raw resources from the left for 1 coin each",
    "R_discount_common": "Buy raw resources from the right for 1 coin each",
    "LR_discount_rare": "Buy manufactured resources from either neighbour for 1 coin each",
    "last_card_construct": "Play the last card of each Age",
    "discard_pile_construct": "Construct a card from the discard pile for free",
    "first_colour_card_free": "First construction of each colour is free",
    "first_age_card_free": "First normal-round card of each Age is free",
    "last_age_card_free": "Last normal-round card of each Age is free",
}
CARD_STYLE = """
<style>
.wonder-card {
    border: 1px solid #cbd5e1; border-top: 7px solid var(--card-colour);
    border-radius: 10px; padding: 14px; margin-bottom: 14px;
    min-height: 190px; background: var(--secondary-background-color);
}
.wonder-card h4 { margin: 0 0 4px; padding: 0; font-size: 1rem; }
.wonder-card .card-colour { color: var(--card-colour); font-weight: 700; }
.wonder-card .card-line { margin-top: 9px; font-size: .9rem; }
.wonder-card .card-id { margin-top: 12px; opacity: .6; font-size: .72rem; overflow-wrap: anywhere; }
</style>
"""
# Horizontal stage centres, expressed as percentages of board width.
# Add calibrated values here for each Wonder side.
STAGE_CENTRES = {
    # Three stages
    "Alexandria_A": [19, 50.5, 80],
    "Alexandria_B": [19, 50.5, 80],

    "Babylon_A": [19, 50.5, 80],
    "Babylon_B": [55, 86.5],          # Two stages

    "Ephesos_A": [19, 50.5, 80],
    "Ephesos_B": [19, 50.5, 80],

    "Gizah_A": [19, 50.5, 80],
    "Gizah_B": [25, 45, 65, 85],   # Four stages

    "Halikarnassos_A": [19, 50.5, 80],
    # Right values 
    "Halikarnassos_B": [19, 50.5, 80],

    "Olympia_A": [19, 50.5, 80],
    "Olympia_B": [19, 50.5, 80],

    "Rhodos_A": [19, 50.5, 80],
    "Rhodos_B": [19, 50.5],          # Two stages
}


def image_uri(path):
    mime = mimetypes.guess_type(str(path))[0] or "image/png"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def render_wonder_board(player, board_image):
    wonder = player["wonder"]
    stage_count = len(wonder["stages"])

    positions = STAGE_CENTRES.get(
        wonder["name"],
        [
            (index + 0.5) * 100 / stage_count
            for index in range(stage_count)
        ],
    )

    buried_html = ""

    for index, card in enumerate(player["buried_cards"]):
        card_image = image_for(
            "cards",
            card.get("definition_id", ""),
        )

        if card_image is not None:
            background = (
                f"url('{image_uri(card_image)}') "
                "center / contain no-repeat #fff"
            )
        else:
            background = "#254263"

        buried_html += (
            '<div class="buried-card" '
            f'title="{escape(card["name"])}" '
            f'style="left:{positions[index]}%;'
            f'background:{background};">'
            '</div>'
        )


    css = """
    <style>
    .wonder-stack {
        position: relative;
        padding-bottom: 11%;
        isolation: isolate;
    }

    .wonder-stack .board-image {
        display: block;
        width: 100%;
        position: relative;
        z-index: 2;
    }

    .wonder-stack .buried-card {
        position: absolute;
        bottom: 0;
        width: 16%;
        aspect-ratio: 230 / 170;
        transform: translateX(-50%);
        border: 1px solid #cbd5e1;
        border-radius: 6px;
        z-index: 1;
    }
    </style>
    """

    html = (
        '<div class="wonder-stack">'
        f'{buried_html}'
        f'<img class="board-image" '
        f'src="{image_uri(board_image)}" '
        f'alt="{escape(wonder["name"])}">'
        '</div>'
    )

    st.markdown(css + html, unsafe_allow_html=True)
    
def image_for(category, identifier): 
    relative_path = IMAGE_MAP.get(category, {}).get(identifier)

    if not relative_path: 
        return None 

    path = ASSET_DIR / relative_path 

    if path.is_file(): 
        return path
    if not path.suffix: 
        for candidate in sorted(path.parent.glob(f"{path.name}.*")): 
            if (
                candidate.is_file()
                and candidate.stem == path.name
                and candidate.suffix.lower()
                in {".png", ".jpg", ".jpeg", ".webp"}
            ): 
                return candidate 

    return None 

def format_resources(resources):
    return ", ".join(f"{name.capitalize()} x{amount}" for name, amount in resources.items())


def format_cost(cost):
    parts = []
    if cost.get("coins", 0):
        parts.append(f"{cost['coins']} coins")
    if cost.get("resources"):
        parts.append(format_resources(cost["resources"]))
    return "; ".join(parts) or "Free"


def format_effects(effects):
    parts = []
    if "points" in effects:
        parts.append(f"{effects['points']} victory points")
    if "coins" in effects:
        parts.append(f"Gain {effects['coins']} coins")
    if "shields" in effects:
        parts.append(f"{effects['shields']} shields")
    if "production" in effects:
        production = effects["production"]
        prefix = "Produce: " if production["type"] == "fixed" else "Choose one: "
        parts.append(prefix + format_resources(production["resources"]))
    if "science" in effects:
        science = effects["science"]
        prefix = "Science: " if science["type"] == "fixed" else "Choose a science symbol: "
        parts.append(prefix + format_resources(science["symbols"]))
    parts.extend(SPECIAL_LABELS.get(tag, tag.replace("_", " "))
                 for tag in effects.get("special", []))
    return "; ".join(parts) or "No direct effect"

def render_military_tokens(player):

    tokens_by_age = player.get("military_tokens")

    if tokens_by_age is None:
        st.caption("Generate a new replay to record tokens.")
        return

    tokens = [
        value
        for age in ("I", "II", "III")
        for value in tokens_by_age[age]
    ]

    icons = []

    for value in tokens:
        image = image_for("military_tokens", str(value))

        if image is not None:
            icons.append(
                f'<img src="{image_uri(image)}" '
                f'title="{value:+d} VP" '
                f'alt="{value:+d} VP" '
                'style="width:32px;height:32px;'
                'object-fit:contain;flex-shrink:0;">'
            )
        else:
            icons.append(
                f'<span style="flex-shrink:0;">'
                f'{value:+d}</span>'
            )

    st.markdown(
        '<div style="font-weight:700;margin-bottom:7px;">'
        'Military tokens'
        '</div>'
        '<div style="display:flex;'
        'align-items:flex-start;gap:4px;'
        'flex-wrap:nowrap;height:52px;'
        'overflow-x:auto;overflow-y:hidden;">'
        + "".join(icons)
        + '</div>',
        unsafe_allow_html=True,
    )

def render_card(card):
    image = image_for("cards", card.get("definition_id", ""))
    if image is not None: 
        st.image(str(image), width="stretch")
        return 
    
    colour = card["colour"]
    colour_hex = CARD_COLOURS.get(colour, "#64748b")
    st.markdown(
        f'<div class="wonder-card" style="--card-colour:{colour_hex}">'
        f'<h4>{escape(card["name"])}</h4>'
        f'<div class="card-colour">{escape(colour.capitalize())}</div>'
        f'<div class="card-line"><strong>Cost:</strong> {escape(format_cost(card["cost"]))}</div>'
        f'<div class="card-line">{escape(format_effects(card["effects"]))}</div>'
        f'<div class="card-id">{escape(card.get("id", ""))}</div>'
        '</div>',
        unsafe_allow_html=True,
    )


def render_player(player, actions=None):
    wonder = player["wonder"]
    board_image = image_for("wonders", wonder["name"])

    with st.container(border=True):
        st.subheader(f"Player {player['id']}")

        player_actions = [
            entry
            for entry in (actions or [])
            if entry["player_id"] == player["id"]
        ]

        descriptions = [
            entry.get(
                "description",
                str(entry.get("action", {})),
            )
            for entry in player_actions
        ]

        action_html = "<br>".join(
            escape(description).replace("\n", "<br>")
            for description in descriptions
        )

        st.markdown(
            '<div style="'
            'height: 4.5em;'
            'line-height: 1.5em;'
            'overflow-y: auto;'
            'overflow-wrap: anywhere;'
            '">'
            f'{action_html or "&nbsp;"}'
            '</div>',
            unsafe_allow_html=True,
        )
        # Player hand.
        hand = player["hand"]

        with st.container(height=75, border=False):
            hand_columns = st.columns(7)

            for column, card in zip(hand_columns, hand):
                with column:
                    render_card(card)

        # Wonder-board image.
    if board_image is not None:
        render_wonder_board(player, board_image)

        # Player statistics.
        coins, military = st.columns(2)

        coins.metric("Coins", player["coins"])

        with military:
            render_military_tokens(player)

        # Constructed cards remain visible, grouped by colour.
        st.markdown(
            f"**Constructed cards: {len(player['built'])}**"
        )

        colour_columns = st.columns(len(CARD_COLOURS))

        for colour, column in zip(CARD_COLOURS, colour_columns):
            with column:
                built = [
                    card
                    for card in player["built"]
                    if card["colour"] == colour
                ]

                with st.container(gap=None, border=False):
                    for card in built:
                        card_image = image_for(
                            "cards",
                            card.get("definition_id", ""),
                        )

                        if card_image is not None:
                            st.image(
                                str(card_image),
                                width="stretch",
                            )
                        else:
                            render_card(card)

def setup_form(definitions):
    with st.sidebar:
        st.header("Game setup")
        with st.form("position_setup"):
            seed = st.number_input("Random seed", min_value=0, max_value=2**32 - 1,
                                   value=42, step=1, key="setup_seed")
            names = list(definitions)
            selection = []
            for player_ID, (default_city, default_side) in enumerate(DEFAULT_WONDERS):
                city = st.selectbox(f"Player {player_ID} city", names,
                                    index=names.index(default_city), key=f"city_{player_ID}")
                side = st.selectbox(f"Player {player_ID} side", ("A", "B"),
                                    index=("A", "B").index(default_side), key=f"side_{player_ID}")
                selection.append((city, side))
            submitted = st.form_submit_button("Create position", type="primary")
        st.caption("Choose three different cities. Use the same seed and Wonders to reproduce a setup.")
    return selection, int(seed), submitted


def show_initial_position():
    # Replay browsing uses only the saved JSON; this mode uses the live engine.
    from game_env.data import load_wonders
    from game_env.game import create_game
    from game_env.recording import capture_snapshot

    selection, seed, submitted = setup_form(load_wonders())
    if submitted or "position_game" not in st.session_state:
        if len({city for city, side in selection}) != 3:
            st.sidebar.error("Choose three different cities.")
            if "position_game" not in st.session_state:
                st.stop()
        else:
            # Create only on first load or explicit submission, never on a hand-view change.
            st.session_state["position_game"] = create_game(
                3, seed=seed, wonder_selection=selection
            )
            st.session_state["position_seed"] = seed

    state = st.session_state["position_game"]
    st.caption(f"Setup seed: {st.session_state['position_seed']}")
    render_position(capture_snapshot(state, "Initial position"))


def load_replay(path):
    """Read the schema written by the recorder from step 2."""
    with Path(path).open(encoding="utf-8") as file:
        replay = json.load(file)
    if not isinstance(replay, dict) or replay.get("schema_version") != 1:
        raise ValueError("Expected a replay with schema_version 1.")
    frames = replay.get("frames")
    if not isinstance(frames, list) or not frames:
        raise ValueError("The replay must contain a non-empty frames list.")
    required = {"age", "round_number", "phase", "game_over", "players"}
    for index, frame in enumerate(frames):
        if not isinstance(frame, dict) or not required.issubset(frame):
            raise ValueError(f"Position {index + 1} is missing required snapshot fields.")
        if not isinstance(frame["players"], list) or not frame["players"]:
            raise ValueError(f"Position {index + 1} has no player boards.")
    return replay


def move_frame(step):
    frames = st.session_state["replay_data"]["frames"]
    last_index = len(frames) - 1
    current = st.session_state["replay_index"]

    # A forward click on the completed final frame reveals scores.
    if (
        step > 0
        and current == last_index
        and frames[current]["game_over"]
    ):
        st.session_state["replay_show_scores"] = True
        return

    st.session_state["replay_index"] = max(
        0, min(current + step, last_index)
    )

    # Hide scores when navigating to another frame.
    st.session_state["replay_show_scores"] = False

def render_score_table(position):
    snapshot_state = SimpleNamespace(
        players=position["players"],
        num_players=len(position["players"]),
    )

    rows = []

    for player_ID, player in enumerate(position["players"]):
        breakdown, total = score(snapshot_state, player_ID)

        rows.append({
            "Player": f"Player {player['id']}",
            "Military": breakdown["red"],
            "Coins": breakdown["coin"],
            "Wonder": breakdown["wonder"],
            "Blue": breakdown["blue"],
            "Yellow": breakdown["yellow"],
            "Purple": breakdown["purple"],
            "Science": breakdown["green"],
            "Total": total,
        })

    st.subheader("Game scores")
    st.dataframe(rows, hide_index=True, width="stretch")

def show_replay():
    replay_path = select_replay(REPLAY_PATH.parent) 
    with st.sidebar:
        st.header("Recorded game")
        st.caption(f"File:{replay_path.relative_to(REPLAY_PATH.parent)}")
        reload_requested = st.button("Load / reload replay", key="load_replay")

    if reload_requested or "replay_data" not in st.session_state:
        try:
            replay = load_replay(replay_path)
        except (OSError, ValueError) as error:
            st.error(f"Could not load the replay: {error}")
            st.info("Run your recording-enabled random-game script, then click Load / reload replay.")
            return
        st.session_state["replay_data"] = replay
        st.session_state["replay_index"] = 0
        st.session_state["replay_show_scores"] = False

    replay = st.session_state["replay_data"]
    frames = replay["frames"]
    index = st.session_state["replay_index"]
    st.sidebar.caption(f"{len(frames)} saved positions | Seed: {replay.get('seed', 'unspecified')}")

    last_frame = index == len(frames) - 1
    finished = last_frame and frames[index]["game_over"]
    show_scores = st.session_state.get("replay_show_scores", False)

    previous, progress, following = st.columns([1, 2, 1])

    previous.button(
        "Previous",
        key="previous_frame",
        on_click=move_frame,
        args=(-1,),
        disabled=index == 0,
    )

    progress.markdown(
        f"**Position {index + 1} of {len(frames)}**"
    )

    following.button(
        "Game scores" if finished else "Next",
        key="next_frame",
        on_click=move_frame,
        args=(1,),
        disabled=last_frame and (not finished or show_scores),
    )

    render_position(frames[index])

    if finished and show_scores:
        st.divider()
        render_score_table(frames[index])


def render_position(position):
    """Draw a snapshot dictionary in either viewing mode."""
    st.markdown(
        f"**Age {position['age']} | Round {position['round_number']} | "
        f"Phase: {position['phase']}**"
    )
    st.caption(position.get("label", "Recorded position"))
    pending = position.get("pending_wonder_choice")

    if pending:
        ability = SPECIAL_LABELS.get(
            pending["type"],
            pending["type"].replace("_", " "),
        )

        message = (
            f"Waiting for Player {pending['player_id']}: "
            f"{ability}"
        )

    elif position["game_over"]:
        message = "Game finished. No actions pending."

    else:
        message = "No actions pending"

    st.info(message)

    players = position["players"]
    actions = position.get("actions", [])

    for start in range(0, len(players), 3):
        player_columns = st.columns(3)

        for column, player in zip(
            player_columns,
            players[start:start + 3],
        ):
            with column:
                render_player(player, actions)



def main():
    st.set_page_config(page_title="7 Wonders - Position viewer", layout="wide")
    st.markdown(CARD_STYLE, unsafe_allow_html=True)
    st.title("7 Wonders")
    mode = st.sidebar.radio("View", ("Initial position", "Replay"), key="viewer_mode")
    if mode == "Replay":
        show_replay()
    else:
        show_initial_position()


if __name__ == "__main__":
    main()
