"""Entities shared by the state, planner, and game controller."""

AGES = ("I", "II", "III") 
COLOURS = ("brown", "grey", "yellow", "blue", "green", "red", "purple")
COMMON_RESOURCES = ("wood", "stone", "ore", "clay")
RARE_RESOURCES = ("glass", "papyrus", "cloth")
RESOURCES = COMMON_RESOURCES + RARE_RESOURCES
SCIENCE_SYMBOLS = ("gear", "mason", "script")

NORMAL = "normal"
RESOLVING = "resolving"
DISCARD_BUILD = "discard_build"
LAST_CARD = "last_card"
GAME_OVER = "game_over"


def free_payment():
    """Return a new payment dictionary, never a shared mutable template."""
    return {"bank": 0, "left": 0, "right": 0}
