# roomscan — 방 스캔 수직 슬라이스 + 측정 하네스

> **이 폴더는 공개 사본입니다(2026-12-12 스냅샷).** 원본은 작업 워크스페이스에 있고 여기와 동일합니다.
> 바로 받기: [`../roomscan.zip`](../roomscan.zip) · 뷰어: [`viewer/`](viewer/) · 촬영 규칙: [`docs/capture-protocol.md`](docs/capture-protocol.md)
> 실행은 폴더 안에서 `python3 -m unittest discover -s tests -v` → `python3 scripts/run_synth.py --n 10 --strict` 순서로. 뷰어는 `python3 -m http.server 8080` 후 `localhost:8080/viewer/`.

방 하나를 찍어 **평면도 JSON**을 뽑고, 정답과 비교해 **cm 단위 오차**를 자동으로 남긴다.
목적은 제품이 아니라 **"우리가 어디까지 되는지 숫자로 아는 것"** 이다. 숫자가 없으면 일정도 없다.

## 지금 되는 것 / 안 되는 것

| | 상태 |
|---|---|
| 합성 직사각형 방 10케이스 (잡음 1–5cm, 이상치 0–2%) | **10/10 PASS** (중앙 IoU 0.99) |
| 합성 + 가구 잡동사니 + 잡음 8cm + 이상치 5% + 프레임 25% 누락 | **5 PASS / 5 PROVISIONAL** (중앙 IoU 0.95, 면적 5.1%) — 실패는 전부 외접 사각형 폴백에서 발생 |
| 합성 L자 방 | **0/5 FAIL** (중앙 IoU 0.67) — 단일 시점에서는 오목 코너 실루엣에 구멍이 생겨 직사각형으로 뭉갠다 |
| 실제 캡처 | 미검증. `scripts/run_real.py` + `docs/capture-protocol.md`로 받는다 |
| COLMAP / DA3 연동 | 어댑터 골격만. 바이너리·가중치는 미설치 |

**L자는 왜 실패하나**: 카메라 1대(중심 1점)에서 오목 코너의 안쪽 벽은 거의 edge-on이라 점이 흩어진다. occupancy 폴백도 그 구멍으로 새어 나간다. 해결은 카메라를 옮겨 다니는 다중 시점(실제 앱의 촬영 프로토콜) 또는 코너별 정지 촬영이다. **이건 프로토콜 문제이지 모델 문제가 아니다.**

## 빠른 실행

```bash
cd roomscan
python3 -m unittest discover -s tests -v      # 6 tests
python3 scripts/run_synth.py --n 10           # 기본 벤치
python3 scripts/run_synth.py --n 10 --hard    # 스트레스
python3 scripts/run_synth.py --n 5 --shape l  # 오목 방 (실패가 정상)
python3 -m http.server 8080                   # → localhost:8080/viewer/
```

`--strict`를 붙이면 FAIL 존재 시 exit 1. CI에 그대로 걸 수 있다.

## 파이프라인

```
capture (points) → plane RANSAC(수직면) → 벽 세그먼트 → 방향 클러스터
→ 최원거리 벽 선택(가구면 배제) → 코너 교차 → 면적 sanity → (실패 시) 외접 사각형/occupancy
→ 면적·IoU·벽면·모서리 오차 → 판정 PASS/PROVISIONAL/FAIL
```

- 단계별 소요(ms)가 결과 JSON에 남는다. 어디서 품질이 깨지는지 보이게 하려는 것.
- `confidence`는 벽 지지점 비율 기반이며 `method`별 상한을 곱한다(사진 경로 0.6 = DE-1 게이트).
- 모든 계약은 `roomscan/schema.py`에 있고 JSON으로 직렬화된다.

## 디렉터리

```
roomscan/schema.py       캡처·결과 계약
roomscan/synth.py        합성 방(직사각/L자) 레이캐스트 + 잡음·가구
roomscan/planes.py       수직면 RANSAC
roomscan/walls.py        벽 세그먼트·폴리곤·sanity
roomscan/occupancy.py    top-down 점유 폴백
roomscan/eval.py         지표·판정
roomscan/pipeline.py     오케스트레이션(단계 타이머)
scripts/run_synth.py     벤치마크 러너
scripts/run_real.py      실캡처 평가
viewer/index.html        예측(파랑)/정답(초록 점선) 오버레이
docs/capture-protocol.md 촬영·정답 측정 규칙
docs/eval-rubric.md      등급·게이트
```

## 정직한 한계

- 합성은 실제보다 쉽다. 실제 방은 가구·문·창·몰딩·반사가 있고, 여기엔 문/창 개념이 아예 없다.
- 평면이 4개를 넘는 방(복도형, 다각형)은 직사각형으로 근사된다.
- 좌표계는 캡처에서 이미 미터 스케일이라고 가정한다. 스케일 앵커(DA3 metric, ARKit pose)는 미구현.
- 판정 임계값은 **합성 기준**이다. 실측 20방을 모으면 다시 캘리브레이션해야 한다.

## 다음 3개 (순서 고정)

1. 실제 3방 캡처 → `run_real.py`로 첫 실측 오차 기록. 여기서 L자·가구 실패가 재현되는지 확인.
2. `adapters/colmap.py`에 클린 빌드 바이너리 연결(CPU SIFT, CGAL/LSD OFF).
3. 스케일 앵커: ARKit pose 또는 DA3METRIC-LARGE. 앵커 없는 치수는 계약에 쓰지 않는다.
