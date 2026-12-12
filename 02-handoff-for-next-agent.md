# 방 스캔 파이프라인 — 다음 에이전트 인수인계 자료 (v2, 2026-12-12)

> 이 팩은 다음 에이전트가 **망설임 없이 바로 시작할 수 있도록** 준비한 자료입니다. 여기 적힌 사실은 이미 확인을 마친 것이라 다시 조사할 필요가 없습니다. 확인이 안 된 것은 §5에 모아뒀고, 거기서만 보면 됩니다.
> **v2 안내**: 라이선스 정리(§1.2)를 반영했고, 바로 실행되는 측정 도구 `roomscan/`과 이미 잰 기준값(§3)을 함께 넣었습니다. 이전 판의 두 가지 표기(VLFeat, DA3-LARGE-1.1)도 바로잡았습니다.
> 자료 위치: `deliverables/renovation-app/design/roomscan-research/`. 함께 지켜야 할 설계 계약: `../DATA-MODEL.md`, `../ARCHITECTURE.md`, `../AI-PIPELINE.md`.
> 라이선스 상세: `03-license-engineering.md` · https://bankofjesus.github.io/roomscan-report/license-engineering.html

## 0. 이번 작업 한 줄

비LiDAR 폰 비디오/파노라마 → 서버 재구성 → 벽 폴리곤 평면도 → 기존 `DimensionEstimate` 스키마로 적재. 사진 경로는 게이트 DE-1(`photo_photogrammetry` confidence ≤ 0.6, provisional 전용, VerificationTask 강제)을 **그대로 유지**합니다.

## 1. 정리된 사실 (다시 확인하지 않아도 되는 것)

### 1.1 경쟁사 동작 방식 (공개 자료·실측으로 확인)
- Zillow: `layout_raw → layout_complete → layout_visible` 3단 변환, 층 스케일 1개, 카메라 높이 정규화 좌표계. (근거: `blackbox-forensics/zind/sample_tour_000/zind_data.json`, sha256 `e457b0f3…`)
- Matterport: chunk/group/sub 청크 메시 + 500k/50k LOD + 2048² 텍스처 아틀라스. 뷰어 쪽이라 그대로 따라 만들 필요는 없습니다.
- CubiCasa: QA 검수 후 객체그래프 SVG (`Space UUID`, DimensionMark/Wall/Door 분리 레이어). 검수 화면을 만들 때 이 구조를 참고하면 됩니다.
- Hover: semantic + epipolar + AR 스케일 + latent prior 조합. 특허 US12784343B2·US20210243362A1은 **둘 다 존속 중**이고, 청구항 1이 "ML semantic label → epipolar/재투영으로 3D 위치"라서 같은 방식은 피하는 편이 좋습니다. 우리는 기하 + SFM/피드포워드 + plane RANSAC으로 갑니다.

### 1.2 바로 써도 되는 부품 / 피해야 하는 부품

| 부품 | 선택 | 라이선스 | 메모 |
|---|---|---|---|
| SfM/MVS | COLMAP (별도 프로세스) | 코어 BSD-3 | **기본 빌드는 BSD가 아닙니다.** `-DCUDA_ENABLED=OFF -DOPENGL_ENABLED=OFF -DGUI_ENABLED=OFF -DLSD_ENABLED=OFF -DCGAL_ENABLED=OFF`로 빌드하세요. VLFeat은 BSD-2, SiftGPU는 UNC 연구/비영리, LSD는 AGPL-3, CGAL은 GPL입니다 |
| 다뷰 재구성 | DA3-BASE / DA3METRIC-LARGE | Apache-2.0 ✅ | DA3-LARGE-1.1은 표기가 엇갈려(HF Apache ↔ README NC) 확인 전까지 보류 |
| 단안 깊이 보조 | DA2-Small만 | Apache-2.0 ✅ | DA2 Base/Large는 CC-BY-NC ❌ |
| 평면도 벡터화 | 자체 기하(plane RANSAC→wall→polygon), 이후 RoomFormer 구조로 재학습 | 자체 코드 ✅ / MIT 코드 | 공개 가중치는 학습 데이터 약관이 붙어 있어 재학습이 안전 |
| 시각화 | gsplat | Apache-2.0 ✅ | INRIA 원본은 사전 서면동의 필요(`stip-sophia.transfert@inria.fr`) |
| iOS LiDAR | RoomPlan | Apple 약관 ✅ | `CapturedRoom` 스키마는 `../` 00-report §1.5에 정리돼 있습니다 |
| VGGT | VGGT-1B-Commercial | 신청 후 ✅ | 신청 전에는 DA3로 대체. 원본은 HF 카드가 NC |

**피해야 하는 것**: DUSt3R/MASt3R/CUT3R(CC-BY-NC-SA), SpatialLM 인코더 가중치(NC), MapAnything 가중치(CC-BY-NC), UniDepthV2(CC-BY-NC), Fast3R(FAIR NC), CubiCasa5K 데이터(CC-BY-NC), ZInD·Structured3D·ScanNet 데이터(비상업·재배포 제한).
**데이터 약관은 소속 회사까지 적용**됩니다(Structured3D/ScanNet 원문). 법인에서 쓰면 "연구용"으로도 걸릴 수 있으니 평가에만 쓰고 제품 이미지에는 넣지 마세요.

### 1.3 이미 측정된 오차 (추정 아님, 두 갈래로 나눠 둡니다)

**(a) 단일 이미지 상대깊이 방식** (이전 실험, GT 앵커 보정 포함)
- DA2 상대깊이 단독: 아핀 보정 후 RMSE 0.28–0.64m, 지평선 밴드 0.137m(Large). **절대 스케일은 없습니다.**
- 직사각형 피트 IoU: **0.62–0.74**. 벽 오프셋이 네 변으로 뭉개지는 것이 병목이었습니다.
- 원본: `blackbox-forensics/prototype/floorplan_v3.py`, `prototype-v3-result.json`.

**(b) 포인트클라우드 기하 방식** (`roomscan/`, 합성, 2026-12-12)
- 기본 10케이스: **10/10 PASS**, 중앙 IoU 1.00, 면적오차 0.15%.
- 하드(가구·8cm잡음·이상치5%·프레임25%누락): **5 PASS / 5 PROVISIONAL**, 중앙 IoU 0.95, 면적 5.05%.
- L자 5케이스: **0/5 FAIL**, 중앙 IoU 0.67. 오목 코너가 실루엣에 걸리는 문제라 촬영 방식(코너 정지·다중 시점)으로 풀어야 합니다.
- 다시 재려면: `cd roomscan && python3 scripts/run_synth.py --n 10 --hard`.

**알아둘 것**: 네 벽 이상, 오목한 방은 한 시점으로는 어렵습니다. RANSAC 교점만 쓰면 발산하므로 **방향 클러스터 + 최원거리 벽 + 면적 sanity + 외접 폴백**을 유지하세요. yaw는 헤딩 정규화 후에 Manhattan snap. equirect는 통짜로 넣지 않습니다.

## 2. 할 일 (순서 고정)

### Task 1 — RoomPlan 경로 (iOS, 최우선, 서버 없음)
- `RoomCaptureSession.isSupported`(LiDAR) 분기 → `CapturedRoom` 수신 → walls/doors/windows/openings/floors/objects를 우리 스키마로 매핑.
- 다실 병합은 `CapturedStructure` + continuous/relocalized AR 조건. 실패하면 방 단위로 나눠 적재하고 병합은 서버에서.
- 적재: `DimensionEstimate.method="lidar_scan"`, `Evidence.kind="lidar_scan"`, confidence는 Surface/Object별 `high/medium/low`를 0.9/0.65/0.4로 매핑.
- 끝났다고 보는 기준: LiDAR 기기에서 방 1개 스캔 → 평면도 렌더 → `QuoteVersion`이 provisional 아닌 상태까지 (기존 게이트 G2).

### Task 2 — 비LiDAR 파노라마/VIO 경로 (서버 배치, 연구 단계)
- 입력: ARKit/ARCore VIO 비디오(권장) 또는 가이드 파노라마(후순위). §1.2의 부품만 사용.
- **`roomscan/`에서 출발하세요** (받기: https://bankofjesus.github.io/roomscan-report/roomscan-guide.html). `pipeline.build_floorplan()`의 계약(`PointCloud`→`Floorplan`)을 유지하고, 앞단에 COLMAP/DA3 어댑터(`roomscan/adapters/`)를 붙입니다. 뒤단(planes/walls/polygon/eval)은 이미 측정된 상태라 **기준값을 먼저 재현한 뒤** 손대세요.
- 스케일 앵커는 필수입니다: ARKit pose 기반 또는 DA3METRIC-LARGE. 앵커가 없으면 적재하지 않습니다.
- 적재: `method="photo_photogrammetry"`, confidence ≤0.6 강제(DE-1), `QuoteVersion.status="provisional"` + `VerificationTask(method=contractor_measure)` 생성.
- 끝났다고 보는 기준: §3 표 + L자 실캡처 IoU 0.8 이상(촬영 방식 개선 포함).

### Task 3 — 검수 화면 (품질 상한, MVP부터)
- CubiCasa처럼: 자동 폴리곤 위에서 사람이 벽/문/창을 이동·추가·삭제. 교정 이력은 `Evidence`로 남깁니다.
- QA를 통과했을 때만 confidence를 올립니다. 0.6 상한은 `contractor_verified`로 승격될 때만 풉니다 (기존 불변식 DE-3).

## 3. 수용 기준표 (구현 후 반드시 채울 것)

`roomscan/`이 자동으로 판정합니다. 등급 정의는 `roomscan/docs/eval-rubric.md`.
PASS = 면적 ≤8% **그리고** 벽면평균 ≤15cm **그리고** 모서리 ≤25cm **그리고** IoU ≥0.80.

| 케이스 | 명령 | 목표 | 현재 |
|---|---|---|---|
| 합성 직사각 10 | `python3 scripts/run_synth.py --n 10 --strict` | 10/10 PASS | **10/10 PASS** |
| 합성 하드 10 | `... --hard --strict` | 8/10 PASS 이상 | **5 PASS / 5 PROVISIONAL** |
| 합성 L자 5 | `... --shape l --strict` | 3/5 PASS 이상 (촬영 개선 후) | **0/5 FAIL** |
| 실캡처 직사각 3방 | `scripts/run_real.py` | 2/3 PASS | 미측정 |
| 실캡처 L자 1방 | 동일 | IoU ≥0.80 | 미측정 |
| 앵커 없음 | — | 적재 거부 | 미구현 |

목표에 못 미치면 confidence를 올리지 말고 VerificationTask로 넘기세요. **중앙값만 쓰지 말고 FAIL 케이스도 남기세요.**

## 4. 지켜야 할 것

- NC 모델/가중치/데이터를 넣지 않기 (§1.2 목록). 애매하면 "보류"로 적어두기.
- COLMAP을 기본 플래그(CUDA/CGAL/LSD 켜진 상태)로 빌드해 배포하지 않기.
- Hover식 semantic-epipolar 경로 그대로 따라 하지 않기.
- DE-1 게이트 풀기, provisional 견적의 RFQ 발송.
- ZInD/CubiCasa5K/Structured3D/ScanNet으로 학습하기. 자체 수집 데이터만.
- `roomscan/`의 평가 임계값을 케이스에 맞춰 고치고 "개선"이라고 부르기(조정은 학습 분할에서만).

## 5. 아직 확인 안 된 것 (여기서만 보기)

- DA3-LARGE-1.1 표기 충돌 → 확인 전 보류.
- Pi3·Metric3D 가중치 라이선스 (HF 401).
- Matterport Platform Subscription Agreement의 스캔 데이터 학습 사용 조항.
- RoomPlan 결과를 앱 밖(웹)에서 다시 보여주는 조건 (App Store 지침과 함께 확인).
- CubiCasa 특허 유무 (대표 특허를 특정하지 못함).
- NAVER(DUSt3R)·INRIA(3DGS)·ZInD 상용 라이선스 회신.
- 실캡처 오차 전부 (로그인 벽 — 유료 계정 과제).

## 6. 자료 지도

| 자료 | 내용 |
|---|---|
| `00-report.md/.html` | v1: 경쟁사 공개 조사 + 라이선스 목록 + 아키텍처안 |
| `01-blackbox-v2.md/.html` | v2: 산출물·실측으로 확인한 내부 구조 |
| `03-license-engineering.md` | **v3: 부품 28개 원문 판정·우회로·협상 창구** |
| `blackbox-forensics/ARTIFACT-FORENSICS.md` | 산출물 분석 원본 |
| `blackbox-forensics/prototype/` | 이전 프로토타입 (상대깊이, 참고용) |
| `roomscan/` (공개: `/roomscan-guide.html`) | **출발 코드**: 스키마·합성·RANSAC·평가·뷰어·테스트 |
| `roomscan/docs/capture-protocol.md` | 촬영·정답 측정 규칙 (이대로 찍기) |
| `../DATA-MODEL.md` `../ARCHITECTURE.md` | 설계 계약 |

실제 경로: `roomscan/`은 저장소 루트의 `roomscan/`(공개 사본, `/roomscan.zip`), 문서는 `gh-pages-report/`(공개본)와 `deliverables/renovation-app/design/roomscan-research/`(사본)에 있습니다.

## 7. 시작하는 순서

받기: https://bankofjesus.github.io/roomscan-report/roomscan-guide.html (또는 `roomscan.zip`)

```bash
cd roomscan
python3 -m unittest discover -s tests -v        # 7 tests, 전부 통과 확인
python3 scripts/run_synth.py --n 10 --strict    # 기준값 재현 (10/10 PASS)
python3 scripts/run_synth.py --n 10 --hard      # 현재 5 PASS / 5 PROVISIONAL 확인
python3 -m http.server 8080                     # localhost:8080/viewer/ 에서 실패 지점 보기
```

기준값을 **먼저 재현하고** 코드를 고칩니다. 재현이 안 되면 환경부터(파이썬 3.9, numpy 2.x) 맞추세요.
