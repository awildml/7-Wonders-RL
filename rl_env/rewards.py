from math import isfinite

SUPPORTED_REWARD_MODES = {"win", "win_margin"}


def score_gap_below(final_score, opponent_scores):
    opponents = tuple(opponent_scores)

    # Equal scores have no positive margin between them.
    if final_score in opponents:
        return 0.0

    lower_scores = [
        score
        for score in opponents
        if score < final_score
    ]

    if not lower_scores:
        return 0.0

    return float(final_score - max(lower_scores))

def score_gap_above(final_score, opponent_scores): 
    opponents = tuple(opponent_scores)

    if not opponents: 
        return 0.0 

    return float(max(
        0, 
        max(opponent_scores) - final_score
    ))

def calculate_terminal_reward(
    configuration,
    *,
    final_score,
    win_credit,
    opponent_scores=None,
):
    mode = configuration["mode"]

    if mode == "win":
        return float(win_credit)

    if mode == "win_margin":
        if opponent_scores is None:
            raise ValueError("win_margin requires opponent_scores")

        # Materialize once so both gap calculations also work with a generator.
        opponents = tuple(opponent_scores)

        win_weight = float(configuration.get("win_weight", 1.0))
        margin_weight = float(configuration.get("margin_weight", 0.05))
        margin_scale = float(configuration.get("margin_scale", 20.0))
        penalty_weight = float(configuration.get("penalty_weight", margin_weight))
        penalty_scale = float(configuration.get("penalty_scale", margin_scale))

        parameters = (
            win_weight, margin_weight, margin_scale,
            penalty_weight, penalty_scale,
        )
        if (
            not all(isfinite(value) for value in parameters)
            or win_weight <= 0
            or margin_weight < 0
            or penalty_weight < 0
            or margin_scale <= 0
            or penalty_scale <= 0
        ):
            raise ValueError(
                "Reward parameters must be finite; win_weight and both scales "
                "must be positive, and margin/penalty weights non-negative"
            )

        gap_below = score_gap_below(final_score, opponents)
        gap_above = score_gap_above(final_score, opponents)

        normalized_margin = min(gap_below / margin_scale, 1.0)
        normalized_penalty = min(gap_above / penalty_scale, 1.0)

        return (
            win_weight * float(win_credit)
            + margin_weight * normalized_margin
            - penalty_weight * normalized_penalty
        )

    raise ValueError(f"Unsupported reward mode: {mode}")
