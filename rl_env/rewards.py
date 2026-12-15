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

        scale = float(configuration["margin_scale"])
        win_weight = float(configuration["win_weight"])
        margin_weight = float(configuration["margin_weight"])

        if scale <= 0 or win_weight <= 0 or margin_weight < 0:
            raise ValueError("Invalid reward weights or margin scale")

        gap = score_gap_below(final_score, opponent_scores)
        normalized_margin = min(gap / scale, 1.0)

        return (
            win_weight * float(win_credit)
            + margin_weight * normalized_margin
        )

    raise ValueError(f"Unsupported reward mode: {mode}")