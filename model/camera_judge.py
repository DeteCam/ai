"""Judges from the outside of its frames whether a Wi-Fi device looks like a camera.

The receiver runs this after it has listened to a channel (receiver, daemon/detecam/scanner.py), so it needs nothing but
numpy. As long as there is no trained model, a rule takes its place. The limits of the rule are only a beginning: no
camera has been recorded over Wi-Fi yet (SPEC-001).
"""
from dataclasses import dataclass

import numpy as np

from traffic_features import FEATURE_NAMES, extract_window_features, rule_score

RULE_CAMERA_FROM, RULE_OTHER_BELOW = 0.75, 0.4
FEWEST_FRAMES, FEWEST_BYTES = 15, 3000      # the classifiers have not learned from anything that sends less
REACTION = 1.5                              # so many times more or less data during a stimulus
AFTER_S = 2.0                               # the camera may need this long after the stimulus


@dataclass(frozen=True)
class AccessPoint:
    """What the frames tell about a device that is a Wi-Fi network of its own. A camera can be one, too."""
    stations: int                           # devices that it has sent something
    streams: int                            # that it can receive at once: the number of its antennas, or fewer
    passes_on: bool                         # most of what it sends has been made by other devices


@dataclass(frozen=True)
class Verdict:
    features: tuple                         # in the order of FEATURE_NAMES
    camera_prob: float
    judged: str                             # "camera", "unsure", or "other"
    reasons: tuple                          # for the user


def judge(times_s, lengths, sent, start_s, seconds, access_point=None, stimuli=(), model=None):
    """Returns a Verdict, or None if there are too few frames for the features.

    times_s, lengths, sent: arrival, bytes, and direction (True: the device has sent it) of each frame.
    start_s, seconds: when and how long the receiver has listened. access_point: an AccessPoint if the device is one.
    stimuli: (kind, start, end) of each time at which the user has switched the light or moved. model: a TreeModel.
    """
    order = np.argsort(times_s, kind="stable")
    times_s, lengths, sent = times_s[order], lengths[order], sent[order]
    features = extract_window_features(times_s, lengths, sent, start_s, seconds)
    if features is None:
        return None
    known = dict(zip(FEATURE_NAMES, features))
    reasons = _shape(known)
    few = len(lengths) < FEWEST_FRAMES or lengths.sum() < FEWEST_BYTES
    if model is None or few:
        camera_from, other_below = RULE_CAMERA_FROM, RULE_OTHER_BELOW
        # The rule gives points to a device that only receives. A camera sends at least half of the data.
        prob = float(rule_score(features[None])[0] * min(1.0, known["tx_byte_ratio"] / 0.5))
    else:
        camera_from, other_below = model.camera_from, model.other_below
        prob = model.camera_prob(features)
    if access_point is not None and access_point.passes_on:
        prob = min(prob, _just_below(other_below))
        reasons.append("다른 기기의 데이터를 전하는 공유기")
    elif access_point is not None and (access_point.stations > 1 or access_point.streams > 1):
        prob = min(prob, _just_below(camera_from))
        reasons.append("공유기일 수 있음")
    if few:
        reasons.append("거의 보내지 않음")
    reasons += [f"{word}에 반응함" for word in _reactions(times_s, lengths, sent, start_s, seconds, stimuli)]
    judged = "camera" if prob >= camera_from else "other" if prob < other_below else "unsure"
    return Verdict(tuple(map(float, features)), prob, judged, tuple(reasons))


def _just_below(limit):
    return max(0.0, limit - 0.01)


def _shape(features):
    """What the traffic looks like, in words."""
    words = []
    if features["tx_byte_ratio"] >= 0.7:
        words.append("올림 위주")
    elif features["tx_byte_ratio"] <= 0.3:
        words.append("내림 위주")
    if features["active_sec_frac"] >= 0.75:
        words.append("쉬지 않고 이어짐")
    elif features["active_sec_frac"] <= 0.25:
        words.append("가끔씩 몰려 나옴")
    if features["dom_size_mean"] >= 600:
        words.append("큰 프레임")
    return words


def _reactions(times_s, lengths, sent, start_s, seconds, stimuli):
    """The stimuli during which the device has sent clearly more or clearly less."""
    found = []
    for kind, begin_s, end_s in stimuli:
        begin_s, end_s = max(begin_s, start_s), min(end_s + AFTER_S, start_s + seconds)
        during_s = end_s - begin_s
        if during_s < 1 or seconds - during_s < 5:
            continue
        during = sent & (times_s >= begin_s) & (times_s < end_s)
        rates = lengths[during].sum() / during_s, lengths[sent & ~during].sum() / (seconds - during_s)
        word = {"light": "조명", "motion": "움직임"}.get(kind, kind)
        if max(rates) >= REACTION * min(rates) and word not in found:
            found.append(word)
    return found
