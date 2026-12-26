import numpy as np
import pytest

from hypatiax.experiments.pilot_runtime import run_matched_arms


def test_query_targets_released_only_after_all_predictions_frozen():
    events = []
    train_x = np.arange(6.0).reshape(-1, 1)
    train_y = train_x[:, 0] * 2
    query_x = np.array([[10.0], [11.0]])
    query_y = np.array([20.0, 22.0])

    def arm(name):
        def predict(inputs):
            events.append(("predict", name))
            assert not hasattr(inputs, "query_y")
            assert not inputs.train_x.flags.writeable
            assert not inputs.train_y.flags.writeable
            assert not inputs.query_x.flags.writeable
            return inputs.query_x[:, 0] * 2
        return predict

    def freeze(predictions, digest):
        events.append(("freeze", digest))
        assert set(predictions) == {"P", "N", "H"}
        return True

    def score(predictions, targets):
        events.append(("score", tuple(targets)))
        assert events[-2][0] == "freeze"
        return {name: float(np.mean((pred - targets) ** 2))
                for name, pred in predictions.items()}

    result, digest = run_matched_arms(
        train_x=train_x, train_y=train_y, query_x=query_x, query_y=query_y,
        arms={name: arm(name) for name in ("P", "N", "H")},
        freeze_predictions=freeze, score_predictions=score,
    )
    assert digest and all(value == 0 for value in result.values())
    assert [event[0] for event in events] == [
        "predict", "predict", "predict", "freeze", "score"
    ]


def test_failed_freeze_never_releases_query_targets():
    calls = []
    def arm(inputs):
        return np.zeros(len(inputs.query_x))
    def score(*args):
        calls.append("score")
    with pytest.raises(RuntimeError, match="not durably frozen"):
        run_matched_arms(
            train_x=np.ones((3, 1)), train_y=np.ones(3),
            query_x=np.ones((2, 1)), query_y=np.ones(2),
            arms={name: arm for name in ("P", "N", "H")},
            freeze_predictions=lambda *_: False, score_predictions=score,
        )
    assert calls == []
