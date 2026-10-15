from types import SimpleNamespace
from actions import get_C_resources


def test_get_C_resources():
    def production_card(kind, resources):
        return {
            "effects": {
                "production": {"type": kind, "resources": resources}
            }
        }

    built = [
        production_card("fixed", {"wood": 1}),
        production_card("fixed", {"wood": 2, "stone": 1}),
        production_card("choose_public", {"wood": 1, "stone": 1}),
        production_card("choose_private", {"glass": 1, "papyrus": 1}),
        {"effects": {"points": 3}}
    ]

    state = SimpleNamespace(players=[{"built": built}])

    result = get_C_resources(state, 0)

    assert result == {
        "fixed": {"wood": 3, "stone": 1},
        "choices": [
            {"wood": 1, "stone": 1},
            {"glass": 1, "papyrus": 1}
        ]
    }