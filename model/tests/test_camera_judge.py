"""With made-up traffic only. This tells whether the code does what it says, not how well cameras are found."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from camera_judge import AccessPoint, judge
from traffic_features import FEATURE_NAMES, extract_window_features
from tree_model import TreeModel, write

START_S, SECONDS = 1_798_020_000.0, 30.0


def traffic(up, down, seconds=SECONDS, seed=1):
    """up, down: (bursts per second, frames per burst, bytes per frame). Returns times, lengths, sent."""
    dice, parts = np.random.default_rng(seed), []
    for sent, (rate, frames, size) in ((True, up), (False, down)):
        begins = np.arange(0, seconds, 1 / rate) if rate else np.zeros(0)
        times = np.concatenate([begins + 0.0005 * i for i in range(frames)]) + dice.uniform(0, 0.002)
        times = times[times < seconds]
        parts.append((START_S + times, np.full(len(times), size), np.full(len(times), sent)))
    return tuple(np.concatenate(columns) for columns in zip(*parts))


CAMERA = (15, 4, 1200), (15, 1, 80)
VIEWER = CAMERA[1], CAMERA[0]


class Rule(unittest.TestCase):
    def judge(self, *shape, **more):
        return judge(*traffic(*shape), START_S, SECONDS, **more)

    def test_camera(self):
        verdict = self.judge(*CAMERA)
        self.assertEqual(verdict.judged, "camera")
        self.assertEqual(verdict.reasons, ("올림 위주", "쉬지 않고 이어짐", "큰 프레임"))
        self.assertEqual(len(verdict.features), len(FEATURE_NAMES))

    def test_one_who_watches_is_no_camera(self):
        verdict = self.judge(*VIEWER)
        self.assertEqual(verdict.judged, "other")
        self.assertIn("내림 위주", verdict.reasons)

    def test_video_call_is_not_certain(self):
        self.assertEqual(self.judge((25, 3, 900), (25, 3, 900)).judged, "unsure")

    def test_photos_now_and_then_are_not_certain(self):
        verdict = self.judge((1 / 12, 40, 1400), (1 / 12, 10, 80))
        self.assertEqual(verdict.judged, "unsure")
        self.assertIn("가끔씩 몰려 나옴", verdict.reasons)

    def test_nearly_silent(self):
        self.assertIn("거의 보내지 않음", self.judge((0.2, 1, 120), (0.2, 1, 120)).reasons)
        self.assertIsNone(self.judge((1 / 40, 1, 120), (0, 1, 1)))

    def test_access_points(self):
        alone, busy = AccessPoint(1, 1, False), AccessPoint(3, 1, False)
        self.assertEqual(self.judge(*CAMERA, access_point=alone).judged, "camera")
        self.assertEqual(self.judge(*CAMERA, access_point=busy).judged, "unsure")
        self.assertEqual(self.judge(*CAMERA, access_point=AccessPoint(1, 2, False)).judged, "unsure")
        self.assertEqual(self.judge(*CAMERA, access_point=AccessPoint(1, 1, True)).judged, "other")

    def test_stimulus(self):
        times, lengths, sent = traffic(*CAMERA)
        light = "light", START_S + 10, START_S + 15
        self.assertNotIn("조명에 반응함", judge(times, lengths, sent, START_S, SECONDS, stimuli=[light]).reasons)
        lengths = np.where((times >= light[1]) & (times < light[2]), 3 * lengths, lengths)
        self.assertIn("조명에 반응함", judge(times, lengths, sent, START_S, SECONDS, stimuli=[light]).reasons)
        earlier = "motion", START_S - 60, START_S - 50
        self.assertEqual(judge(times, lengths, sent, START_S, SECONDS, stimuli=[earlier]),
                         judge(times, lengths, sent, START_S, SECONDS))

    def test_order_of_arrival_does_not_matter(self):
        times, lengths, sent = traffic(*CAMERA)
        mixed = np.random.default_rng(2).permutation(len(times))
        self.assertEqual(judge(times, lengths, sent, START_S, SECONDS),
                         judge(times[mixed], lengths[mixed], sent[mixed], START_S, SECONDS))


class Model(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from classifiers import make_candidate_models
        dice = np.random.default_rng(3)
        rows, labels = [], []
        for i in range(400):
            camera = i % 2
            up = dice.uniform(5, 30), int(dice.integers(1, 6)), int(dice.integers(300, 1500))
            down = dice.uniform(5, 30), 1, int(dice.integers(60, 200))
            shape = (up, down) if camera or dice.random() < 0.1 else (down, up)
            rows.append(extract_window_features(*_sorted(traffic(*shape, seed=i)), START_S, SECONDS))
            labels.append(camera)
        cls.rows = np.array(rows)
        cls.classifier = make_candidate_models()["HistGBDT-Shallow"].fit(cls.rows, labels)
        cls.content = write(cls.classifier, 0.7, 0.2)

    def test_same_probabilities_as_the_trained_classifier(self):
        model = TreeModel(self.content)
        ours = [model.camera_prob(row) for row in self.rows]
        np.testing.assert_allclose(ours, self.classifier.predict_proba(self.rows)[:, 1], rtol=1e-12)
        self.assertGreater(np.ptp(ours), 0.5)

    def test_fits_into_the_limit_of_the_contract(self):
        self.assertLess(len(self.content), 512_000)

    def test_judge_uses_its_limits(self):
        def judged(limits, *shape):
            return judge(*traffic(*shape), START_S, SECONDS, model=TreeModel(write(self.classifier, *limits))).judged
        self.assertEqual(judged((0.7, 0.2), *CAMERA), "camera")
        self.assertEqual(judged((1, 0.2), *CAMERA), "unsure")
        self.assertEqual(judged((0.7, 0.2), *VIEWER), "other")
        self.assertEqual(judged((0.7, 0), *VIEWER), "unsure")

    def test_refuses_other_files(self):
        import json
        right = json.loads(self.content)
        loop = [{"feature": [0, -1], "limit": [1, 0], "low": [0, 0], "high": [1, 0], "value": [0, 0]}]
        halves = [{"feature": [0.5, -1, -1], "limit": [1, 0, 0], "low": [1, 0, 0], "high": [2, 0, 0],
                   "value": [0, 0, 0]}]
        for wrong in ({"kind": "onnx"}, {"features": FEATURE_NAMES[:-1]}, {"camera_from": 2}, {"other_below": 0.9},
                      {"start": "x"}, {"start": float("nan")}, {"trees": loop}, {"trees": halves}, {"trees": [{}]},
                      {"trees": 3}):
            with self.subTest(wrong), self.assertRaises(ValueError):
                TreeModel(json.dumps({**right, **wrong}).encode())
        for content in (b"", b"model file", b"[]", b"\xff\xfe\x00", b"[" * 100_000):
            with self.subTest(content[:10]), self.assertRaises(ValueError):
                TreeModel(content)


def _sorted(columns):
    order = np.argsort(columns[0])
    return [column[order] for column in columns]


if __name__ == "__main__":
    unittest.main()
