# 방 스캔 → 3D·평면도·치수: 경쟁사 역추적 + 공개모델 라이선스 검증 + 내가 만드는 법

> 작성: 2026-12-11 · 기준: 공식 사이트/헬프센터/GitHub LICENSE·HF 모델카드/Google Patents **1차 출처 직접 fetch**만 "공개"로 표기. 【공개】=1차 출처 확인, 【추론】=특허·출력에서 역추론, 【미검증】=근거 없음/마케팅만 존재.
> 기존 설계 연결: `../DATA-MODEL.md`의 `DimensionEstimate.method` (`photo_photogrammetry | owner_manual | lidar_scan | contractor_verified`), 불변식 DE-1(사진 confidence ≤ 0.6), `../ARCHITECTURE.md` 게이트 G2. 본 보고서는 그 스키마를 깨지 않고 스캔 경로를 추가하는 방법이다.
> 상세 원본 2건: 같은 폴더 `report_hover_matterport_cubicasa.md`(경쟁사 역추적), `license_report_ko.md`(라이선스 전수). 본 문서는 그 합본+내 설계안.

---

## 0. 한 장 요약 (TL;DR)

1. **경쟁사 3사 모두 "사진→SfM→끝"이 아니다.** 공통 구조는 `가이드 캡처 → 카메라 정합(SfM/VIO) → semantic/plane segmentation → 파라메트릭(면/벽) 모델링 → 절대 스케일 앵커 → 규칙 후처리(직각화·층 분리) → (사람 QA)`. 순수 COLMAP+MVS 메쉬만으로는 방 단위 평면도가 안 나온다.
2. **정확도 주장은 전부 조건부다.** Hover 인테리어 "2–5%"는 보험사 전언(방법론 없음), Matterport "1%"는 Pro 센서 전제+폰 스캔 면책 명시, CubiCasa "95–97%"는 공식 "오차 3–5%"의 여집합일 뿐 독립 측정 아님. 【공개】
3. **품질 상한은 사람 QA 오퍼레이션이다.** CubiCasa는 QA 교정을 공식 명시, Matterport 도면/BIM은 6–48h 사람 제작 서비스. 완전 자동은 마케팅 문구와 실제 도면 서비스가 공존한다.
4. **상용 가능한 공개 스택은 좁다.** 안전한 조합: **COLMAP(BSD-3) + DA3 Base/Small/Metric-Large 또는 DA2 Small(Apache) + RoomFormer 아키텍처 재학습(MIT 코드) + gsplat(Apache)**. VGGT는 신청형 `VGGT-1B-Commercial`만 상용. DUSt3R/MASt3R/CUT3R/SpatialLM/MapAnything 가중치/CubiCasa5K/ZInD 데이터는 전부 NC(비상업) — 상용 투입 불가.
5. **내가 만들 경로 (권장 순서):** ① iPhone LiDAR → Apple RoomPlan 온디바이스 (서버 0, 즉시 MVP) ② Android/비LiDAR → VIO 비디오 + 서버 SfM(COLMAP)/DA3 → plane RANSAC → 벽 벡터화 → RoomFormer 스타일 폴리곤 (연구형, 검증 필요) ③ 360 파노라마 → HorizonNet 코드(MIT)+자체 가중치 (Zillow 방식 복제, 데이터 NC 주의).

---

## 1. 회사별 역추적 — 입력 → 알고리즘 → 출력 → 정확도 → 약점

### 1.1 Hover — 사진 몇 장 + semantic facet 파라메트릭 【공개/특허】

- **입력**: 스마트폰 사진. "a few photos", 외부 스캔 5분. **LiDAR 불필요 명시** ("No LiDAR or extra gear needed"). 권장 사진 수의 공식 수치는 없음. 출처: https://hover.to/how-it-works/ , https://hover.to/measurements/ , https://hover.to/interiors/
- **파이프라인 (특허가 가장 구체적)**
  1. 가이드 캡처: 뷰파인더 CV가 촬영 안내+품질 피드백, 이미지쌍 feature correspondence 지표화 — US20210243362A1 https://patents.google.com/patent/US20210243362A1/en
  2. **semantic-first 3D 추정**: ML로 건물 요소 semantic label → **epipolar constraint**로 3D 위치. 고전 SfM feature-matching이 아님 — US12784343B2 https://patents.google.com/patent/US12784343B2/en
  3. **스케일링**: SfM/LiDAR + AR 프레임워크 world-map/pose 상관으로 scale factor — US20220327792A1 https://patents.google.com/patent/US20220327792A1/en
  4. **생성형 prior 보완**: latent space 샘플링으로 미관측 부위 "예측" — EP4616372A1 https://patents.google.com/patent/EP4616372A1/en
  5. 단안 깊이 보정 전제: US20260087658A1 (초록 미fetch)
- **【추론】종합 스택**: 가이드 사진 → AR pose/SfM 정합 → semantic segmentation(지붕/벽/창호/문) → **facet(면) 단위 파라메트릭 모델** → AR world-map 절대 스케일 → learned prior(10M+ 주택 주장)로 미관측 보완 → 면적/길이. COLMAP류 메쉬가 아니라 파라메트릭 건물 모델이 핵심 출력.
- **출력**: 인터랙티브 3D + 측정 목록, PDF/XLS/XML/JSON/ESX/SKP/DWG/DXF. https://hover.to/measurements/
- **정확도**: 인테리어 "Top carriers report measurements within 2–5%" — **보험사 전언 형식, 표본·방법론·독립검증 없음**. 외부 % 수치 없음. https://hover.to/interiors/
- **가격**: 건별. Interior <200sqft $29 / 201–600 $59 / >600 $89; Exterior $59–139; Pro $999/yr, Business $2,999/yr. 공개 REST API 확인 실패. https://hover.to/pricing/
- **약점/리스크**: prior 보완 구간은 "측정"이 아닌 "예측"인데 마케팅은 측정으로 표기. AR pose 드리프트 시 전역 스케일 오차. 인테리어 재구성 방식은 블랙박스, human QA 여부 공개 없음. 사진 기반 치수 특허 19건 보유 → 인테리어 진입 시 Hover 포트폴리오 사전 검토 권장. 【추론】

### 1.2 Matterport Cortex AI — sweep depth + 정합 + mesh, 도면은 사람 서비스

- **입력**: Pro3/Pro2 LiDAR(±20mm@10m, 1.5M pts/scan, $1,995), 360 카메라(Ricoh Theta Z1 등), iOS/Android 폰(LiDAR 유무 무관). 삼각대 sweep 방식. https://matterport.com/pro3 , https://matterport.com/plans
- **핵심 정의 (Hybrid Depth)**: iPhone LiDAR는 **"narrow horizontal band만 실제 depth, 나머지 synthesized"**. 비LiDAR 폰/360은 **전부 Cortex 딥러닝 depth 추정**. 출처: https://matterport.com/add-ons/matterpak
- **파이프라인 【공개+추론】**: ① 위치마다 파노라마+depth(센서/신경망; US11164394B2 "2D 이미지에서 neural network로 3D 예측") ② Capture App 실시간 spatial alignment + 클라우드 스캔 간 정합 ③ point cloud → mesh (MatterPak OBJ = Dollhouse 뷰 원본이라 공식 명시) ④ 파노라마 텍스처 투영 ⑤ flat surface 식별+결측 보완(US9953111B2) + Property Intelligence 자동 치수. 공식 설명: https://matterport.com/cortex-ai , 특허 https://patents.google.com/patent/US11164394B2/en , https://patents.google.com/patent/US9953111B2/en
- **정확도 주장의 실체**: MatterPak XYZ "within 1% of reality" — 단 FAQ 면책: **합성/Hybrid depth 소스에는 정확도 보장 없음 ("does not guarantee the accuracy")**. 즉 1%는 Pro 전제. 도면은 "approximate". https://matterport.com/add-ons/matterpak , https://matterport.com/schematic-floor-plans
- **2D 도면/BIM은 자동 아님**: Schematic Floor Plan $14.99, 배송 6–48h; BIM LOD200 "2 business days". 【추론】사람이 그리는 drafting 서비스. https://matterport.com/bim
- **가격/API**: 구독 중심 + 건별 부가(MatterPak $59, Sketch $30~). 공개 SDK/API 포털 존재하나 Standard는 유료 별도, Enterprise 전체 제공. https://matterport.com/developers
- **약점**: ±20mm는 센서 스펙이지 전역 정합 후 오차 아님. 폰 스캔 품질 = 단안 depth 네트워크 품질에 종속인데 "dimensionally-accurate" 마케팅과 면책이 공존. depth 네트워크·정합·치수 산출식은 블랙박스.

### 1.3 CubiCasa — 비디오+VIO → top-down 벽선 + ML + **사람 QA (공식)**

- **입력**: **비디오 워크스루 + spatial/location 데이터**. 그래서 일반 비디오/360 사진으로는 불가라고 명시. 촬영: 가슴 높이 약간 아래, 방당 15–20초. https://help.cubi.casa/en/articles/3352314-frequently-asked-questions-scanning-and-floor-plans , https://help.cubi.casa/en/articles/6662275-best-scanning-practices
- **LiDAR 근거 없음** 【미검증】: iOS/Android 광범위 지원 + "spatial data"만 존재. 【추론】ARKit/ARCore VIO pose + SfM. "벽-바닥 접합부를 LiDAR로 스캔"이라는 보조 설명은 공식 문서에 없음 — 보조 리포트의 서술이 과장된 것.
- **파이프라인 【공개】**: "We detect the rooms automatically… **Our human QA team verifies these predictions and corrects any errors**" — human-in-the-loop 공식 명시. 면적은 다각형 꼭짓점 좌표 계산. 층 분리 규칙(10ft 미만 동일 층) 공개. https://help.cubi.casa/en/articles/8078264-how-are-the-areas-of-rooms-calculated
- **정확도 "95–97%"의 정체**: 공식 FAQ는 "**error margin around 3%–5%**". 95–97%는 그 여집합일 뿐 독립 측정 아님 【추론/미검증】. 오차 정의(면적인지 선형인지, 표본) 없음. QA 포함 최종값이라 스캔 품질에 민감하다고 FAQ 자체 고지.
- **출력/가격**: 2D 평면도+GLA(ANSI Z765) 본업, 3D는 별도 제작상품(매치율 ~80% 자체 고지, "not on our roadmap"인 showcase와 구분). MLS 채널 Lite $0 / Plus $11.25 / Plus 3D $48.75. 특허 0건 — 핵심 자산은 QA 오퍼레이션. https://armls.com/cubicasa
- **CubiCasa5K 데이터셋**: 5,000개 평면도 이미지, 80+ 카테고리, polygon annotation. **라이선스 CC BY-NC 4.0** → 상업 학습 불가. https://github.com/CubiCasa/CubiCasa5K , https://raw.githubusercontent.com/CubiCasa/CubiCasa5K/master/LICENSE . 주의: 이건 **그려진 평면도를 읽는** 데이터셋이지 스캔 앱 알고리즘 성능과 무관.

### 1.4 Zillow 3D Home / ZInD — 360 파노라마 → 레이아웃 → 평면도 (논문·데이터 공개)

- **데이터셋 실물**: 67,448 파노라마, 1,575채, 방 레이아웃+창/문/개구부(W/D/O) 박스+병합 레이아웃+카메라 포즈+최종 2D 평면도. Primary(방 전체 best view)/Secondary 파노라마 구분, opening은 큰 방을 나눈 인공 구성 후 제거. https://github.com/zillow/zind (README "Data Overview")
- **캡처**: 방마다 상용 360 카메라(Ricoh Theta V/Z1)+iPhone, 20개 도시 사진작가. 희소(sparse) 캡처.
- **【추론】파이프라인 구조** (데이터셋 구조에서 역추론): 파노라마 1장 → 바닥-벽/천장-벽 경계+모서리 검출(HorizonNet 계열 1D 표현) → 방 폴리곤+스케일 → W/D/O 표시 → 방들을 합쳐(merged layout) 평면도. 실제 Zillow 프로덕션 코드·가중치는 비공개이나, ZInD가 HorizonNet 평가셋으로 쓰인다는 것 자체가 이 계열임을 시사: https://github.com/sunset1995/HorizonNet
- **라이선스**: 코드 Apache-2.0, **데이터는 학술 전용** ("not licensed for commercial purposes", Bridge 등록+수동 심사, 상용은 별도 협의). https://github.com/zillow/zind , https://bridgedataoutput.com/zillowterms
- **약점**: 360 카메라 필수. 가구 있는 실스캔·다실 확장에 단일 파노라마 한계. 학습 데이터 자체를 상용으로 못 씀 → 한국형 자체 데이터 수집이 전제.

**ZInD 논문이 밝힌 실제 annotation 파이프라인 【공개】** (프로덕션 3D Home의 학술 원형): ① upright 정렬(vanishing line) ② HorizonNet+YOLO류 자동 사전라벨 → annotator 검증/직접 지정 ③ W/D/O snap + rank-and-propose(교차 최소화·loop closure·semantic alignment·axis 정렬)로 room merging → opening graph 병합 → polygon simplification ④ 사람 cleanup(벽 grouping·orientation·라벨·누락 공간 추가) ⑤ secondary panorama는 LayoutLoc(코너+W/D로 pose 3-DoF 탐색·scoring, 평균 오차 ~8.5cm)로 localize. 즉 Zillow조차 **fully automatic이 아니라 human-in-the-loop + 자동보조**이며, 핵심 툴은 "법적 사유로 공개 불가"라고 논문에 명시. https://github.com/zillow/zind , https://openaccess.thecvf.com/content/CVPR2021/papers/Cruz_Zillow_Indoor_Dataset_Annotated_Floor_Plans_With_360deg_Panoramas_and_CVPR_2021_paper.pdf
**HorizonNet 실측 경고**: ZInD 재학습 공식모델도 Manhattan post-processing을 켜면 2DIoU 89.80→68.48로 붕괴 — raw 1D 예측은 강하나 polygon rectification이 실전 병목. https://raw.githubusercontent.com/sunset1995/HorizonNet/master/README_ZInD.md
**데이터 수치 주의**: 논문판 1,524채/71,474장 vs 현재 README판 1,575채/67,448장(primary 33,210+secondary 34,238) — 인용은 README판 권장(README가 명시). https://github.com/zillow/zind

### 1.5 Apple RoomPlan (+ magicplan/Canvas/Polycam 생태계)

- **메커니즘 【공개】**: LiDAR 탑재 iPhone/iPad에서 온디바이스로 벽/문/창/개구부/바닥/가구 객체를 인식해 구조화된 방 모델(`CapturedRoom`: walls, doors, windows, openings, floors, objects, sections) 제공, USDZ export. 서버 불필요. https://developer.apple.com/documentation/roomplan , https://developer.apple.com/documentation/roomplan/capturedroom
- **전제**: LiDAR 기기 필수(iPhone Pro/iPad Pro 계열), iOS 16+. 비LiDAR 폰·Android·웹 불가.
- **생태계 검증 【공개】** (RoomPlan 사용 여부를 공식 명시한 앱은 사실상 없음 — 전부 자체 엔진 병행이거나 비공개):
  - **magicplan**: LiDAR+수동/레이저 혼합, 내장 estimating(개인 단가표→스케치 면적 자동 수량)+Scope of Work+Xactimate export가 핵심. 과금 project credit(월 최소 10). 구체 $ 단가는 JS 로딩으로 미확보. https://magicplan.app/pricing
  - **Twindo(구 Canvas, Occipital)**: LiDAR point cloud 업로드 → AI+**expert human modelers 검토**해 네이티브 CAD/BIM 납품. "up to 99%" + human review 명시. $0.26/sqft급 과금. https://canvas.io/pricing
  - **Polycam**: 온디바이스 즉시 2D+3D floor plan, **±0.5 inch 주장**(공식 FAQ, 단 "복잡한 공간에선 넓어짐" 단서 — RoomPlan 스펙이 아닌 Polycam 자체 주장), PDF/DXF/SVG/ESX export, Business $400/yr/user. https://poly.cam/floor-plan-creator , https://poly.cam/pricing
  - **Planner5D Property Scan**: LiDAR/Android AR 양쪽, PDF/DXF+3D tour. https://planner5d.com/property-scan
  - **RoomSketcher FloorCapture**: 온디바이스 AI 생성 명시, 베타 초대제, credit 과금. https://www.roomsketcher.com/floorcapture/
  - 차별화 3갈래: 온디바이스 즉시성(Polycam) / human 납품품질(Twindo) / 견적스코프 연동(magicplan). RoomPlan은 (1)의 부품으로 숨어 있다. 【분석】
- **약점**: Apple 생태계 락인. 다실 병합·복층은 앱이 직접 처리해야 함(RoomPlan은 방 단위 + story/section 제공 수준). 스케일 정확도는 LiDAR 등급이라 비LiDAR 경로보다 압도적으로 유리.

### 1.6 비교표

| 항목 | Hover | Matterport Cortex | CubiCasa | Zillow (ZInD 계열) | Apple RoomPlan |
|---|---|---|---|---|---|
| 입력 | 사진 소수, LiDAR 불필요 표방 | sweep 파노라마+depth (Pro/360/폰) | 비디오+VIO pose | 360 파노라마 (방마다) | LiDAR 폰 스캔 |
| 핵심 | semantic+epipolar, facet 파라메트릭, AR 스케일, prior | depth(센서/추정)+정합+mesh+텍스처 | top-down 벽선+ML+사람 QA | 경계/모서리 검출→방 합치기 | 온디바이스 LiDAR+Apple ML |
| 2D 평면도 | 인테리어 제품군(블랙박스) | 자동 아님, 유료 도면 서비스 | 본업, 자동+QA 24h | 본업 (프로덕션 비공개) | 방 모델에서 앱이 유도 |
| 정확도 주장 | 2–5% (보험사 전언) | 센서 ±20mm, XYZ 1%(Pro 전제, 폰 면책) | 오차 3–5% (QA 포함) | 논문 평가셋 수준 | LiDAR 등급 (기기 의존) |
| Human QA | 공개 없음 | 도면/BIM만 | **QA 교정 공식** | annotation pipeline에 human-in-loop | 없음 (기기 내) |
| 특허 | 19건 (semantic/스케일/prior) | 72건 (depth 예측·mesh) | 0건 | — | Apple 내부 |

---

## 2. 리버스엔지니어링 종합 — 세 회사가 공통으로 덧댄 것

순수 SfM+MVS 메쉬만으로는 방 평면도가 안 나오는 이유와, 각 회사의 우회법:

1. **Semantic/plane segmentation이 필수.** 메쉬는 지저분하다. 벽 평면을 RANSAC/학습으로 뽑고 파라메트릭(면·벽 폴리곤)으로 바꿔야 치수가 안정된다. (Hover facet, Matterport flat-surface 특허, CubiCasa top-down 벽선 — 셋 다 이 단계 존재)
2. **절대 스케일 앵커가 별도 과제.** 사진측량 결과는 스케일까지 정해지지 않는다. Hover는 AR world-map pose, Matterport는 센서 depth, CubiCasa는 VIO spatial data로 앵커를 얻는다. 앵커 없으면 "모양은 맞는데 치수가 틀린" 모델이 된다.
3. **규칙 후처리.** 직각화(Manhattan snap), 층 분리, opening 제거 같은 규칙이 없으면 폴리곤이 현실과 어긋난다.
4. **미관측 보완은 prior 또는 사람.** Hover는 생성형 prior, CubiCasa/Matterport 도면은 사람. 완전 자동 + 완전 측정이라는 주장은 셋 다 성립하지 않는다.
5. **정확도 표기는 조건 분리가 생명.** 기기(LiDAR/비LiDAR)·경로(자동/QA)·지표(면적/선형)별로 나눠 표기하지 않으면 마케팅 분쟁이 된다. 본 앱 설계의 `DimensionEstimate.method` + DE-1(사진 ≤0.6) 게이트가 정확히 이 분리 장치다. 【기존 설계 정합】

---

## 3. 공개 모델·도구 라이선스 전수표 (1차 출처 검증)

> 원칙: 코드 라이선스 ≠ 가중치 라이선스. 크기·버전마다 다르다. 아래는 GitHub LICENSE 원문 + HF `cardData.license`로 확인한 것만 ✅/❌ 표기. 상세 인용은 `license_report_ko.md` 참조.

| 도구 | 코드 | 가중치/데이터 | 상용 | 검증 출처 |
|---|---|---|---|---|
| COLMAP | BSD-3 (new BSD) | 없음(알고리즘) | ✅ | https://github.com/colmap/colmap/blob/main/LICENSE |
| HorizonNet | MIT | ⚠️ 학습데이터 약관 전이 (ZInD 가중치는 상용 불가 취급) | ⚠️ 코드만 | https://raw.githubusercontent.com/sunset1995/HorizonNet/master/LICENSE |
| RoomFormer | MIT | ⚠️ 별도 라이선스 없음+학습데이터(Structured3D/SceneCAD) 조건 가능 | ⚠️ 코드만, 재학습 권장 | https://github.com/ywyue/RoomFormer/blob/main/LICENSE |
| Depth Anything V2 Small | Apache-2.0 | **Apache-2.0** | ✅ | HF `depth-anything/Depth-Anything-V2-Small` |
| Depth Anything V2 Base/Large (relative) | Apache-2.0 | **CC-BY-NC-4.0** | ❌ | HF `...-V2-Base`, `...-V2-Large` |
| Depth Anything V2 Metric (Indoor 등, -hf 변환본) | Apache-2.0 | Apache-2.0 표기 | ✅ (교차확인 권장) | HF API search |
| DA3-SMALL (0.08B) / DA3-BASE (0.12B) | Apache-2.0 | **Apache-2.0** | ✅ | https://github.com/ByteDance-Seed/Depth-Anything-3/blob/main/LICENSE ; HF `DA3-SMALL`, `DA3-BASE` |
| DA3METRIC-LARGE / DA3MONO-LARGE (0.35B) | Apache-2.0 | **Apache-2.0** | ✅ | HF `DA3METRIC-LARGE`, `DA3MONO-LARGE` |
| DA3-LARGE-1.1 | Apache-2.0 | ⚠️ **충돌**: README 표=CC-BY-NC vs HF API=Apache | ⚠️ 보류 | https://github.com/ByteDance-Seed/Depth-Anything-3 ; HF `DA3-LARGE-1.1` |
| DA3-LARGE(구) / DA3-GIANT(-1.1) / NESTED-GIANT-LARGE | Apache-2.0 | **CC-BY-NC-4.0** | ❌ | HF `DA3-GIANT` 등 |
| VGGT 원본 (facebook/VGGT-1B) | Meta 맞춤형 연구 라이선스 | cc-by-nc-4.0 | ❌ | https://github.com/facebookresearch/vggt/blob/main/LICENSE.txt |
| VGGT-1B-Commercial | 상용 허용 개정 (군사 제외) | **상용 허용, gated 신청폼** | ✅ 신청 후 | https://huggingface.co/facebook/VGGT-1B-Commercial (README 2025-07-29 고지, 성능 유사) |
| DUSt3R / MASt3R / CROCo / CUT3R | **CC-BY-NC-SA 4.0** | 동일 | ❌ | https://github.com/naver/dust3r/blob/main/LICENSE 등 |
| Fast3R | FAIR Noncommercial | 동일 | ❌ | https://github.com/facebookresearch/fast3r/blob/main/LICENSE |
| StreamingVGGT | LICENSE 없음 | CC-BY-NC + VGGT 파생 | ❌ | https://github.com/wzzheng/StreamVGGT |
| MapAnything | Apache-2.0 | **CC-BY-NC-4.0** (facebook/map-anything) | ❌ 가중치 | 코드 https://github.com/facebookresearch/map-anything/blob/main/LICENSE ; HF API |
| Pi3 (yyfz) | BSD-3-Clause | ⚠️ HF 카드 401 미검증 | ⚠️ 보류 | https://github.com/yyfz/Pi3/blob/main/LICENSE |
| SpatialLM | 인코더 NC 상속 (1.0 SceneScript / 1.1 Sonata, 둘 다 CC-BY-NC) | 사실상 CC-BY-NC 전체 | ❌ | https://github.com/manycore-research/SpatialLM |
| Metric3D v2 | BSD-2-Clause | ⚠️ 공식 HF 카드 없음 | ⚠️ 보류 | https://github.com/YvanYin/Metric3D/blob/main/LICENSE |
| UniDepthV2 | **CC-BY-NC-4.0** | 동일 | ❌ | https://github.com/lpiccinelli-eth/UniDepth/blob/main/LICENSE |
| CubiCasa5K | **CC-BY-NC-4.0** (데이터/코드 구분 없음) | 동일 | ❌ | https://github.com/CubiCasa/CubiCasa5k/blob/master/LICENSE |
| ZInD | Apache-2.0 | 데이터 **학술 전용** | ❌ 데이터 | https://github.com/zillow/zind ; https://bridgedataoutput.com/zillowterms |
| RoomPlan | Apple Developer 약관 (SDK) | 가중치 없음 | ✅ Apple 한정 | https://developer.apple.com/documentation/roomplan |
| 3DGS 원본 (INRIA) | 연구/비상업, 사전 서면동의 필수 | — | ❌ 동의 없이 | https://github.com/graphdeco-inria/gaussian-splatting/blob/main/LICENSE.md |
| gsplat (Nerfstudio) | Apache-2.0 | — | ✅ | https://github.com/nerfstudio-project/gsplat/blob/main/LICENSE |
| SceneScript (참고) | CC-BY-NC-4.0 | 동일 | ❌ | https://github.com/facebookresearch/scenescript/blob/main/LICENSE |

**보조 리포트와의 차이 (정정)**: ① CubiCasa 스캔이 "폰을 벽-바닥 선에 비추는 LiDAR 스캔"이라는 서술 — 근거 없음(비디오+VIO가 공식). ② "CubiCasa 정확도 95–97% 자체 발표" — 원출처는 오차 3–5% FAQ. ③ DA3는 "작은 모델과 Metric-Large만 Apache"가 아니라 Small/Base/Metric/Mono가 Apache, Large-1.1은 표기 충돌로 보류. ④ ZInD "공개 데이터" — 코드는 Apache이나 데이터는 학술 전용이라 상용 학습 불가.

**미검증/재확인**: DA3-LARGE-1.1 충돌, DA2 Metric 원본 체크포인트 교차검증, Pi3·Metric3D 가중치, FloorFormer/MonteFloor/Point2Plan/SVG-Floorplan 원본 repo, RoomFormer/HorizonNet 가중치의 데이터 약관 전이 범위, COLMAP 빌드 의존성(VLFeat GPL 등) 감사. 본 표는 법률 조언이 아니다.

---

## 4. 최신 재구성 기술 지형 (2024–26) — 무엇을 노릴 것인가

> 이 장은 보조 리포트 체크리스트 + 라이선스 검증 결과에서 확정 가능한 범위만 정리. 세부 벤치마크 수치는 원논문/HF 카드 재확인이 필요해 "미검증"으로 남긴 부분은 명시한다.

- **Feed-forward 다뷰 재구성 세대**: DUSt3R → MASt3R → VGGT(CVPR2025 Best Paper) → DA3(포즈 정확도에서 VGGT 대비 우위 주장, HF 카드 표기)/MapAnything/Pi3/CUT3R. 입력은 포즈 없는 사진/비디오 묶음, 출력은 카메라+깊이+포인트맵(+GS). **단, 상용 라이선스 필터 후 남는 후보는 DA3 Base/Small/Metric, VGGT-Commercial, (확인 후) Pi3뿐.** 나머지 최고성능 모델들은 NC라 프로토타입 비교용으로만 쓴다.
- **단안 메트릭 깊이**: DA3METRIC-LARGE(Apache)가 상용 후보. 스케일 앵커가 없는 경로에서 "대략 맞는 치수"를 만들 때 필수 부품이나, 오차가 그대로 치수 오차가 됨 — 단독으로 계약 치수를 만들면 안 됨(DE-1 게이트 유지).
- **파노라마 레이아웃**: HorizonNet(MIT 코드) 계열이 표준. 360 1장으로 방 폴리곤 추정. 가중치는 NC 데이터 전이 문제로 자체 학습 필요.
- **포인트클라우드→평면도**: RoomFormer(MIT 코드, CVPR2023)가 가장 직접적. 입력 top-down density map → 방 다각형(+문/창 확장). SpatialLM은 적합성 최상이지만 인코더 NC로 상용 불가 → 인코더 교체 재학습 또는 협상 전까지 보류.
- **시각화**: 3DGS 원본(INRIA) 상용 불가 → **gsplat(Apache)**. VGGT/DA3가 COLMAP 포맷 export를 공식 지원해 gsplat 연동이 수월.
- **속도·메모리 실측 한계 【공개】**: VGGT 10프레임 H100 0.2초(+BA 1.8초)이나 300프레임 클립서 피크 72.3GiB — 방 전체 비디오를 통짜로 넣으면 안 되고 키프레임 청크 필수. https://arxiv.org/abs/2503.11651 , https://arxiv.org/abs/2605.08371
- **실내 포즈 벤치 (DA3 논문 Table 2)**: 7Scenes AUC@3 DA3 28.5 / π³ 25.5 / VGGT 23.9; ScanNet++ DA3 85.0 / VGGT 62.6. 단 DA3 초록·본문 개선율 표기 불일치 — 방향만 신뢰. https://arxiv.org/abs/2511.10647
- **단안 metric 오차 현실**: Jetson 벤치서 최고 단안모델 AbsRel ~12% vs 스테레오 0.3–0.7% — 4m 벽이면 ±20–60cm급. 단독으로 계약 치수 불가, 앵커+다뷰 정합 전제. https://arxiv.org/abs/2610.27199
- **RoomFormer 도메인갭 경고**: SceneCAD IoU 91.7이나 Structured3D 학습→SceneCAD 평가 시 74.0 급락. 한국 아파트 문법(벽식·발코니 확장) 실데이터 fine-tune 없이는 90%대 기대 금지. https://arxiv.org/abs/2211.15658
- **LiDAR 실측**: iPhone 12 Pro LiDAR 소형물 ±1cm, 대형 절벽모델 ±10cm (Sci Rep). 단 제품 오차는 센서가 아니라 벽/문 인식·병합 오류가 지배. https://www.nature.com/articles/s41598-021-01763-9
- **Android**: ARCore Depth API 최적구간 0.5–~5m, ToF 없으면 드리프트. https://developers.google.com/ar/develop/depth
- **GPU 원가 추정 【추론】**: 피드포워드 청크추론 수초~수십초 → H100급 $3/hr 환산 $0.01–0.08/스캔. COLMAP은 수분~십수분 → $0.1–1.0/스캔. 단가 출처: https://www.runpod.io/pricing , https://lambda.ai/pricing
- **경쟁 가격 스냅샷 (2026말 조회)**: Polycam Business $400/yr/user, Planner5D Premium $59.99/yr·Pro $399.99/yr, magicplan project당 $40급 과금 구조. https://poly.cam/pricing , https://www.planner5d.com/pricing , https://www.magicplan.app/pricing
- **리노베이션 차별점**: 미국은 Xactimate 연동이 표준이나 한국엔 없음 → DXF/PDF실측도+엑셀 물량산출+한국형 단가표 견적 자동생성이 차별화 축. 【추론】

---

## 5. 내가 만드는 법 — 아키텍처안 (기존 설계에 끼우는 방식)

### 5.1 세 경로 (우선순위 순)

**경로 A — LiDAR iPhone: RoomPlan 온디바이스 (MVP 본진)**
```
[iPhone LiDAR] → RoomPlan CapturedRoom (walls/doors/windows/openings/floors/objects)
→ 앱 내 편집/병합 → USDZ + 자체 JSON → 서버: DimensionEstimate(method=lidar_scan) 승격, Evidence(kind=lidar_scan)
```
- 서버 GPU 0. 정확도 상한은 LiDAR 등급. 기존 스키마의 `lidar_scan` method가 이미 존재 → **스키마 변경 없이 연결 가능**.
- 한계: LiDAR 기기 보급률, Android 없음, 다실 병합은 앱 책임.
- 근거: https://developer.apple.com/documentation/roomplan/capturedroom

**경로 B — 비LiDAR (Android 포함): VIO 비디오 → 서버 재구성 (연구형 트랙)**
```
[앱: ARKit/ARCore VIO 비디오 + pose, 또는 가이드 사진]
→ 서버: COLMAP SfM (카메라+희소 PC) 또는 DA3-BASE/VGGT-Commercial (포즈+깊이+PC)
→ plane RANSAC + Manhattan snap → 벽 폴리곤 벡터화
→ (후순위) RoomFormer 아키텍처 자체 데이터 재학습으로 폴리곤 정제
→ DimensionEstimate(method=photo_photogrammetry, confidence ≤ 0.6 — DE-1 유지)
```
- 라이선스 안전 조합: COLMAP BSD + DA3 Apache 가중치. VGGT는 Commercial 신청 후.
- 필수 검증: 한국 아파트 실스캔으로 오차 측정(면적/선형, 기기별). Hover/CubiCasa식 QA 오퍼레이션을 얹기 전에는 "provisional" 견적 + VerificationTask(시공사 실측) 게이트가 본진 (기존 ARCHITECTURE G2 정합).
- 비용 구조: 스캔당 GPU 수십 초~수 분급 추정치이나 정확한 단가는 서버 실측 전까지 미검증 — 파일럿에서 계측할 것.

**경로 C — 360 파노라마: Zillow 방식 복제**
```
[360 카메라 또는 폰 파노라마] → HorizonNet 계열 (MIT 코드 + 자체 가중치 학습)
→ 방 폴리곤 + W/D/O → 다실 병합 → 평면도
```
- ZInD 데이터는 학술 전용이라 학습에 못 씀 → 자체 360 데이터 수집이 전제. 당장 시작하기엔 데이터 비용이 큼. 후순위.

### 5.2 단계별 MVP

| 단계 | 할 것 | 산출 | 게이트 |
|---|---|---|---|
| M-A (즉시) | RoomPlan 캡처+편집+USDZ/JSON 업로드, `lidar_scan` Evidence 연결 | LiDAR 유저 즉시 치수·평면도 | 없음 (기기 등급) |
| M-B1 | 비LiDAR 가이드 비디오 (VIO pose 포함) 수집 파이프라인 + 서버 COLMAP/DA3 배치 | PC+카메라, 실험실 오차 리포트 | DE-1 ≤0.6 유지, provisional 전용 |
| M-B2 | plane RANSAC+직각화+벽 벡터화, 사람 검수 UX (CubiCasa QA 모델) | 방 폴리곤+치수, QA 교정 이력 | QA 통과 시에만 confidence 상향 |
| M-B3 | 자체 스캔 데이터 축적 → RoomFormer 재학습 | 자동 폴리곤 품질 개선 | 데이터 라이선스 클린룸 자체 수집만 |
| M-C | 360 파노라마 경로 (데이터 확보 후) | Zillow식 평면도 | 자체 데이터 전제 |

### 5.3 정확도·표기 원칙 (경쟁사 역추론의 교훈)

- 기기/경로/지표별로 오차를 분리 표기: `lidar_scan` ≠ `photo_photogrammetry` ≠ `contractor_verified`. 면적 %와 선형 %를 섞지 않는다.
- "예측" 구간(prior 보완, 미관측 facet)은 측정과 분리해 `confidence`에 반영. Hover의 실수를 반복하지 않는다.
- 자동 결과가 게이트 미만이면 기존 설계대로 `provisional` + VerificationTask 강제. QA 인력은 MVP 초기부터 ROI가 가장 높은 품질 투자(CubiCasa/Matterport 도면 서비스가 증명).

### 5.4 특허 리스크

- Hover: semantic+epipolar/AR 스케일링/생성형 prior 19건. 사진 기반 치수 측정을 제품화하면 충돌 가능 — 진입 전 Hover 포트폴리오 정밀 검토 권장. 【추론】
- Matterport: depth 예측·mesh 72건. dollhouse/mesh 표현을 그대로 복제하면 주의.
- CubiCasa: 특허 0건. 대신 QA 오퍼레이션이 모방 장벽.

---

## 6. 출처 목록 (핵심)

**경쟁사·특허**
- Hover: https://hover.to/how-it-works/ , https://hover.to/measurements/ , https://hover.to/interiors/ , https://hover.to/pricing/ ; 특허 https://patents.google.com/patent/US12784343B2/en , https://patents.google.com/patent/US20220327792A1/en , https://patents.google.com/patent/US20210243362A1/en , https://patents.google.com/patent/EP4616372A1/en
- Matterport: https://matterport.com/cortex-ai , https://matterport.com/pro3 , https://matterport.com/add-ons/matterpak , https://matterport.com/schematic-floor-plans , https://matterport.com/bim , https://matterport.com/developers ; 특허 https://patents.google.com/patent/US11164394B2/en , https://patents.google.com/patent/US9953111B2/en
- CubiCasa: https://help.cubi.casa/en/articles/3352314-frequently-asked-questions-scanning-and-floor-plans , https://help.cubi.casa/en/articles/6662275-best-scanning-practices , https://help.cubi.casa/en/articles/8078264-how-are-the-areas-of-rooms-calculated , https://armls.com/cubicasa ; 데이터셋 https://github.com/CubiCasa/CubiCasa5K
- Zillow/ZInD: https://github.com/zillow/zind , https://openaccess.thecvf.com/content/CVPR2021/papers/Cruz_Zillow_Indoor_Dataset_Annotated_Floor_Plans_With_360deg_Panoramas_and_CVPR_2021_paper.pdf , 약관 https://bridgedataoutput.com/zillowterms
- Apple RoomPlan: https://developer.apple.com/documentation/roomplan , https://developer.apple.com/documentation/roomplan/capturedroom

**모델·라이선스 (1차)**
- COLMAP https://github.com/colmap/colmap/blob/main/LICENSE · HorizonNet https://github.com/sunset1995/HorizonNet · RoomFormer https://github.com/ywyue/RoomFormer/blob/main/LICENSE
- Depth Anything V2 https://github.com/DepthAnything/Depth-Anything-V2/blob/main/LICENSE , HF https://huggingface.co/depth-anything/Depth-Anything-V2-Small (Base/Large는 cc-by-nc-4.0)
- DA3 https://github.com/ByteDance-Seed/Depth-Anything-3/blob/main/LICENSE , HF depth-anything/DA3-SMALL·DA3-BASE·DA3METRIC-LARGE (apache-2.0), DA3-GIANT (cc-by-nc-4.0), DA3-LARGE-1.1 (충돌)
- VGGT https://github.com/facebookresearch/vggt/blob/main/LICENSE.txt , 상용 https://huggingface.co/facebook/VGGT-1B-Commercial
- DUSt3R/MASt3R https://github.com/naver/dust3r/blob/main/LICENSE · CUT3R https://github.com/CUT3R/CUT3R/blob/main/LICENSE · Fast3R https://github.com/facebookresearch/fast3r/blob/main/LICENSE
- MapAnything https://github.com/facebookresearch/map-anything/blob/main/LICENSE (가중치 cc-by-nc-4.0) · Pi3 https://github.com/yyfz/Pi3/blob/main/LICENSE · SpatialLM https://github.com/manycore-research/SpatialLM · UniDepth https://github.com/lpiccinelli-eth/UniDepth/blob/main/LICENSE · Metric3D https://github.com/YvanYin/Metric3D/blob/main/LICENSE
- gsplat https://github.com/nerfstudio-project/gsplat/blob/main/LICENSE · 3DGS 원본 https://github.com/graphdeco-inria/gaussian-splatting/blob/main/LICENSE.md

## 7. 미검증 목록

- Hover 인테리어 재구성 방식·권장 사진 수·공개 API·외부 정확도 수치 / Matterport Cortex 네트워크·정합 세부 / CubiCasa LiDAR 여부(근거 없음)·소매가격·CubiCasa5K 논문 서지 ID
- Zillow 프로덕션 3D Home 내부 알고리즘(비공개) — 본 보고서는 ZInD 데이터 구조からの 역추론까지만
- RoomPlan 생태계 앱(magicplan/Canvas/Polycam)별 정확도·가격 전수 검증 미실시
- DA3-LARGE-1.1 라이선스 충돌, Pi3/Metric3D 가중치, FloorFormer 계열 원본 repo, COLMAP 의존성 감사
- 비LiDAR 경로 서버 비용·실측 오차 (파일럿 계측 전제)

※ 본 보고서는 법률 조언이 아니다. 상용 출시 전 각 권리자 LICENSE 원문 재확인과 법무 검토를 권장한다.
