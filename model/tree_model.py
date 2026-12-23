"""The file with the trained classifier. It goes from the server over the phone to the receiver.

The classifier is a sum of small decision trees, and the file is JSON that lists them:

    {"kind": "boosted-trees", "features": ["tx_byte_ratio", ...], "start": -1.2, "camera_from": 0.7, "other_below": 0.3,
     "trees": [{"feature": [3, -1, -1], "limit": [5.1, 0, 0], "low": [1, 0, 0], "high": [2, 0, 0],
                "value": [0, -0.1, 0.2]}, ...]}

A device begins with `start`. In each tree it goes from node 0 to node `low` if its feature is at most `limit`, and to
node `high` otherwise, until it reaches a leaf (feature -1), whose `value` is added. The sum becomes a probability.
`camera_from` and `other_below` divide the probabilities into camera, unsure, and other (SPEC-001 section 2).
"""
import json
import math

from traffic_features import FEATURE_NAMES

KIND = "boosted-trees"


class TreeModel:
    def __init__(self, content):
        """content: the bytes of the file. Raises ValueError if they are not such a model."""
        try:
            model = json.loads(content)
            self.camera_from, self.other_below = float(model["camera_from"]), float(model["other_below"])
            self._start = float(model["start"])
            self._trees = [tuple(tree[name] for name in ("feature", "limit", "low", "high", "value"))
                           for tree in model["trees"]]
            right = (model["kind"] == KIND and model["features"] == FEATURE_NAMES and math.isfinite(self._start)
                     and 0 <= self.other_below <= self.camera_from <= 1 and all(map(_is_tree, self._trees)))
        except (KeyError, TypeError, ValueError, RecursionError) as error:
            raise ValueError(f"not a model file: {error!r}") from None
        if not right:
            raise ValueError("not a model file for these features")

    def camera_prob(self, features):
        total = self._start
        for feature, limit, low, high, value in self._trees:
            node = 0
            while feature[node] >= 0:
                node = low[node] if features[feature[node]] <= limit[node] else high[node]
            total += value[node]
        return 1 / (1 + math.exp(-max(-700.0, min(700.0, total))))


def _is_tree(tree):
    """Can every walk through it end at a leaf? For that, each step must lead to a later node."""
    feature, limit, low, high, value = tree
    size = len(feature)
    if size == 0 or any(len(numbers) != size for numbers in tree):
        return False
    if any(type(number) is not int for number in (*feature, *low, *high)):
        return False
    return all(math.isfinite(limit[node]) and math.isfinite(value[node])
               and (feature[node] == -1 or 0 <= feature[node] < len(FEATURE_NAMES)
                    and node < low[node] < size and node < high[node] < size)
               for node in range(size))


def write(classifier, camera_from, other_below):
    """The content of the file for a trained HistGradientBoostingClassifier with the classes 0 and 1 (camera)."""
    trees = []
    for (tree,) in classifier._predictors:
        nodes = tree.nodes
        inner = nodes["is_leaf"] == 0
        trees.append({"feature": [int(f) if i else -1 for f, i in zip(nodes["feature_idx"], inner)],
                      "limit": [float(t) if i else 0 for t, i in zip(nodes["num_threshold"], inner)],
                      "low": nodes["left"].tolist(), "high": nodes["right"].tolist(),
                      "value": [0 if i else float(v) for v, i in zip(nodes["value"], inner)]})
    return json.dumps({"kind": KIND, "features": FEATURE_NAMES, "start": float(classifier._baseline_prediction.item()),
                       "camera_from": camera_from, "other_below": other_below, "trees": trees}).encode()
