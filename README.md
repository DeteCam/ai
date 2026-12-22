# DeteCam ai: 카메라 판별과 위치 추정

수신기가 모은 신호로 두 가지를 계산하는 소프트웨어입니다.

1. **카메라 판별**: 여러 Wi-Fi 기기 가운데 카메라를 골라냅니다. 패킷의 내용은 풀지 않습니다.
2. **방향 · 위치 추정**: 여러 자리에서 잰 신호를 방 지도와 맞춰 카메라의 3차원 위치와 의심 구역을 냅니다.

프로젝트 전체 소개는 [docs README](https://github.com/DeteCam/docs/blob/main/README.md)에 있습니다.

## 지금 상태 (2026-12-23)

- 명세와 시뮬레이션 단계입니다. 실측값은 없습니다.
- 카메라 판별은 공개 데이터로 사전 비교만 했습니다. 우리 실제 기기 캡처는 0건입니다.
- 위치 추정 코드는 시뮬레이션용으로만 있고, 지금은 [receiver의 simulation](https://github.com/DeteCam/receiver/blob/main/simulation/README.md)에 있습니다. 실측 데이터가 생기면 이 저장소로 옮깁니다.

## 무엇부터 하나

1. **실제 기기 캡처를 모읍니다**(위험 U33 · U34). 판별의 합격은 이 자료로만 정하는데 아직 0건입니다. 방법은 [data/README.md](data/README.md)에 있습니다.
2. **추정기의 계산 시간을 4B에서 잽니다**(위험 U30). 지금 코드는 PC에서도 큰 방의 한 자리에 5초를 넘습니다. 줄이는 차례는 [알고리즘 설계 4절](docs/알고리즘_설계.md#4-계산-시간)에 있습니다.
3. **화장실 칸막이를 추정기 지도에 넣어 봅니다**(위험 U24). 화장실만 위치 목표에 못 미치기 때문입니다.

실제로 놓을 수 있는 자리(가구 윗면 · 벽 거치대)만 쓰는 근접 측정(위험 U23)은 지금 다시 계산하고 있습니다. 전체 순서는 [docs의 할 일](https://github.com/DeteCam/docs/blob/main/할_일.md)에 있습니다.

## 목표

- **판별**: 재현율 95% 이상, 오탐률 5% 이하 (2.4 GHz와 5 GHz 각각)
- **방향**: 비교 장비(DiffLoc 재현)보다 평균 오차가 3° 이상 작게
- **위치**: 시험실 밖은 80% 이상을 3차원 0.5 m 안에, 시험실은 의심 책상 3곳 안에 80% 이상
- **의심 구역**: 실제 카메라를 90% 이상 포함

정확한 문장은 [docs AGENTS.md](https://github.com/DeteCam/docs/blob/main/AGENTS.md)의 G1 ~ G4가 기준입니다.

## 무엇이 어디에 있나

| 알고 싶은 것 | 파일 |
|---|---|
| 신호를 받아 위치를 내기까지 단계마다 무엇을 왜 하나 | [docs/알고리즘_설계.md](docs/알고리즘_설계.md) |
| 카메라 판별이 지켜야 할 기준 | [SPEC-001](specs/001-camera-classifier/spec.md) |
| 방향 · 위치 추정이 지켜야 할 기준과 지금 계산값 | [SPEC-002](specs/002-map-aware-direction/spec.md) |
| 실제 기기 캡처를 모으는 방법, 데이터 규칙 | [data/README.md](data/README.md) |
| 공개 데이터로 비교한 결과 | [공개 데이터 기준선](evaluation/공개_데이터_기준선_결과.md) |
| 이 저장소에서 작업할 때의 규칙 | [AGENTS.md](AGENTS.md) |

**코드**

- `model/l2_traffic_features_and_classifiers.py`: 패킷의 겉모양에서 뽑는 특징 25개와 판별 모델 네 가지. 지금 가장 나은 것은 얕은 경사 부스팅이고, 코드에서는 `HistGBDT-Shallow`라고 부릅니다.
- `evaluation/evaluate_public_lodo_baseline.py`: 공개 데이터로 모델을 비교하고 결과를 표로 보여 줍니다.

실행하려면 numpy, scikit-learn, dpkt가 필요합니다.

## 맡지 않는 일

방 지도 얻기와 AR 표시는 [app](https://github.com/DeteCam/app), 수신기 회로와 측정은 [receiver](https://github.com/DeteCam/receiver)가 맡습니다.
