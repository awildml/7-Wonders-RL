"""Three-player diagnostic fixture for actions.py, planning.py and special_effects.py.

Place this file beside those modules and run:
    python test_player_options.py

It prints Player 0's options, runs unittest checks, and writes player_options.html.
Every simulated action starts from a fresh copy. No cards.json or GameState setup
is needed: SimpleNamespace exposes the same attributes used by these functions.
The artificial cards exercise rules; they are not official card definitions.
"""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import argparse
import html
import json
import sys
import unittest

import actions
import planning
import special_effects


ZERO = {"bank": 0, "left": 0, "right": 0}


def make_card(card_id, name, colour="blue", coins=0, resources=None,
              effects=None, chains_to=None):
    return {
        "id": card_id,
        "name": name,
        "colour": colour,
        "cost": {"coins": coins, "resources": dict(resources or {})},
        "effects": deepcopy(effects or {}),
        "chains_to": list(chains_to or []),
    }


def producer(card_id, name, colour, resources, kind="fixed"):
    return make_card(card_id, name, colour, effects={
        "production": {"type": kind, "resources": dict(resources)}
    })


def make_example_state():
    """Player 0: four coins, wood + stone, one ore-or-clay private producer."""
    hand = [
        make_card("h_free", "Free Monument", effects={"points": 3}),
        make_card("h_coins", "Unbuilt Trading Post", "yellow", coins=2,
                  effects={"special": ["R_discount_common"]}),
        make_card("h_chain", "Chained Hall", resources={"ore": 9}),
        make_card("h_duplicate", "Old Hall"),
        make_card("h_timber", "Timber Hall", resources={"wood": 3}),
        make_card("h_glass", "Glass Library",
                  resources={"stone": 1, "glass": 1}),
        make_card("h_impossible", "Grand Palace",
                  resources={"ore": 9, "stone": 9}),
    ]

    own_built = [
        producer("own_stone", "Stone Works", "brown", {"stone": 1}),
        producer("own_choice", "Private Choice", "yellow",
                 {"ore": 1, "clay": 1}, "choose_private"),
        make_card("own_left_discount", "Built West Post", "yellow",
                  effects={"special": ["L_discount_common"]}),
        make_card("own_rare_discount", "Built Marketplace", "yellow",
                  effects={"special": ["LR_discount_rare"]}),
        make_card("own_chain", "Old Hall", chains_to=["Chained Hall"]),
    ]

    right_built = [
        producer("right_wood", "Right Sawmill", "brown", {"wood": 2}),
        producer("right_glass", "Right Glassworks", "grey", {"glass": 1}),
        producer("right_choice", "Right Choice", "brown",
                 {"ore": 1, "clay": 1}, "choose_public"),
        # This must not be included in tradable production.
        producer("right_private", "Right Private Papyrus", "yellow",
                 {"papyrus": 1}),
    ]
    left_built = [
        producer("left_wood", "Left Sawmill", "brown", {"wood": 2}),
        producer("left_glass", "Left Glassworks", "grey", {"glass": 1}),
        producer("left_ore", "Left Foundry", "brown", {"ore": 1}),
    ]

    def opponent_hand(player_id):
        return [
            make_card(f"p{player_id}_h{i}", f"Example P{player_id} Card {i}")
            for i in range(1, 8)
        ]

    own_wonder = {
        "name": "Test Wonder",
        "starting_production": {"wood": 1},
        "stages": [
            {"stage": 1, "cost": {"coins": 0, "resources": {"stone": 2}},
             "effects": {"points": 3}},
            {"stage": 2, "cost": {"coins": 0, "resources": {"ore": 1}},
             "effects": {"coins": 4}},
        ],
    }

    def player(player_id, name, start, built, player_hand, wonder=None):
        return {
            "id": player_id,
            "name": name,
            "coins": 4 if player_id == 0 else 2,
            "wonder": deepcopy(wonder or {
                "name": f"Test P{player_id} Wonder",
                "starting_production": start,
                "stages": [],
            }),
            "completed_stages": 0,
            "buried_cards": [],
            "built": built,
            "hand": player_hand,
        }

    return SimpleNamespace(
        age="II", round_number=1, discard_pile=[],
        players=[
            player(0, "You", {"wood": 1}, own_built, hand, own_wonder),
            player(1, "Right neighbour", {"ore": 1},
                   right_built, opponent_hand(1)),
            player(2, "Left neighbour", {"stone": 1},
                   left_built, opponent_hand(2)),
        ],
    )


def coins(state):
    return [player["coins"] for player in state.players]


def card_count(state):
    return len(state.discard_pile) + sum(
        len(p["hand"]) + len(p["built"]) + len(p["buried_cards"])
        for p in state.players
    )


def payment_set(plans):
    return {(p["bank"], p["left"], p["right"]) for p in plans}


class PlanningTests(unittest.TestCase):
    def setUp(self):
        self.state = make_example_state()

    def test_neighbours_wrap_at_both_ends(self):
        self.assertEqual(planning.get_RL_player_IDs(self.state, 0), (1, 2))
        self.assertEqual(planning.get_RL_player_IDs(self.state, 2), (0, 1))

    def test_own_fixed_and_choice_production(self):
        self.assertEqual(planning.get_player_resources(self.state, 0), {
            "fixed": {"wood": 1, "stone": 1},
            "choices": [{"ore": 1, "clay": 1}],
        })

    def test_choice_producer_gives_one_alternative(self):
        resource_options = list(planning.production_options(
            planning.get_player_resources(self.state, 0)
        ))
        self.assertEqual(len(resource_options), 2)
        self.assertTrue(all(
            option.get("ore", 0) + option.get("clay", 0) == 1
            for option in resource_options
        ))

    def test_neighbour_private_production_is_not_for_sale(self):
        right, left = planning.get_RL_resources(self.state, 0)
        self.assertNotIn("papyrus", right["fixed"])
        self.assertEqual(right["choices"], [{"ore": 1, "clay": 1}])
        self.assertEqual(left["fixed"]["stone"], 1)

    def test_completed_wonder_production_is_owner_only(self):
        stage = self.state.players[0]["wonder"]["stages"][0]
        stage["effects"] = {"production": {
            "type": "fixed", "resources": {"papyrus": 1}
        }}
        self.state.players[0]["completed_stages"] = 1
        self.assertEqual(
            planning.get_player_resources(self.state, 0)["fixed"]["papyrus"], 1
        )
        self.assertNotIn("papyrus", planning.get_player_resources(
            self.state, 0, trade_only=True
        )["fixed"])

    def test_free_card(self):
        self.assertEqual(
            planning.get_card_build_plans(self.state, 0, "h_free"), [ZERO]
        )

    def test_coin_cost_goes_to_bank(self):
        self.assertEqual(
            planning.get_card_build_plans(self.state, 0, "h_coins"),
            [{"bank": 2, "left": 0, "right": 0}]
        )

    def test_chain_bypasses_unavailable_resources(self):
        self.assertEqual(
            planning.get_card_build_plans(self.state, 0, "h_chain"), [ZERO]
        )

    def test_duplicate_building_is_rejected(self):
        self.assertEqual(
            planning.get_card_build_plans(self.state, 0, "h_duplicate"), []
        )

    def test_all_affordable_timber_payments(self):
        self.assertEqual(payment_set(planning.get_card_build_plans(
            self.state, 0, "h_timber"
        )), {(0, 2, 0), (0, 1, 2), (0, 0, 4)})

    def test_rare_discount_applies_to_both_neighbours(self):
        self.assertEqual(payment_set(planning.get_card_build_plans(
            self.state, 0, "h_glass"
        )), {(0, 1, 0), (0, 0, 1)})

    def test_unavailable_resources_give_no_plan(self):
        self.assertEqual(
            planning.get_card_build_plans(self.state, 0, "h_impossible"), []
        )

    def test_low_coins_remove_expensive_payment_options(self):
        self.state.players[0]["coins"] = 2
        self.assertEqual(payment_set(planning.get_card_build_plans(
            self.state, 0, "h_timber"
        )), {(0, 2, 0)})

    def test_one_own_choice_cannot_supply_two_resources(self):
        self.state.players[0]["coins"] = 0
        card = make_card("choice_test", "Choice Demand",
                         resources={"ore": 1, "clay": 1})
        self.state.players[0]["hand"].append(card)
        self.assertEqual(
            planning.get_card_build_plans(self.state, 0, "choice_test"), []
        )

    def test_missing_card_has_no_card_or_wonder_plan(self):
        self.assertEqual(
            planning.get_card_build_plans(self.state, 0, "missing"), []
        )
        self.assertEqual(
            planning.get_wonder_build_plans(self.state, 0, "missing"), []
        )

    def test_wonder_cost_is_same_for_every_hand_card(self):
        for card in self.state.players[0]["hand"]:
            self.assertEqual(
                planning.get_wonder_build_plans(self.state, 0, card["id"]),
                [{"bank": 0, "left": 1, "right": 0}]
            )

    def test_completed_wonder_has_no_more_plans(self):
        player = self.state.players[0]
        player["completed_stages"] = len(player["wonder"]["stages"])
        player["buried_cards"] = [
            make_card(f"previous_buried_{i}", "Previous Burial")
            for i in range(player["completed_stages"])
        ]
        self.assertEqual(
            planning.get_wonder_build_plans(self.state, 0, "h_free"), []
        )

    def test_planning_preserves_entire_state(self):
        before = deepcopy(vars(self.state))
        for card in self.state.players[0]["hand"]:
            planning.get_card_build_plans(self.state, 0, card["id"])
            planning.get_wonder_build_plans(self.state, 0, card["id"])
        self.assertEqual(vars(self.state), before)

    def test_no_discounts_return_empty_price_overrides(self):
        self.assertEqual(
            special_effects.trade_discounts([]), {"L": {}, "R": {}}
        )

    def test_common_discount_does_not_change_other_side(self):
        prices = special_effects.trade_discounts(["L_discount_common"])
        self.assertEqual(prices["L"].get("wood", 2), 1)
        self.assertEqual(prices["R"].get("wood", 2), 2)
        self.assertEqual(prices["L"].get("glass", 2), 2)

    def test_multiple_discounts_combine(self):
        prices = special_effects.trade_discounts(
            ["L_discount_common", "R_discount_common", "LR_discount_rare"]
        )
        self.assertEqual(len(prices["L"]), 7)
        self.assertEqual(len(prices["R"]), 7)
        self.assertTrue(all(value == 1 for value in prices["L"].values()))

    def test_hand_card_does_not_grant_trade_discount(self):
        prices = planning.get_player_trade_prices(self.state, 0)
        self.assertEqual(prices["L"].get("wood", 2), 1)
        self.assertEqual(prices["R"].get("wood", 2), 2)

    def test_special_effect_identifiers_are_separate(self):
        expected = {"LR_3VP_purple", "C_3coin_wonder"}
        self.assertTrue(
            expected.issubset(special_effects.special_effects),
            "Missing comma joins LR_3VP_purple and C_3coin_wonder"
        )


class MechanicsTests(unittest.TestCase):
    """These functions receive validated choices; they do not replan."""
    def setUp(self):
        self.state = make_example_state()

    def test_discard_gives_three_coins_and_moves_card(self):
        total = card_count(self.state)
        self.assertTrue(actions.discard_card(self.state, 0, "h_free"))
        self.assertEqual(coins(self.state), [7, 2, 2])
        self.assertEqual(self.state.discard_pile[0]["id"], "h_free")
        self.assertEqual(len(self.state.players[0]["hand"]), 6)
        self.assertEqual(card_count(self.state), total)

    def test_discard_missing_card_is_unchanged(self):
        before = deepcopy(vars(self.state))
        self.assertFalse(actions.discard_card(self.state, 0, "missing"))
        self.assertEqual(vars(self.state), before)

    def test_construct_free_card_moves_it(self):
        total = card_count(self.state)
        self.assertTrue(actions.construct_card(self.state, 0, "h_free", ZERO))
        self.assertEqual(self.state.players[0]["built"][-1]["id"], "h_free")
        self.assertEqual(coins(self.state), [4, 2, 2])
        self.assertEqual(card_count(self.state), total)

    def test_validated_timber_plan_pays_correct_neighbours(self):
        payment = {"bank": 0, "left": 1, "right": 2}
        self.assertIn(payment, planning.get_card_build_plans(
            self.state, 0, "h_timber"
        ))
        actions.construct_card(self.state, 0, "h_timber", payment)
        self.assertEqual(coins(self.state), [1, 4, 3])
        self.assertEqual(self.state.players[0]["built"][-1]["id"], "h_timber")

    def test_coin_card_pays_bank_and_activates_ongoing_discount(self):
        payment = {"bank": 2, "left": 0, "right": 0}
        self.assertIn(payment, planning.get_card_build_plans(
            self.state, 0, "h_coins"
        ))
        actions.construct_card(self.state, 0, "h_coins", payment)
        self.assertEqual(coins(self.state), [2, 2, 2])
        prices = planning.get_player_trade_prices(self.state, 0)
        self.assertEqual(prices["R"].get("wood", 2), 1)

    def test_wonder_uses_stage_cost_and_buries_expensive_card(self):
        total = card_count(self.state)
        payment = {"bank": 0, "left": 1, "right": 0}
        self.assertIn(payment, planning.get_wonder_build_plans(
            self.state, 0, "h_impossible"
        ))
        before_built = deepcopy(self.state.players[0]["built"])
        actions.construct_wonder(self.state, 0, "h_impossible", payment)
        self.assertEqual(coins(self.state), [3, 2, 3])
        self.assertEqual(self.state.players[0]["completed_stages"], 1)
        self.assertEqual(
            self.state.players[0]["buried_cards"][0]["id"], "h_impossible"
        )
        self.assertEqual(self.state.players[0]["built"], before_built)
        self.assertEqual(card_count(self.state), total)

    def test_missing_card_construction_does_not_partially_pay(self):
        before = deepcopy(vars(self.state))
        for action in (actions.construct_card, actions.construct_wonder):
            with self.assertRaises(ValueError):
                action(self.state, 0, "missing",
                       {"bank": 0, "left": 1, "right": 0})
            self.assertEqual(vars(self.state), before)

    def test_simulation_copy_does_not_change_original(self):
        before = deepcopy(vars(self.state))
        simulated = deepcopy(self.state)
        actions.construct_card(simulated, 0, "h_free", ZERO)
        self.assertEqual(vars(self.state), before)
        self.assertNotEqual(vars(simulated), before)


class RecordingResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.rows = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.rows.append({"name": test._testMethodName, "status": "PASS"})

    def addFailure(self, test, error):
        super().addFailure(test, error)
        self.rows.append({
            "name": test._testMethodName, "status": "FAIL",
            "message": self._exc_info_to_string(error, test)
        })

    def addError(self, test, error):
        super().addError(test, error)
        self.rows.append({
            "name": test._testMethodName, "status": "ERROR",
            "message": self._exc_info_to_string(error, test)
        })


def capture_query(function, *args):
    try:
        return {"value": function(*args), "error": None}
    except Exception as error:
        return {"value": None, "error": f"{type(error).__name__}: {error}"}


def simulate(state, card_id, kind, payment=None):
    copied = deepcopy(state)
    if kind == "build":
        actions.construct_card(copied, 0, card_id, deepcopy(payment))
    elif kind == "wonder":
        actions.construct_wonder(copied, 0, card_id, deepcopy(payment))
    else:
        actions.discard_card(copied, 0, card_id)
    owner = copied.players[0]
    return {
        "coins": coins(copied),
        "hand_count": len(owner["hand"]),
        "built_count": len(owner["built"]),
        "buried_count": len(owner["buried_cards"]),
        "completed_stages": owner["completed_stages"],
    }


def inspect_options(state):
    """Diagnostic queries, not a replacement for a production legal-action API."""
    rows = []
    for card in state.players[0]["hand"]:
        row = {"card": deepcopy(card)}
        for label, function in (
            ("build", planning.get_card_build_plans),
            ("wonder", planning.get_wonder_build_plans)
        ):
            outcome = capture_query(function, state, 0, card["id"])
            row[label] = {
                "error": outcome["error"],
                "options": [],
            }
            for payment in outcome["value"] or []:
                row[label]["options"].append({
                    "payment": payment,
                    "after": simulate(state, card["id"], label, payment)
                })
        row["discard"] = simulate(state, card["id"], "discard")
        rows.append(row)
    return rows


def resource_text(resource_map):
    return ", ".join(f"{name} x{amount}"
                     for name, amount in resource_map.items()) or "none"


def plan_text(section):
    if section["error"]:
        return section["error"]
    if not section["options"]:
        return "unavailable"
    return " | ".join(
        f'{p["payment"]["bank"]}/{p["payment"]["left"]}/{p["payment"]["right"]}'
        for p in section["options"]
    )


def print_options(state, rows):
    print("\nPLAYER 0 OPTIONS -- each row starts from the same state")
    print("Coins: P0=4, P1/right=2, P2/left=2")
    print("Payments are Bank/Left(P2)/Right(P1).")
    print("Own production: wood x1, stone x1, plus ONE of ore/clay.")
    print("Timber cost: wood x3. Neighbours each sell wood x2.")
    print("Prices: left common=1, right common=2, rare goods either side=1.")
    print("Next wonder stage: stone x2; own stone x1 + buy left stone x1.\n")
    for row in rows:
        card = row["card"]
        print(f'{card["name"]} [{card["id"]}]')
        print("  Build:  " + plan_text(row["build"]))
        print("  Wonder: " + plan_text(row["wonder"]))
        print("  Discard: +3 coins; P0 ends with "
              + str(row["discard"]["coins"][0]))


def make_html(state, rows, result, run_label, baseline_summary=None):
    esc = lambda value: html.escape(str(value))
    panels = []
    for player_id in (2, 0, 1):
        player = state.players[player_id]
        own = planning.get_player_resources(state, player_id)
        public = planning.get_player_resources(state, player_id, trade_only=True)
        choices = " | ".join(
            " OR ".join(choice) for choice in own["choices"]
        ) or "none"
        panels.append(
            f'<article class="player"><p class="eyebrow">Player {player_id}</p>'
            f'<h3>{esc(player["name"])}</h3>'
            f'<strong>{player["coins"]} coins</strong>'
            f'<p>Own fixed: {esc(resource_text(own["fixed"]))}</p>'
            f'<p>Own choices: {esc(choices)}</p>'
            f'<p>For sale: {esc(resource_text(public["fixed"]))}</p>'
            f'<p class="muted">Built: {esc(", ".join(c["name"] for c in player["built"]))}</p>'
            '</article>'
        )

    def payment_table(section):
        if section["error"]:
            return f'<p class="error">{esc(section["error"])}</p>'
        if not section["options"]:
            return '<p class="muted">No construction plan available.</p>'
        body = []
        for option in section["options"]:
            p, after = option["payment"], option["after"]
            body.append(
                f'<tr><td>{p["bank"]}</td><td>{p["left"]}</td>'
                f'<td>{p["right"]}</td><td>{after["coins"][0]}</td>'
                f'<td>{after["coins"][1]}</td><td>{after["coins"][2]}</td></tr>'
            )
        return (
            '<table><thead><tr><th>Bank</th><th>To left P2</th>'
            '<th>To right P1</th><th>P0 after</th><th>P1 after</th>'
            '<th>P2 after</th></tr></thead><tbody>'
            + "".join(body) + '</tbody></table>'
        )

    cards = []
    for row in rows:
        card = row["card"]
        cost = (f'{card["cost"]["coins"]} coins'
                if card["cost"]["coins"]
                else resource_text(card["cost"]["resources"]))
        build = row["build"]
        status = ("ERROR" if build["error"] else
                  f'{len(build["options"])} build plan(s)' if build["options"]
                  else "Cannot build")
        cards.append(
            f'<details class="card {esc(card["colour"])}" open>'
            f'<summary><span>{esc(card["name"])}</span>'
            f'<span class="badge">{esc(status)}</span></summary>'
            f'<p class="muted">Printed cost: {esc(cost)} | ID: {esc(card["id"])}</p>'
            '<h4>Construct this card</h4>' + payment_table(build)
            + '<h4>Bury this card for the next wonder stage</h4>'
            + payment_table(row["wonder"])
            + f'<p>Sell instead: +3 coins; P0 has {row["discard"]["coins"][0]} coins afterward.</p>'
            + '</details>'
        )
    failures = len(result.failures)
    errors = len(result.errors)
    passed = result.testsRun - failures - errors
    test_rows = "".join(
        f'<tr><td class="{row["status"].lower()}">{esc(row["status"])}</td>'
        f'<td>{esc(row["name"].removeprefix("test_").replace("_", " "))}</td></tr>'
        for row in result.rows
    )
    failed_details = "".join(
        f'<details><summary>{esc(row["name"])}</summary>'
        f'<pre>{esc(row["message"])}</pre></details>'
        for row in result.rows if "message" in row
    )
    baseline_note = ""
    if baseline_summary:
        baseline_note = (
            '<p><strong>Original-upload run:</strong> '
            f'{baseline_summary["passed"]} passed, '
            f'{baseline_summary["failures"]} failed, '
            f'{baseline_summary["errors"]} errored. '
            'The demo copy fixes the discount dictionary and the missing comma. '
            'The uploaded files were not replaced.</p>'
        )
    style = """
    :root{color-scheme:light;font-family:system-ui,-apple-system,Segoe UI,sans-serif;color:#183042;background:#eef3f5}
    *{box-sizing:border-box}body{margin:0}main{max-width:1160px;margin:auto;padding:38px 24px 70px}
    h1{font-size:34px;margin:8px 0 14px;letter-spacing:-.8px}h2{margin-top:34px;font-size:23px}
    h3{margin:0 0 12px}h4{margin:20px 0 9px}p{line-height:1.55}
    .eyebrow{text-transform:uppercase;letter-spacing:1.5px;font-size:12px;color:#46717c;margin:0 0 8px}
    .muted{color:#526877;font-size:14px}.note{background:#fff6db;border-left:4px solid #bd8a25;padding:14px 18px}
    .players{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
    .player,.card,.tests{background:white;border:1px solid #d5e0e4;border-radius:12px;padding:20px;box-shadow:0 3px 12px #20384208}
    .player strong{color:#8b630a}.player p{margin-bottom:8px}.card{margin:15px 0;border-left:5px solid #4471a0}
    .card.yellow{border-left-color:#c79b24}summary{cursor:pointer;display:flex;justify-content:space-between;align-items:center;gap:16px;font-weight:650}
    .badge{border-radius:30px;background:#edf3f8;padding:5px 10px;font-size:12px;white-space:nowrap}
    table{width:100%;border-collapse:collapse;font-size:14px}th,td{text-align:left;padding:10px 9px;border-bottom:1px solid #e4ebee}
    th{background:#f2f6f8;font-size:12px}tbody tr:last-child td{border:0}.stats{display:flex;flex-wrap:wrap;gap:12px;margin:20px 0}
    .stat{background:white;border:1px solid #d5e0e4;border-radius:10px;padding:14px 22px}.stat b{display:block;font-size:25px}
    .pass{color:#087555}.fail,.error{color:#b32937}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f5f7f9;padding:15px;font-size:12px}
    code{background:#e7edf1;padding:2px 5px;border-radius:4px}footer{color:#526877;margin-top:28px;font-size:13px}
    @media(max-width:760px){main{padding:24px 12px}.players{grid-template-columns:1fr}h1{font-size:28px}table{font-size:12px}th,td{padding:8px 4px}summary{align-items:flex-start}}
    """
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>Three-player planning test</title><style>' + style
        + '</style></head><body><main>'
        '<p class="eyebrow">7 Wonders RL / Diagnostic fixture</p>'
        '<h1>What can Player 0 do?</h1>'
        f'<div class="note"><strong>{esc(run_label)}</strong>'
        + baseline_note
        + '<p>Artificial cards exercise the code. Every option is queried on the same state. '
        'Each displayed outcome is simulated on a fresh copy; this report does not resolve a simultaneous round.</p></div>'
        '<div class="stats">'
        f'<div class="stat"><b>{result.testsRun}</b>tests</div>'
        f'<div class="stat pass"><b>{passed}</b>passed</div>'
        f'<div class="stat fail"><b>{failures}</b>failed</div>'
        f'<div class="stat error"><b>{errors}</b>errors</div></div>'
        '<h2>Board and neighbour resources</h2><div class="players">'
        + "".join(panels) + '</div>'
        '<p>Player 0 has a left common-resource discount and a both-sides rare-resource discount. '
        'The trading post in the hand has no effect until built.</p>'
        '<h2>Seven cards, alternative actions</h2>'
        '<p>Next wonder stage costs two stone. Player 0 owns one stone and can buy the other '
        'from Player 2 for one coin. Bank payments leave the game; neighbour payments are transferred.</p>'
        + "".join(cards)
        + '<h2>Checks</h2><section class="tests"><table><tbody>'
        + test_rows + '</tbody></table>' + failed_details + '</section>'
        '<footer>Generated by test_player_options.py using the actual imported modules. '
        'No production get_legal_actions function is required.</footer>'
        '</main></body></html>'
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", default="player_options.html",
                        help="HTML report path")
    parser.add_argument("--json", dest="json_path",
                        help="Optional machine-readable result path")
    parser.add_argument("--label", default="Results from the imported project files")
    parser.add_argument("--baseline-summary",
                        help="Optional JSON summary from an earlier unmodified run")
    args = parser.parse_args()

    suite = unittest.TestSuite([
        unittest.defaultTestLoader.loadTestsFromTestCase(PlanningTests),
        unittest.defaultTestLoader.loadTestsFromTestCase(MechanicsTests),
    ])
    runner = unittest.TextTestRunner(
        stream=sys.stdout, verbosity=2, resultclass=RecordingResult
    )
    result = runner.run(suite)
    state = make_example_state()
    before = deepcopy(vars(state))
    rows = inspect_options(state)
    if vars(state) != before:
        raise AssertionError("Diagnostic reporting changed the original state")
    print_options(state, rows)

    summary = {
        "tests": result.testsRun,
        "passed": result.testsRun-len(result.failures)-len(result.errors),
        "failures": len(result.failures),
        "errors": len(result.errors),
    }
    baseline = None
    if args.baseline_summary:
        baseline = json.loads(Path(args.baseline_summary).read_text(
            encoding="utf-8"
        ))["summary"]
    output = Path(args.html).resolve()
    output.write_text(
        make_html(state, rows, result, args.label, baseline),
        encoding="utf-8"
    )
    if args.json_path:
        Path(args.json_path).write_text(json.dumps({
            "summary": summary,
            "tests": result.rows,
            "options": rows,
            "label": args.label,
        }, indent=2), encoding="utf-8")
    print("\nHTML report:", output)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())

