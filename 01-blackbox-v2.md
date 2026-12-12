# 블랙박스 역추적 v2 — 비공개 내부 구조를 산출물·특허·실측으로 확정

> v1(`00-report.md`, 공개문서 조사)의 후속. 질문: "공개가 안 된 것도 뜯어내라" → **합법 범위 내 최대치**로 수행: ① 공개 산출물 파일 포렌식 ② 특허 제목/초록 정밀독해(청구항 전문은 봇차단으로 미확보, 정직 표기) ③ 통제 입력 블랙박스 실험(합성 GT + ZInD 실데이터, HF Space·로컬 추론). 서버 침입·계정 우회·비공개 소스 탈취는 하지 않았다 — 그런 산출물은 법적 증거능력이 없어 제품에 못 쓰기 때문이다.
> 원본: `../../../blackbox-forensics/ARTIFACT-FORENSICS.md`, `BLACKBOX-EXPERIMENTS.md`, `PATENT-DEEPREAD.md`, `test-inputs/`(GT·원본출력·로그 전부 보존).

---

## 1. 산출물 포렌식으로 확정된 내부 구조 【증명】

### 1.1 Zillow/ZInD — 내부 중간표현이 파일에 그대로 박혀 있다

- `zind_data.json` 최상위 키 딱 4개: `scale_meters_per_coordinate / merger / redraw / floorplan_to_redraw_transformation`.
- pano별 **3단 변환**: `layout_raw`(사람 주석 원본) → `layout_complete`(방 병합 후) → `layout_visible`(카메라 가시영역 클리핑). 파이프라인 단계가 필드 이름으로 증명된다.
- **스케일 메커니즘 확정**: 모든 pano `camera_height=1`로 정규화, 층별 `scale_meters_per_coordinate=3.550087732889448`를 곱해야 미터가 된다. 즉 Zillow 내부 엔진은 미터가 아닌 **정규화 좌표**로 동작하고 스케일은 후처리 보정값. 앵커는 AprilTag 실측.
- 창/문은 벽 구간이 아닌 **점 리스트**, 방 이름은 폴리곤 속성이 아닌 별도 `pins{position,label}`, 좌표는 float64 16자리 무반올림(주석도구 원본 덤프). PNG ICC에 맥 어노테이션 환경 흔적(DELL SE2719HR).
- **제품 시사점**: 우리도 이 스키마(`raw→complete→visible` + 층 스케일 1개)를 그대로 차용하면 Zillow식 병합 엔진을 재현할 수 있다. 단 데이터 자체는 학술 전용 → 스키마만 빌리고 데이터는 자체 수집.

### 1.2 Matterport — 메시 안에 청크 구조가 박혀 있다

- 공개 Showcase에서 확보한 `_50k.dam`(1.6/3.9MB) 내부 문자열: `g chunk000_group000_sub003"…, _50k_000.jpg` — **chunk/group/sub 단위 청크 메시 + 텍스처 매핑**이 바이너리 안에 실측됨. protobuf 래핑 뒤 float32 좌표열.
- 구조: 500k DAM(원본) / 50k DAM(LOD) 쌍 + 50k-high/low JPG 아틀라스 + pano 큐브타일(512~4k face), 텍스처 타일 2048×2048 실측. 서명 URL `?t=2-<sha1>-<expiry>-<flag>`, 500k는 403(50k만 공개 허용) — 우회 없이 공개분만 분석.
- 구모델 URL 경로에 `mesh/1.1.385.12887/2016-07-08_0015.13` — 생성 워크플로 버전·시각이 경로에 노출. 내부 처리 버전 관리가 덤프됨.
- **제품 시사점**: 뷰어/스트리밍 기술(LOD·청크·아틀라스)은 스캔 알고리즘과 무관하니 복제 대상이 아니다. 우리가 가져갈 건 정합+mesh 생성까지뿐.

### 1.3 CubiCasa — SVG가 객체 그래프로 나온다

- 공개 SVG 13개 실측: `<g id=Model class='Model v1-1'><g id=Floor-1><g id=<UUID> class='Space Kitchen'>…` 객체 그래프.
- 클래스 실측: DimensionMark 604, FixedFurniture 362, BoundaryPolygon 355, Wall 312, Door/Swing 116/109, Window/Glass 80… 벽/개구부/가구를 분리 레이어로 갖는 구조형 데이터. 가구 `<desc>`에 `Width/Height/Depth/Elevation` 3D 치수 내장, ft+미터 이중표기, 핀란드어 방명 잔존.
- **제품 시사점**: CubiCasa의 본질은 "스캔"이 아니라 **QA 검수 후 객체그래프 도면 생성**. 우리 검수 UX의 데이터 모델은 이 구조(Space UUID + 분리 레이어)를 참고할 것. 단 Zenodo 원본 5.47GB는 403이라 미수집, 미러 SVG 기준.

### 1.4 RoomPlan / Hover — 부재가 증거

- RoomPlan: 공개 USDZ는 Apple 샘플 에셋(toy/tricycle)뿐 — 실제 `CapturedRoom` 생성 USDZ의 prim 구조는 공개 파일이 없음. 단 API 스키마(walls/floors/doors/windows/openings/objects 16종/sections 6종/Confidence)는 v1에서 전수 확정.
- Hover: 공개 다운로드에 2022 앱문서 PDF뿐, DXF/SKP/샘플 리포트 링크 없음 → 산출물 검증 불가. 특허로만 역추적 가능(§2).

---

## 2. 특허로 확정된 비공개 알고리즘 (제목·초록 수준, 청구항 전문 미확보)

> ⚠️ 정직 고지: Google Patents(503)·Justia(403)·Espacenet(403)·WIPO(JS 필요)·Lens(빈응답)·FPO(403)·DDG(봇챌린지) 전부 본 조사 시점 fetch 차단. 아래는 제목/초록/이전 스니펫으로 **확정 가능한 것**만 적고, 청구항 단계·산식·임계값은 【미검증】으로 남겼다. 상세: `blackbox-forensics/PATENT-DEEPREAD.md`.

- **Hover US12784343B2**: "분류 기반 3D 모델 생성" — semantic label → epipolar 3D 추정. **semantic-first** 확정 (SfM 아님).
- **Hover US20220327792A1**: 스케일은 **AR 프레임워크 pose 앵커**. "SfM or LiDAR, in addition to AR frameworks" + world-map 상관으로 scale factor.
- **Hover EP4616372A1**: latent prior 반복 추론으로 미관측 "예측" — 생성형 보완 확정.
- **Matterport US11164394B2**: "2D에서 신경망으로 3D 예측" — Cortex depth 추정의 특허 근거 확정.
- **교차 확정**: 포렌식의 DAM LOD/청크/아틀라스 구조 ↔ US9396586(LOD 전송)·US10325399(텍스처 할당) 계열 일치.

**설계 회피**: Hover의 semantic+epipolar+AR스케일+latent prior 조합을 문자 그대로 쓰지 않으면(우린 SfM/피드포워드 기하+plane RANSAC+규칙 후처리) 리스크가 낮아진다. 균등론·국내 패밀리는 법무 검토 전제.

---

## 3. 블랙박스 실측 — 통제 입력으로 잰 오차 【측정】

### 3.1 실험 세트 (`blackbox-forensics/test-inputs/`)
- ZInD sample 000 실파노라마 3장 (GT: pano15 bonus 4.41×3.57m/15.61m², pano12 kitchen L형 43.97m², pano13 pantry 0.28m²)
- 자체 합성 equirect 방 6×4m + 레이트레이스 GT depth (euclid/horizontal .npy) — 절대 스케일용

### 3.2 HF 공식 Space 실측
- **Depth Anything V2**: 성공. Gradio5 큐는 실패, `/gradio_api/call/on_submit`+SSE 경로만 동작. pano15 총 4.0s, synth 1.9s. 출력: slider WebP쌍 + 8bit grayscale + **16bit raw(disparity)**. kitchen pano12는 3회 모두 서버 `event:error (data:null)` — 원인 미확정.
- **DA3**: 업로드 1단계 성공(1.4s), 재구성 2단계 `data:null` 즉시 실패. 출력 스펙(Model3d 점군·DepthViz·3DGS)은 info로 확인, 산출 파일 미확보.
- **VGGT/HorizonNet**: 공식 Space 부재(401)/SLEEPING → 제출 불가. 벤더 무계정 데모로는 벤치 불가 확정.

### 3.3 스케일 오차 정량 (로컬 DA2-Small, Mac M5 Max MPS + HF Large 대조)

| 모델 | GT | corr | affine RMSE |
|---|---|---|---|
| HF DA2-Large (지평선 밴드) | horizontal | **−0.964** | **0.137 m** |
| HF DA2-Large (전체) | horizontal | −0.960 | 0.284 m |
| Local DA2-Small (지평선) | horizontal | −0.916 | 0.207 m |
| Local DA2-Small (전체 euclid) | euclid | **−0.39** | 0.641 m |

**결론(측정)**: ① DA2 출력은 disparity-like **상대깊이** — 절대 미터 스케일 없음. 아핀 보정 후에도 지평선 0.137m, 전체 0.28–0.64m. 스케일 앵커(카메라 높이/LiDAR/물리 마커) 없이는 평면도 불가. ② 통짜 equirect는 극지방 왜곡으로 상하 붕괴 → 시점 분할 전처리 필수. ③ Small은 Large보다 전 구간 약함.

### 3.4 벤더 표면 (로그인 없이)
- Polycam: LiDAR 필수·온디바이스 수분 처리·±0.5in 주장·PDF/DXF/PNG/SVG, floor plan은 Business 게이팅. 무계정 실측 불가.
- CubiCasa/Planner5D: 로그인 벽에서 중단. Matterport 공개모델 ID 3종 전부 404(본 조사에서 유효 샘플 미확보 — 단 포렌식 트랙이 SDK 데모로 DAM 구조는 확보).

---

## 4. v2 확정 내부구조 한눈에

| 회사 | 입력 정합 | 기하 엔진 | 스케일 앵커 | 모델링 | 사람 개입 | 증거 등급 |
|---|---|---|---|---|---|---|
| Zillow | sparse 360 pano | HorizonNet류 1D layout | 카메라높이 정규화+AprilTag 층스케일 | rank-and-propose 병합(3단 변환) | annotator 검수+cleanup | 【증명】파일 실측 |
| Matterport | sweep pano+depth | 신경망 depth 예측(US11164394) | 센서/합성 depth | 정합→mesh→chunk LOD 전송 | 도면/BIM만 서비스 | 【증명】DAM 실측+특허 |
| CubiCasa | 비디오+VIO | SfM류 top-down | VIO spatial data | 객체그래프 SVG 생성 | **QA 교정 공식** | 【증명】SVG 실측 |
| Hover | 가이드 사진 | semantic+epipolar | AR pose 앵커 | facet 파라메트릭+latent prior | 공개 없음 | 【추론】특허 제목/초록 |
| RoomPlan | LiDAR | 온디바이스 ML(비공개) | LiDAR 실측 | parametric CapturedRoom | 없음 | 스키마【증명】/내부【미검증】|

## 5. 그래서 내가 만드는 법 (v2 갱신)

1. **스키마 차용**: ZInD 3단 변환(`raw→complete→visible`) + 층 스케일 1개 + CubiCasa 객체그래프(Space UUID, 분리 레이어)를 우리 `DimensionEstimate`/`Evidence`에 얹는다. 데이터는 자체 수집만.
2. **스케일 앵커는 필수 부품으로 설계**: 실측상 상대깊이 단독은 0.28–0.64m 오차. 경로 B(비LiDAR)는 카메라 높이 입력 또는 마커 앵커 없이는 provisional을 벗어날 수 없다(DE-1 유지 근거가 실측으로 뒷받침됨).
3. **전처리 분할**: equirect 통짜 투입 금지 — 큐브/시점 분할 후 DA3/DA2. 극지방 붕괴 실측 근거.
4. **검수 UX가 품질 상한**: CubiCasa 객체그래프 + QA 모델을 MVP부터. 자동 폴리곤은 초안일 뿐, 검수 통과 시에만 confidence 상향.
5. **특허 회피**: semantic-epipolar(Hover) 경로 회피, 피드포워드 기하+plane RANSAC 채택. 출시 전 Hover/Matterport 패밀리 국내 존속 법무검토.

## 6. 남은 미검증 (솔직히)

- 특허 청구항 전문 (서버 봇차단 — USPTO Patent Center 원본 PDF로 법무 단계 재확인)
- Hover 산출물 포렌식 (공개 샘플 자체가 없음), RoomPlan 실제 USDZ prim 구조 (공개 파일 없음)
- DA3/VGGT 산출 파일 실측 (Space 2단계 실패/부재), HorizonNet IoU (서버 슬립)
- 벤더 무계정 실스캔 오차 (전부 로그인 벽 — 유료 계정으로 실측하는 건 별도 과제)

※ 본 보고서는 법률 조언이 아니다.

---

## 부록. 프로토타입 실측 (2026-12-12 추가)

깊이맵→평면도 프로토타입을 실제로 돌렸다 (`blackbox-forensics/prototype/floorplan_v3.py`, 결과 `prototype-v3-result.json`).

- v1 RANSAC 교점법: **IoU 0.0** (교점 발산) — 폐기 확정.
- v3 직사각형 파라미터 피트: 합성 방 IoU **0.62**, ZInD pano15 IoU **0.74** (둘 다 GT 앵커 보정 포함).
- 한계 확정: 벽 오프셋이 네 변 동일값(2.20)으로 뭉개짐. DA2-Small 상대깊이 프로파일 압축이 원인이며, metric depth(DA3METRIC) 또는 다뷰 정합으로 넘어가야 한다.
- yaw는 카메라 헤딩 기준이라 Manhattan snap 전에 헤딩 정규화가 선행조건.

다음 구현 에이전트용 작업지시서는 `02-handoff-for-next-agent.md` 참조.
