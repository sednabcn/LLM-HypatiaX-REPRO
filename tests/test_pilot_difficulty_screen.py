import numpy as np

from hypatiax.experiments import pilot_difficulty_screen as s

X_TRAIN = np.linspace(1, 2, 40)[:, None]
X_FAR = np.linspace(2.05, 4, 40)[:, None]


def test_a_noise_free_straight_line_is_too_easy():
    assert s.screen(lambda X: 3 * X[:, 0], X_TRAIN, X_FAR, 0.0)["too_easy"]


def test_a_form_outside_the_library_that_turns_far_away_is_not():
    law = lambda X: X[:, 0] + 20 * np.maximum(X[:, 0] - 2, 0) ** 2
    assert not s.screen(law, X_TRAIN, X_FAR, 0.0)["too_easy"]
