# ai 작업 규칙

> **이 문서로 알 수 있는 것**: ai 저장소에만 해당하는 규칙. 목표, 요구사항, 시뮬레이션 · 검증 · 문서 규칙은 [docs의 AGENTS.md](https://github.com/DeteCam/docs/blob/main/AGENTS.md)가 기준이다.

## 먼저 읽을 것

1. [docs README](https://github.com/DeteCam/docs/blob/main/README.md): 무엇을 만들고 어디까지 왔나
2. [docs AGENTS.md](https://github.com/DeteCam/docs/blob/main/AGENTS.md): 목표와 지킬 것
3. [할 일](https://github.com/DeteCam/docs/blob/main/할_일.md): 지금 할 일과 기다리는 것
4. [알고리즘 설계](docs/알고리즘_설계.md): 처리 단계마다 무엇을 왜 이렇게 하는지. 방법을 바꾸자고 하기 전에 반드시 읽는다.
5. 맡은 스펙: [카메라 판별](specs/001-camera-classifier/spec.md) 또는 [방향 · 위치 추정](specs/002-map-aware-direction/spec.md)

## 이 저장소의 규칙

1. **카메라 판별의 합격은 실제 기기 캡처로만 판정한다.** 규칙으로 만든 합성 데이터는 개발을 돕는 데만 쓴다. 그 점수를 성능으로 적지 않는다.
2. **기기 단위로 나눠 평가한다.** 같은 기기의 데이터를 학습과 평가에 함께 넣지 않는다.
3. **방향 · 위치 추정은 한 방에서 만들고 다른 방에서 평가한다.** 조절값을 평가하는 방에서 고르지 않는다.
4. 학습 모델을 넣을 때는 학습 없는 방법과 같은 틀에서 비교한다. 이득이 없으면 그 결과도 적는다.
5. 캡처 원본(pcap)과 다른 사람 기기의 MAC 주소는 올리지 않는다. 자료를 모으고 두는 방법은 [data/README.md](data/README.md)에 있다.
6. 추정기의 계산 코드는 receiver의 `simulation/localization_3d/`에 있고, 수신기 프로그램도 그 코드를 부른다. 방법을 바꾸면 그 코드와 [알고리즘 설계](docs/알고리즘_설계.md)를 함께 맞춘다.
7. **수신기는 정해 둔 커밋의 `model/`을 가져다 쓴다.** `traffic_features.py`, `camera_judge.py`, `tree_model.py`에는 numpy 말고 다른 라이브러리를 쓰지 않는다. 이 셋을 고치면 receiver의 `daemon/ai_version.conf`에 적힌 커밋도 바꾼다.
8. 커밋과 PR에 AI 도구 흔적을 남기지 않는다.
