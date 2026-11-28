# TODO: 
# 1. Display game position
# 2. Game history record 
# 3. Replay controls 
# 4. Automatic playback
# 5. Card & wonder styling 

import streamlit as st 
from html import escape 

from game_env.data import load_wonders
from game_env.game import create_game 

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


def format_resources(resources): 
    return ", ".join(f"{name.capitalize()} x{amount}" for name, amount in resources.items())

def format_cost(cost): 
    parts = []
    if cost.get("coins", 0): 
        parts.append(f"{cost['coins']} coins")
    if cost.get("resoures"): 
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

def render_card(card):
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

def render_player(player):
    wonder = player["wonder"]
    with st.container(border=True):
        st.subheader(f"Player {player['id']}")
        st.markdown(f"**{wonder['name']}**")
        st.caption("Starting production: " + format_resources(wonder["starting_production"]))
        coins, shields, cards = st.columns(3)
        coins.metric("Coins", player["coins"])
        shields.metric("Shields", player["shields"])
        cards.metric("Hand", len(player["hand"]))

        completed = player["completed_stages"]
        stages = wonder["stages"]
        with st.expander(f"Wonder stages: {completed}/{len(stages)}", expanded=True):
            for number, stage in enumerate(stages, 1):
                status = "Completed" if number <= completed else "Not built"
                st.markdown(f"**Stage {number} - {status}**")
                st.caption("Cost: " + format_cost(stage["cost"]))
                st.write(format_effects(stage["effects"]))

        st.markdown(f"**Constructed cards: {len(player['built'])}**")
        if not player["built"]:
            st.caption("No cards constructed yet.")
        for colour in CARD_COLOURS:
            # Group for display without changing the engine's built-card list.
            built = [card for card in player["built"] if card["colour"] == colour]
            if built:
                with st.expander(f"{colour.capitalize()}: {len(built)}"):
                    for card in built:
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

def main():
    st.set_page_config(page_title="7 Wonders - Position viewer", layout="wide")
    st.markdown(CARD_STYLE, unsafe_allow_html=True)
    st.title("7 Wonders")
    st.caption("Game position viewer")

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
    st.markdown(
        f"**Age {state.age} | Round {state.round_number} | "
        f"Phase: {state.phase} | Seed: {st.session_state['position_seed']}**"
    )
    for column, player in zip(st.columns(3), state.players):
        with column:
            render_player(player)

    st.divider()
    st.subheader("Player hand")
    player_ID = st.selectbox("Inspect hand", range(state.num_players),
                             format_func=lambda pid: f"Player {pid}", key="view_player")
    st.caption("Spectator view: you can inspect any player's hand.")
    hand = state.players[player_ID]["hand"]
    if not hand:
        st.info("This hand is empty.")
    for start in range(0, len(hand), 4):
        for column, card in zip(st.columns(4), hand[start:start + 4]):
            with column:
                render_card(card)


if __name__ == "__main__":
    main()