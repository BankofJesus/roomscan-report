# 다음 코딩 에이전트 핸드오프 팩 — 방 스캔 파이프라인 구현 지시서 (v2, 2026-12-12)

> 이 문서를 받은 에이전트는 **리서치를 다시 할 필요 없다.** 아래 사실은 전부 실측/1차 라이선스 원문 대조 완료. 바로 구현에 들어갈 것. 모르면 §5 "미검증"에서만 확인할 것.
> **v2 변경**: v3 라이선스 엔지니어링 반영(§1.2·§4), 실행 가능한 측정 하네스 `roomscan/`과 합성 베이스라인 추가(§3·§7), 기존 오류 2건 정정(VLFeat=BSD, DA3-LARGE-1.1).
> 위치: `deliverables/renovation-app/design/roomscan-research/`. 기존 설계 계약: `../DATA-MODEL.md`, `../ARCHITECTURE.md`, `../AI-PIPELINE.md`를 깨지 말 것.
> 라이선스 상세: `03-license-engineering.md` (https://bankofjesus.github.io/roomscan-report/license-engineering.html)

## 0. 한 줄 임무

비LiDAR 폰 비디오/파노라마 → 서버 재구성 → 벽 폴리곤 평면도 → 기존 `DimensionEstimate` 스키마로 적재. 단, 사진 경로는 게이트 DE-1(`photo_photogrammetry` confidence ≤ 0.6, provisional 전용, VerificationTask 강제)을 **절대 완화하지 말 것.**

## 1. 확정 사실 (다시 조사 금지)

### 1.1 경쟁사 내부구조 (포렌식·실측 확정)
- Zillow식 3단 변환: `layout_raw → layout_complete → layout_visible` + 층 스케일 1개. 카메라 높이 정규화 좌표계. (증거: `blackbox-forensics/zind/sample_tour_000/zind_data.json`, sha256 `e457b0f3…`)
- Matterport: chunk/group/sub 청크 메시 + 500k/50k LOD + 2048² 텍스처 아틀라스. 뷰어 기술이니 복제 대상 아님.
- CubiCasa: QA 검수 후 객체그래프 SVG (`Space UUID`, DimensionMark/Wall/Door 분리 레이어). 검수 UX 데이터모델은 이 구조 참고.
- Hover: 특허상 semantic+epipolar+AR스케일+latent prior. **이 경로를 쓰지 말 것** (US12784343B2·US20210243362A1 **둘 다 Active/Granted**, 청구항 1 = "ML semantic label → epipolar/재투영 3D 위치"). 우린 기하+SFM/피드포워드+plane RANSAC.

### 1.2 라이선스 안전 스택 (원문 대조 완료)

| 부품 | 선택 | 라이선스 | 비고 |
|---|---|---|---|
| SfM/MVS | COLMAP (별도 프로세스) | 코어 BSD-3 | **기본 빌드는 BSD 아님**: `-DCUDA_ENABLED=OFF -DOPENGL_ENABLED=OFF -DGUI_ENABLED=OFF -DLSD_ENABLED=OFF -DCGAL_ENABLED=OFF` 필수. VLFeat은 **BSD-2**(GPL 아님), SiftGPU는 UNC "research/non-profit", LSD는 AGPL-3, CGAL은 GPL |
| 다뷰 재구성 | DA3-BASE / DA3METRIC-LARGE | Apache-2.0 ✅ | DA3-LARGE-1.1: HF 태그 Apache ↔ README NC 충돌 → 확인 전 미채택 |
| 단안 깊이(보조) | DA2-Small만 | Apache-2.0 ✅ | DA2 Base/Large는 CC-BY-NC ❌ |
| 평면도 벡터화 | 자체 기하(plane RANSAC→wall→polygon) → 이후 RoomFormer 아키텍처 재학습 | 자체 코드 ✅ / MIT 코드 | 공개 가중치는 Structured3D+ScanNet ToU 오염 → 재학습 |
| 시각화 | gsplat | Apache-2.0 ✅ | INRIA 원본은 사전 서면동의 필요(`stip-sophia.transfert@inria.fr`) |
| iOS LiDAR | RoomPlan | Apple 약관 ✅ | `CapturedRoom` 스키마 확정 (`../` 00-report §1.5) |
| VGGT | VGGT-1B-Commercial | gated 신청 후 ✅ | 신청 전엔 DA3로 대체. 원본은 HF 카드 NC |

**절대 쓰지 말 것**: DUSt3R/MASt3R/CUT3R(CC-BY-NC-SA), SpatialLM 인코더 가중치(NC), MapAnything 가중치(CC-BY-NC), UniDepthV2(CC-BY-NC), Fast3R(FAIR NC), CubiCasa5K 데이터(CC-BY-NC), ZInD·Structured3D·ScanNet 데이터(ToU 비상업·재배포 금지) 학습 투입.
**데이터 ToU는 고용주까지 구속**한다(Structured3D/ScanNet 원문). 법인에서 쓰면 "연구용"으로도 위반 소지 → 평가에만 쓰고 제품 이미지에 넣지 말 것.

### 1.3 실측 오차 (추정 아님, 두 출처 분리)

**(a) 단일 이미지 상대깊이 프로토타입** (구형, GT 앵커 보정 포함)
- DA2 상대깊이 단독: 아핀 보정 후 RMSE 0.28–0.64m, 지평선 밴드 0.137m(Large). **절대 스케일 없음.**
- 직사각형 피트 IoU: **0.62–0.74**. 벽 오프셋이 네 변으로 뭉개짐 = 프로파일 압축이 병목.
- 원본: `blackbox-forensics/prototype/floorplan_v3.py`, `prototype-v3-result.json`.

**(b) 포인트클라우드 기하 파이프라인** (`roomscan/`, 합성, 2026-12-12)
- 기본 10케이스: **10/10 PASS**, 중앙 IoU 1.00·면적오차 0.15%.
- 하드(가구·8cm잡음·이상치5%·프레임25%누락): **5 PASS / 5 PROVISIONAL**, 중앙 IoU 0.95·면적 5.05%.
- L자 5케이스: **0/5 FAIL**, 중앙 IoU 0.67. 원인은 오목 코너 edge-on 실루엣 → 프로토콜(코너 정지·다중 시점) 문제.
- 재현: `cd roomscan && python3 scripts/run_synth.py --n 10 --hard`.

**교훈**: 4벽 이상·오목 방은 단일 시점으로 안 된다. RANSAC 교점법 단독은 발산하므로 **방향 클러스터 + 최원거리 벽 + 면적 sanity + 외접폴백**을 반드시 유지. yaw는 헤딩 정규화 후 Manhattan snap. equirect 통짜 투입 금지.

## 2. 구현할 것 (순서대로)

### Task 1 — RoomPlan 경로 (iOS, 최우선, 서버리스)
- `RoomCaptureSession.isSupported`(LiDAR) 분기 → `CapturedRoom` 수신 → walls/doors/windows/openings/floors/objects를 우리 스키마로 매핑.
- 다실 병합은 `CapturedStructure` + continuous/relocalized AR 조건. 실패 시 방 단위로 나눠 적재하고 병합은 서버에서.
- 적재: `DimensionEstimate.method="lidar_scan"`, `Evidence.kind="lidar_scan"`, confidence는 Surface/Object별 `high/medium/low`를 0.9/0.65/0.4로 매핑.
- 수용기준: LiDAR 기기에서 방 1개 스캔→평면도 렌더→`QuoteVersion` provisional 아님 상태까지 통과 (기존 게이트 G2).

### Task 2 — 비LiDAR 파노라마/VIO 경로 (서버 배치, 연구형)
- 입력: ARKit/ARCore VIO 비디오(권장) 또는 가이드 파노라마(후순위). §1.2 클린 스택만 사용.
- **`roomscan/`을 출발점으로 쓸 것**: `pipeline.build_floorplan()`의 계약(`PointCloud`→`Floorplan`)을 유지하고 앞단에 COLMAP/DA3 어댑터(`roomscan/adapters/`)를 붙인다. 뒤단(planes/walls/polygon/eval)은 이미 측정된 상태이므로 임의로 갈아엎지 말고 **베이스라인을 먼저 재현**한다.
- 스케일 앵커 필수: ARKit pose 기반 또는 DA3METRIC-LARGE. 앵커 없으면 적재 거부.
- 적재: `method="photo_photogrammetry"`, confidence ≤0.6 강제(DE-1), `QuoteVersion.status="provisional"` + `VerificationTask(method=contractor_measure)` 생성.
- 수용기준: §3 표 + L자 실캡처에서 IoU 0.8 이상(프로토콜 개선 포함).

### Task 3 — 검수 UX (품질 상한, MVP부터)
- CubiCasa식: 자동 폴리곤 위에 사람이 벽/문/창을 이동·추가·삭제. 교정 이력을 `Evidence`로 남김.
- QA 통과 시에만 confidence 상향 (0.6 상한은 `contractor_verified` 승격 시에만 해제 — 기존 불변식 DE-3 정합).

## 3. 벤치마크 수용표 (구현 후 반드시 채울 것)

`roomscan/`이 이미 자동 판정한다. 등급 정의는 `roomscan/docs/eval-rubric.md`.
PASS = 면적 ≤8% **그리고** 벽면평균 ≤15cm **그리고** 모서리 ≤25cm **그리고** IoU ≥0.80.

| 케이스 | 명령 | 목표 | 현재 |
|---|---|---|---|
| 합성 직사각 10 | `python3 scripts/run_synth.py --n 10 --strict` | 10/10 PASS | **10/10 PASS** |
| 합성 하드 10 | `... --hard --strict` | 8/10 PASS 이상 | **5 PASS / 5 PROVISIONAL** |
| 합성 L자 5 | `... --shape l --strict` | 3/5 PASS 이상 (프로토콜 개선 후) | **0/5 FAIL** |
| 실캡처 직사각 3방 | `scripts/run_real.py` | 2/3 PASS | 미측정 |
| 실캡처 L자 1방 | 동일 | IoU ≥0.80 | 미측정 |
| 앵커 없음 | — | 적재 거부 | 미구현 |

목표 미달이면 confidence를 올리지 말고 VerificationTask로 넘길 것. **중앙값만 보고하지 말고 FAIL 케이스를 남길 것.**

## 4. 금지사항

- NC 라이선스 모델/가중치/데이터 투입 (§1.2 금지 목록). 애매하면 "보류"로 남길 것.
- COLMAP을 기본 플래그(CUDA/CGAL/LSD ON)로 빌드해 배포하는 것.
- Hover 특허 경로(semantic-epipolar) 복제.
- DE-1 게이트 완화, provisional 견적의 RFQ 발송.
- ZInD/CubiCasa5K/Structured3D/ScanNet으로 학습. 자체 수집 데이터만.
- `roomscan/`의 평가 임계값을 케이스에 맞춰 튜닝하고 "개선"이라고 부르는 것(튜닝은 학습 split에서만).

## 5. 미검증 목록 (여기서만 확인)

- DA3-LARGE-1.1 라이선스 충돌 → 확인 전 미채택.
- Pi3·Metric3D 가중치 라이선스 (HF 401).
- Matterport Platform Subscription Agreement의 스캔 데이터 학습 사용 조항.
- RoomPlan 산출물을 앱 외부(웹)에서 재표시하는 조건 (App Store 지침 교차).
- CubiCasa 특허 유무 (대표 특허 특정 실패).
- NAVER(DUSt3R)·INRIA(3DGS)·ZInD 상용 라이선스 회신.
- 실캡처 오차 전부 (로그인 벽 — 유료 계정 과제).

## 6. 파일 지도

| 파일 | 내용 |
|---|---|
| `00-report.md/.html` | v1: 경쟁사 공개조사 + 라이선스 전수 + 아키텍처안 |
| `01-blackbox-v2.md/.html` | v2: 포렌식·실측으로 확정한 비공개 구조 |
| `03-license-engineering.md` | **v3: 부품 28개 원문 판정·우회로·협상 창구** |
| `blackbox-forensics/ARTIFACT-FORENSICS.md` | 산출물 포렌식 원본 |
| `blackbox-forensics/prototype/` | 구형 프로토타입 (상대깊이, 참고용) |
| `roomscan/` | **출발 코드**: 스키마·합성·RANSAC·평가·뷰어·테스트 |
| `roomscan/docs/capture-protocol.md` | 촬영·정답 측정 규칙 (이대로 찍을 것) |
| `../DATA-MODEL.md` `../ARCHITECTURE.md` | 기존 설계 계약 (깨지 말 것) |

실제 경로: `roomscan/`은 워크스페이스 루트, 문서는 `gh-pages-report/`(공개본)와 `deliverables/renovation-app/design/roomscan-research/`(사본)에 있다.

## 7. 첫 커맨드

```bash
cd roomscan
python3 -m unittest discover -s tests -v        # 7 tests, 전부 통과해야 시작
python3 scripts/run_synth.py --n 10 --strict    # 베이스라인 재현 (10/10 PASS)
python3 scripts/run_synth.py --n 10 --hard      # 현재 5 PASS / 5 PROVISIONAL 확인
python3 -m http.server 8080                     # localhost:8080/viewer/ 로 실패 지점 확인
```

베이스라인을 **재현한 뒤에** 코드를 고친다. 재현이 안 되면 환경 문제부터(파이썬 3.9, numpy 2.x) 해결한다.
