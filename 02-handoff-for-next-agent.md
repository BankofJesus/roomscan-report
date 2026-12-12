# 다음 코딩 에이전트 핸드오프 팩 — 방 스캔 파이프라인 구현 지시서

> 이 문서를 받은 에이전트는 **리서치를 다시 할 필요 없다.** 아래 사실은 전부 실측/1차 출처 검증 완료. 바로 구현에 들어갈 것. 모르면 "미검증" 목록부터 확인할 것.
> 위치: 본 파일은 `deliverables/renovation-app/design/roomscan-research/`에 있음. 기존 설계 계약: `../DATA-MODEL.md`, `../ARCHITECTURE.md`, `../AI-PIPELINE.md`를 깨지 말 것.

## 0. 한 줄 임무

비LiDAR 폰 비디오/파노라마 → 서버 재구성 → 벽 폴리곤 평면도 → 기존 `DimensionEstimate` 스키마로 적재. 단, 사진 경로는 게이트 DE-1(`photo_photogrammetry` confidence ≤ 0.6, provisional 전용, VerificationTask 강제)을 **절대 완화하지 말 것.**

## 1. 확정 사실 (다시 조사 금지)

### 1.1 경쟁사 내부구조 (포렌식·실측 확정)
- Zillow식 3단 변환: `layout_raw → layout_complete → layout_visible` + 층 스케일 1개. 카메라 높이 정규화 좌표계. (증거: `blackbox-forensics/zind/sample_tour_000/zind_data.json`, sha256 `e457b0f3…`)
- Matterport: chunk/group/sub 청크 메시 + 500k/50k LOD + 2048² 텍스처 아틀라스. 뷰어 기술이니 복제 대상 아님.
- CubiCasa: QA 검수 후 객체그래프 SVG (`Space UUID`, DimensionMark/Wall/Door 분리 레이어). 검수 UX 데이터모델은 이 구조 참고.
- Hover: 특허상 semantic+epipolar+AR스케일+latent prior. **이 경로를 쓰지 말 것** (특허 리스크). 우린 기하+SFM/피드포워드+plane RANSAC.

### 1.2 라이선스 안전 스택 (1차 출처 검증 완료, 상세 `license_report_ko.md`)
| 부품 | 선택 | 라이선스 | 비고 |
|---|---|---|---|
| SfM/MVS | COLMAP | BSD-3 ✅ | 의존성(VLFeat GPL 등) 빌드 감사 필수 |
| 다뷰 재구성 | DA3-BASE / DA3METRIC-LARGE | Apache-2.0 ✅ | DA3-LARGE-1.1은 표기 충돌 → 쓰지 말 것 |
| 단안 깊이(보조) | DA2-Small만 | Apache-2.0 ✅ | DA2 Base/Large는 CC-BY-NC ❌ |
| 평면도 벡터화 | RoomFormer 아키텍처 + 자체 데이터 재학습 | MIT 코드 ✅, 가중치는 자체 학습으로 클린 | 공개 가중치 쓰지 말 것 |
| 시각화 | gsplat | Apache-2.0 ✅ | INRIA 원본 금지 |
| iOS LiDAR | RoomPlan | Apple 약관 ✅ | `CapturedRoom` 스키마 확정 (`../` 00-report §1.5) |
| VGGT | VGGT-1B-Commercial | gated 신청 후 ✅ | 신청 전엔 DA3로 대체 |

**절대 쓰지 말 것**: DUSt3R/MASt3R/CUT3R(CC-BY-NC-SA), SpatialLM(인코더 NC), MapAnything 가중치(CC-BY-NC), UniDepthV2(CC-BY-NC), Fast3R(FAIR NC), CubiCasa5K·ZInD 데이터(CC-BY-NC/학술전용) 학습 투입.

### 1.3 실측 오차 (프로토타입에서 잰 것, 추정 아님)
- DA2 상대깊이 단독: 아핀 보정 후 RMSE 0.28–0.64m, 지평선 밴드 0.137m(Large). **절대 스케일 없음.**
- 프로토타입 직사각형 피트 IoU: **0.62–0.74** (GT 앵커 보정 포함). 벽 오프셋이 네 변으로 뭉개짐 = 상대깊이 프로파일 압축이 병목.
- 교훈 3개: ① RANSAC 교점법은 발산한다 (IoU 0.0 폐기). 직사각형 파라미터 피트로 갈 것. ② yaw는 카메라 헤딩 기준 — 주 벽 방향으로 헤딩 정규화 선행. ③ equirect 통짜 투입 금지, 시점/큐브 분할.

원본 코드·결과: `blackbox-forensics/prototype/floorplan_v3.py`, `prototype-v3-result.json`, `README.md`.

## 2. 구현할 것 (순서대로)

### Task 1 — RoomPlan 경로 (iOS, 최우선, 서버리스)
- `RoomCaptureSession.isSupported`(LiDAR) 분기 → `CapturedRoom` 수신 → walls/doors/windows/openings/floors/objects를 우리 스키마로 매핑.
- 다실 병합은 `CapturedStructure` + continuous/relocalized AR 조건. 실패 시 방 단위로 나눠 적재하고 병합은 서버에서.
- 적재: `DimensionEstimate.method="lidar_scan"`, `Evidence.kind="lidar_scan"`, confidence는 Surface/Object별 `high/medium/low`를 0.9/0.65/0.4로 매핑.
- 수용기준: LiDAR 기기에서 방 1개 스캔→평면도 렌더→`QuoteVersion` provisional 아님 상태까지 통과 (기존 게이트 G2).

### Task 2 — 비LiDAR 파노라마 경로 (서버 배치, 연구형)
- 입력: ARKit/ARCore VIO 비디오 또는 가이드 파노라마. 큐브 분할 → DA3METRIC-LARGE(또는 DA3-BASE) 추론.
- 스케일 앵커 필수: 카메라 높이 입력 UI OR 벽에 댄 스케일 바/마커. 앵커 없으면 적재 거부 (confidence 산출 불가).
- 벡터화: 직사각형 파라미터 피트 (v3 코드 출발점) → 일반 폴리곤은 후순위. Manhattan snap은 헤딩 정규화 후에만.
- 적재: `method="photo_photogrammetry"`, confidence ≤0.6 강제(DE-1), `QuoteVersion.status="provisional"` + `VerificationTask(method=contractor_measure)` 생성.
- 수용기준: 아래 §3 벤치마크 표 통과.

### Task 3 — 검수 UX (품질 상한, MVP부터)
- CubiCasa식: 자동 폴리곤 위에 사람이 벽/문/창을 이동·추가·삭제. 교정 이력을 `Evidence`로 남김.
- QA 통과 시에만 confidence 상향 (0.6 상한은 `contractor_verified` 승격 시에만 해제 — 기존 불변식 DE-3 정합).

## 3. 벤치마크 수용표 (구현 후 반드시 채울 것)

| 케이스 | 입력 | 지표 | 목표 | 현재 실측(프로토타입) |
|---|---|---|---|---|
| 합성 6×4m | equirect + GT앵커 | IoU | ≥0.80 | 0.62 |
| ZInD pano15 | 실파노라마 + GT앵커 | IoU | ≥0.80 | 0.74 |
| ZInD pano12 (L형) | 실파노라마 | IoU | ≥0.70 | 미측정 (다각형 필요) |
| 앵커 없음 | 실파노라마 | 스케일 오차 | 적재 거부 | RMSE 0.28–0.64m 확인 |

목표 미달이면 confidence를 올리지 말고 VerificationTask로 넘길 것. 숫자를 부풀리지 말 것 — 이 프로젝트의 제1원칙은 ARCHITECTURE.md의 "정직성 원칙"이다.

## 4. 금지사항

- NC 라이선스 모델/데이터 투입 (§1.2 금지 목록). 애매하면 쓰지 말고 문서에 "보류"로 남길 것.
- Hover 특허 경로(semantic-epipolar) 복제. 국내 패밀리 존속은 법무 확인 후.
- DE-1 게이트 완화, provisional 견적의 RFQ 발송.
- ZInD/CubiCasa5K 데이터로 학습 (학술/NC). 자체 수집 데이터만.

## 5. 미검증 목록 (구현 중 필요하면 여기서만 확인)

- DA3-LARGE-1.1 라이선스 충돌 (README=CC-BY-NC vs HF=Apache) → 보류 유지
- Pi3·Metric3D 가중치 라이선스 (HF 401)
- 특허 청구항 전문 (USPTO 원본 PDF 필요) — `blackbox-forensics/PATENT-DEEPREAD.md` 참조
- COLMAP 빌드 의존성 GPL 감사 (VLFeat 등)
- 벤더 무계정 실스캔 오차 (로그인 벽 — 유료 계정 과제)

## 6. 파일 지도

| 파일 | 내용 |
|---|---|
| `00-report.md/.html` | v1: 경쟁사 공개조사 + 라이선스 전수 + 아키텍처안 |
| `01-blackbox-v2.md/.html` | v2: 포렌식·실측으로 확정한 비공개 구조 |
| `blackbox-forensics/ARTIFACT-FORENSICS.md` | 산출물 포렌식 원본 (DAM/SVG/JSON 실측) |
| `blackbox-forensics/BLACKBOX-EXPERIMENTS.md` | 통제 실험 원본 (HF Space·로컬 오차표) |
| `blackbox-forensics/prototype/` | **출발 코드** (floorplan_v3.py + 결과 JSON) |
| `blackbox-forensics/test-inputs/` | 테스트 입력 + GT (ZInD 샘플, 합성 방) |
| `../DATA-MODEL.md` `../ARCHITECTURE.md` | 기존 설계 계약 (깨지 말 것) |

## 7. 첫 커맨드

```bash
blackbox-forensics/.venv/bin/python blackbox-forensics/prototype/floorplan_v3.py
# DA3METRIC-LARGE로 교체해 IoU 재측정부터 시작할 것. 목표 §3 표.
```
