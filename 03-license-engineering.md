# 라이선스 엔지니어링 v3 — "못 쓴다"를 "어떻게 쓰는가"로 바꾸기

> 작성 2026-12-12 · 대상: 방 스캔 → 3D/평면도/치수 파이프라인의 **모든 부품 28개**
> 원칙: ① 각 LICENSE/ToU **원문 직접 확인**, ② 코드 라이선스와 가중치 라이선스 **분리 판정**, ③ "불가"로 끝내지 않고 **우회로·협상 창구·잔여 리스크**까지, ④ 확인 못 한 건 【미검증】으로 남김.
> 이 문서는 v1(경쟁사 조사)·v2(블랙박스 역추적)의 **판정을 갱신·정정**한다. 아래 §1은 기존 체크리스트에서 **틀린 부분만** 모은 것이다.
> ⚠️ 법률 조언 아님. 출시 전 법무 재확인 전제.

---

## 0. 3줄 결론

1. **"COLMAP은 BSD라 안전"은 반쪽이다.** 코어는 BSD-3이지만 기본 빌드에 **AGPL-3(LSD)·GPL-3(CGAL)·UNC 비영리(SiftGPU)** 가 함께 컴파일된다. 셋 다 빼는 빌드 레시피가 존재한다(§3.3).
2. **막는 것은 코드가 아니라 가중치와 데이터다.** 코드는 거의 전부 MIT/Apache다. DUSt3R·VGGT원본·SpatialLM·RoomFormer·HorizonNet의 **가중치**가 NC 데이터(Structured3D·ScanNet·ZInD)에 오염돼 있다. 우회로는 ① Apache 가중치로 교체 ② 게이트 상용판 ③ 자기 데이터 재학습 ④ 라이선스 구매/허락 — 4개뿐이고, 이 문서는 그 4개를 부품별로 배정한다.
3. **가장 싼 합법 경로는 iOS RoomPlan 단독 출시다.** 서버·가중치·데이터 라이선스가 0이다. Android/비LiDAR는 그 다음에, 위 4개 우회로를 조합해 붙인다.

---

## 1. 기존 체크리스트 정정 — 원문 대조 결과

| # | 기존 서술 | 원문 확인 결과 | 판정 |
|---|---|---|---|
| 1 | "COLMAP 의존성 VLFeat **GPL** → 빌드 감사 필수" | COLMAP에 번들된 `src/thirdparty/VLFeat/LICENSE`는 **BSD-2-Clause** (2조항+면책). GPL 아님 | **정정**. VLFeat는 문제없음 |
| 2 | "COLMAP = BSD-3 ✅ 상용 OK" | 코어만 BSD-3. 같은 트리에 **LSD(AGPL-3, 기본 ON)**, **CGAL(GPL/LGPL 혼합, 기본 ON)**, **SiftGPU(UNC "educational, research and non-profit purposes")** 가 번들·컴파일됨 | **보완**. 기본 빌드는 "BSD"가 아님 |
| 3 | "VGGT 원본은 NC" | HF 카드 `license: cc-by-nc-4.0` ✅ **그러나** 저장소 `LICENSE.txt`(v1, 2025-07-29)엔 **NC 조항이 없고** 사용·복제·배포·2차작성·수정을 로열티 없이 허여, 제한은 AUP와 재배포 시 동일 라이선스 적용뿐 | **충돌 확인**. 카드와 원문이 다름 → Commercial 게이트 사용이 안전 |
| 4 | "RoomFormer 가중치 미검증" | 코드 MIT ✅. 그러나 학습셋이 **Structured3D ToU(비상업·재배포 금지)** + **SceneCAD(=ScanNet ToU, 비상업)** | **확정**. 가중치 그대로 상용 불가 |
| 5 | "HorizonNet 가중치는 데이터 조건 전이" | 코드 MIT ✅. README 원문 "By downloading the weights, you agree with the license and term of usage of the training datasets" — 학습셋에 ZInD·Structured3D·Matterport3D 포함 | **확정**. 재학습 필요 |
| 6 | "CubiCasa 특허 0건" | 공개 검색에서 대표 특허를 특정하지 못함 | **유보**. "0건" 단정 대신 미확인으로 내림 |
| 7 | "ZInD는 학술 전용" | README 원문: "Zillow licenses ZInD for academic use only. ZInD is **not** licensed for commercial purposes." 상용은 **제안서(500단어) 메일**로 별도 협의 | **확정 + 창구 발견** |
| 8 | "Structured3D/ScanNet = NC" | ToU 원문 공통: "use the Database **only for non-commercial research and educational**" + 재배포 금지 + **for-profit 고용주도 구속** | **확정** |

체크리스트가 놓친 부품: CGAL, LSD, SiftGPU, PoissonRecon, gsplat 대체 대상. 아래 표가 전부다.

---

## 2. 부품 28개 전수 판정

표기: **✅ 그대로 배포 가능 · ⚠️ 조건부/우회 필요 · ❌ 그대로는 불가**
"우회로"는 §3의 번호를 가리킨다.

| 부품 | 라이선스(원문) | 판정 | 우회로 | 잔여 리스크 |
|---|---|---|---|---|
| COLMAP 코어 | BSD-3 (`LICENSE`) | ✅ | — | 3조항 고지 의무 |
| VLFeat(번들 SIFT) | BSD-2 (`thirdparty/VLFeat/LICENSE`) | ✅ | — | 없음(정정) |
| SiftGPU(번들) | UNC "educational, research and non-profit" | ⚠️ | ①CPU 경로 ②소스 제거 ③UNC 허락 | GPU SIFT 미사용 시 성능 10~30x 저하 |
| CGAL(기본 ON) | 파일별 GPL-3/LGPL-3 | ⚠️ | ①`-DCGAL_ENABLED=OFF` ②GeometryFactory 상용 | Mesher(Poisson/Delaunay) 상실 |
| LSD(기본 ON) | AGPL-3 | ⚠️ | ①`-DLSD_ENABLED=OFF` ②소스 공개 | 없음(라인검출은 선택) |
| PoissonRecon(번들) | MIT | ✅ | — | 없음 |
| DA3-SMALL / BASE | Apache-2.0 (repo LICENSE + HF 태그) | ✅ | — | — |
| DA3METRIC-LARGE / MONO-LARGE | Apache-2.0 (HF 태그) | ✅ | — | 정확도는 별개 문제 |
| DA3-LARGE-1.1 | HF `apache-2.0` / README 표는 CC-BY-NC | ⚠️ | ④ 당분간 미채택 | 표기 충돌 |
| DA3-GIANT / NESTED-GIANT | CC-BY-NC-4.0 | ❌ | ⑦ 벤치만 | 성능 최상급 상실 |
| DA2-Small | Apache-2.0 | ✅ | — | V2 계열 최저성능 |
| DA2-Base / Large | CC-BY-NC-4.0 | ❌ | ③④ | — |
| DUSt3R / MASt3R / CUT3R | CC-BY-NC-SA-4.0 | ❌ | ⑥ 협상 / ⑤ 재구현 / ⑦ 프로토타입만 | SA 전염, 상용가 미공개 |
| VGGT 원본 | HF 카드 NC ↔ repo LICENSE NC조항 없음 | ⚠️ | ④ Commercial 게이트 | 표기 충돌 |
| VGGT-1B-Commercial | Meta Research License, gated(manual), **군사 제외** | ✅ 신청 후 | ④ | 승인 대기, AUP |
| MapAnything | 코드 Apache / 가중치 CC-BY-NC | ⚠️ | ⑤ 재학습 | — |
| Fast3R | FAIR Noncommercial | ❌ | ⑦ | — |
| UniDepthV2 | CC-BY-NC-4.0 | ❌ | ④ | 메트릭 단안 대안은 DA3METRIC |
| SpatialLM | 코드 Apache(Pointcept) / 인코더 가중치 NC | ⚠️ | ⑤ 인코더 교체·재학습 | 재학습 비용 |
| RoomFormer | 코드 MIT / 가중치 무라이선스 + NC 학습셋 | ⚠️ | ⑤ 재학습 | 한국 아파트 도메인갭 |
| HorizonNet | 코드 MIT / 가중치 데이터 조건 | ⚠️ | ⑤ 재학습 | 360 입력 전제 |
| CubiCasa5K | CC-BY-NC-4.0 | ❌ 학습 | ⑧ 평가만 / 재라벨 / ⑥ | 5,000장 재라벨 비용 |
| ZInD 데이터 | Zillow ToU(학술 전용) | ❌ | ⑥ 제안서 메일 | 승인 불확실 |
| Structured3D 데이터 | ToU(비상업·재배포 금지·고용주 구속) | ❌ | ⑥ / ⑧ | — |
| ScanNet 데이터 | ScanNet ToU(비상업) | ❌ | ⑥ / ⑧ | 승인제 |
| INRIA 3DGS | 사전 서면동의 필수, 위반 시 forgery | ❌ | ⑥ `stip-sophia.transfert@inria.fr` / gsplat | — |
| gsplat | Apache-2.0 | ✅ | — | — |
| Apple RoomPlan | Apple Developer Program 약관 | ✅ (iOS 한정) | — | Android/웹 불가, LiDAR 필수, $99/년 |

**합계: 그대로 ✅ 9 · 우회 ⚠️ 9 · 불가 ❌ 10. 불가 10개 중 9개가 "가중치/데이터"다.**

---

## 3. 엔지니어링 플레이북 8개

### 3.1 코드 ≠ 가중치 — 판정을 두 줄로 쪼갠다
MIT/Apache 코드는 **아키텍처·구현**만 허여한다. 배포물에 들어가는 건 가중치다. 그래서 "코드 MIT니까 쓴다"는 RoomFormer·HorizonNet에서 특히 위험하다.
- 적용: 두 항목을 항상 분리 기록하고, **가중치가 NC면 "코드만 채택 + 자체 학습"** 으로 전환.
- 금지: NC 가중치를 제품 이미지에 `vendor/`로 넣고 "연구용"이라 고지하는 것. 제품이 상업적 이득을 추구하면 NC 위반이다.

### 3.2 프로세스 경계(aggregation) — GPL/AGPL은 "따로 실행"
COLMAP을 앱에 정적 링크하지 않고 **별도 실행파일 + CLI/HTTP**로 돌린다. 앱 코드는 비공개 유지, COLMAP 쪽 의무만 이행.
- AGPL §13 대비: COLMAP을 **수정**해 네트워크 서비스로 제공하면 수정본 소스 제공 창구를 둔다(미수정이면 원본 링크로 충분).
- 실무: `subprocess.run([...])` + 버전 고정 + `NOTICE`에 라이선스 전문. 모바일 앱에 넣을 때는 서버에서만 돌린다(앱 바이너리 번들 금지).

### 3.3 빌드 플래그로 AGPL/GPL/UNC를 물리적으로 제거
```
cmake -S colmap -B build -DCMAKE_BUILD_TYPE=Release \
  -DCUDA_ENABLED=OFF -DOPENGL_ENABLED=OFF -DGUI_ENABLED=OFF \
  -DLSD_ENABLED=OFF -DCGAL_ENABLED=OFF -DTESTS_ENABLED=OFF
```
- 남는 것: 코어 BSD-3 + VLFeat BSD-2 + PoissonRecon MIT. **비상업 코드 0.**
- SiftGPU는 소스가 트리에 남으므로 완전 배제하려면 `CMakeLists.txt`의 `COLMAP_ADD_SOURCE_DIR(...SiftGPU...)` 한 줄과 `feature/sift.cc`의 include를 주석 처리(둘 다 `#if defined(COLMAP_GPU_ENABLED)` 가드 안이라 안전).
- 대가: CPU SIFT만 남아 추출이 10~30배 느려진다 → 서버 워커를 늘려 흡수(스캔 1건 수 분).
- `-DCGAL_ENABLED=OFF`로 Poisson/Delaunay mesher가 빠지지만, 평면도 목적은 **point cloud + plane RANSAC**이라 mesher가 필요 없다.

### 3.4 버전 사다리 — 같은 계열에서 Apache 칸만 고른다
- Depth Anything: V2는 **Small만** Apache(Base/Large는 NC) → 실무는 **DA3-SMALL/BASE** 또는 **DA3METRIC-LARGE**로 간다(전부 Apache).
- VGGT: 원본 대신 **VGGT-1B-Commercial**(게이트).
- 3DGS: INRIA 원본 대신 **gsplat**(Apache, 사실상 상위호환 API).

### 3.5 게이트 상용판 — 무료지만 "신청"이 필요
- `facebook/VGGT-1B-Commercial`은 HF에서 수동 승인. 승인 전엔 원본을 쓰지 말고 DA3로 개발.
- 승인 후에도 AUP(군사 용도 제한)와 재배포 시 동일 라이선스 적용을 지킨다.
- Meta는 원본 VGGT-1B의 repo LICENSE를 2025-07-29 개정해 NC 문구를 지웠지만 HF 카드는 아직 NC다. **법무적으로는 Commercial 리포를 쓰는 게 방어적**이다.

### 3.6 협상 창구 — 메일 한 통이 재작성 3주를 이긴다
| 대상 | 창구 | 요청 문안 핵심 |
|---|---|---|
| ZInD | `ZInD@zillowgroup.com` (500단어 제안서) | 제품명·용도·상업 사용 범위·재배포 여부 |
| INRIA 3DGS | `stip-sophia.transfert@inria.fr` | 상업 라이선스 조건·기간·제품 범위 |
| NAVER(DUSt3R/MASt3R) | NAVER Labs 3D Vision | 상용 라이선스 견적(공개 가격 없음) |
| CubiCasa5K | CubiCasa | 데이터 상업 학습 허여 |
| SiftGPU | `ccwu@cs.unc.edu` | 비영리 조항의 상업 사용 해석 확인 |
| CGAL | GeometryFactory | 상용 라이선스(빌드 플래그로 회피 가능하므로 후순위) |

### 3.7 재학습·증류 — NC 가중치를 "스승"으로만 쓴다
- **재학습**: RoomFormer/HorizonNet 코드(MIT) + 자체 촬영·라벨 데이터 → 가중치가 내 것이 된다. Structured3D/ScanNet은 평가에만.
- **증류**: NC 모델(SpatialLM·DUSt3R)로 **자기 데이터에 라벨을 생성**하고 학생 모델을 학습. 학생 가중치는 내 것.
  - 잔여 리스크: "교사 출력물의 라이선스 전염"은 판례가 얇다 → 계약서·약관에 출력물 제한이 없는지 확인하고, 리스크가 큰 부품은 재학습으로 간다.
- **인코더 교체**: SpatialLM은 인코더(Sonata/SceneScript, NC)만 갈아끼우고 디코더를 재학습하면 코드(Apache)를 살린다.

### 3.8 데이터는 "사는 것"보다 "만드는 것"
- 자체 촬영 30~50세대 + 라벨 규약(벽/문/창/개구부)이면 RoomFormer급 재학습이 가능하다. 한국 아파트 문법(벽식·발코니 확장)은 어차피 공개 데이터에 없다.
- CubiCasa5K는 **평가셋**으로만 쓰고, 라벨 체계(80+ 카테고리, polygon)를 참고한다. 데이터 자체를 제품에 넣지 않으면 NC여도 무해하다.

---

## 4. 컴플라이언스 패키지 (출시 체크리스트)

- [ ] `NOTICE` — BSD-3(COLMAP), BSD-2(VLFeat), MIT(PoissonRecon) 전문 + 저작권자 표기. 앱 정보 화면에서 2탭 이내 접근.
- [ ] COLMAP 소스 제공 창구(버전 태그 고정 URL). 수정 시 diff 공개.
- [ ] AGPL 잔존 시(LSD 켬) 네트워크 소스 제공 안내문.
- [ ] 제품 이미지에 NC 가중치 0인지 CI 검사(파일명·sha256 화이트리스트).
- [ ] 학습 파이프라인 문서에 데이터 ToU 사본과 "고용주 구속" 확인 서명.
- [ ] App Store 개인정보처리방침에 스캔 데이터 처리(온디바이스/서버) 구분 표기.

---

## 5. 특허 FTO — Hover 2건은 살아있다

- `US12784343B2` — **Active / Granted**. 청구항 1 요지: *복수 이미지 + ML 의미 라벨 + 선택 이미지쌍의 extrinsic과 재투영 오차에 기반한 3D 위치 추정 + 3D 표현 생성.* 즉 **"ML 의미분할 → epipolar/재투영으로 3D 삼각측량"** 이 핵심.
- `US20210243362A1` — **Granted**. 가이드 캡처 UI + 이미지쌍 대응 품질 피드백.
- 회피 설계 3개: ① semantic 라벨을 3D 위치 추정의 **구동 입력**으로 쓰지 않는다(기하 RANSAC 주도, semantic은 후처리 분류). ② 삼각측량을 이미지쌍 epipolar가 아니라 **다뷰 번들조정/평면 피트**로 한다. ③ 가이드 UI는 "각도 지시"만 하고 correspondence 품질 지표는 노출하지 않는다.
- Matterport 특허(depth 예측·flat surface 보완)는 **서버 파이프라인 내부**라 회피 여지가 크지만, `US9953111B2`(flat surface 식별+결측 보완)는 "평면 검출 후 구멍 메우기"라 유사성이 높다 → 평면 검출을 자체 RANSAC으로 하고, 결측 보완은 규칙 기반(수직 벽 연장)으로 두면 다르다.
- Apple RoomPlan 특허는 SDK 약관이 API 사용에 대한 묵시적 허여를 주므로 **iOS 경로는 FTO 부담이 사실상 0**이다.

---

## 6. 조립도 — 라이선스-클린 파이프라인

```
[iOS LiDAR]  RoomPlan → CapturedRoom(JSON) → 서버 적재          … 서버·가중치 0
[비LiDAR]    ARKit/ARCore VIO 프레임 + pose
              → COLMAP(BSD 빌드: CPU SIFT, CGAL/LSD/CUDA OFF)   … BSD-2/MIT만
              → DA3METRIC-LARGE 스케일 앵커(또는 DA3-BASE 다뷰)    … Apache
              → 평면 RANSAC + Manhattan snap + 벽 벡터화(자체)     … 자체 코드
              → 다각형화(자체, 이후 RoomFormer 아키텍처 재학습)     … MIT+자체 가중치
              → gsplat 뷰어                                      … Apache
[QA]         사람 검수 1회 → DimensionEstimate(method, confidence ≤ 0.6)
```

- **연구 트랙**(출시 이미지와 분리): DUSt3R/MASt3R/SpatialLM/DA3-GIANT로 품질 상한 측정 → 좋은 부품만 3.6~3.8로 승격.
- **하지 말 것**: 연구 트랙 가중치를 제품 이미지에 복사. 디렉터리를 `research/`와 `product/`로 물리 분리하고 CI로 막는다.

---

## 7. 일정·비용

| 주 | 할 것 | 라이선스 작업 |
|---|---|---|
| 1–2 | RoomPlan MVP(스캔→JSON→면적/치수→PDF) | Apple 개발자 등록, NOTICE |
| 3–4 | VIO 캡처 + COLMAP CPU 빌드 파이프라인 | 빌드 플래그 확정, 소스 제공 창구 |
| 5–6 | DA3 메트릭 앵커 + 평면 벡터화 | 6종 메일 발송(ZInD·INRIA·NAVER·CubiCasa·UNC) |
| 7–10 | 자체 30세대 촬영·라벨, RoomFormer 재학습 | 데이터 ToU 사본·서명 |
| 11–12 | QA 게이트, 정확도 리포트 | VGGT-Commercial 승인 결과 반영 |

비용: Apple $99/년, GPU 서버(CPU SIFT라 CPU 위주) 월 $60~200, 데이터 라벨 인건비 별도. 라이선스 구매비는 NAVER/INRIA 회신 전 미정.

---

## 8. 미해결·미검증

- DA3-LARGE-1.1 라이선스 표기 충돌(HF Apache ↔ README NC) — ByteDance 확인 필요.
- VGGT repo LICENSE vs HF 카드 충돌의 법적 효력 — Commercial 리포 사용으로 실무 회피.
- CubiCasa 특허 유무 — 대표 특허 특정 실패.
- "NC 모델 출력물의 전염성" — 판례 없음. 계약 문언으로만 판단 가능.
- Matterport 스캔 데이터를 우리 모델 학습에 쓰는 것의 ToU 해석 — EULA와 별개로 Platform Subscription Agreement 확인 필요.
- Apple RoomPlan 산출물의 앱 외부(웹) 재표시 조건 — App Store 심사 지침과 SDK 약관 교차 확인 필요.

---

## 9. 출처 (전부 1차 원문)

- COLMAP LICENSE / CMakeLists / VLFeat LICENSE / SiftGPU LICENSE / LSD LICENSE / PoissonRecon LICENSE: `github.com/colmap/colmap` (main)
- CGAL `Installation/LICENSE`: `github.com/CGAL/cgal`
- DUSt3R·MASt3R·CUT3R LICENSE: `github.com/naver/dust3r`, `naver/mast3r`, `CUT3R/CUT3R`
- VGGT `LICENSE.txt`: `github.com/facebookresearch/vggt` · HF `facebook/VGGT-1B`, `facebook/VGGT-1B-Commercial`
- MapAnything LICENSE + HF `facebook/map-anything`
- Fast3R LICENSE, UniDepth LICENSE: `github.com/facebookresearch/fast3r`, `lpiccinelli-eth/UniDepth`
- SpatialLM README License 절: `github.com/manycore-research/SpatialLM`
- RoomFormer README/LICENSE: `github.com/ywyue/RoomFormer`
- HorizonNet README/LICENSE: `github.com/sunset1995/HorizonNet`
- Structured3D ToU PDF(Google Drive) · ScanNet ToU PDF(`kaldir.vc.cit.tum.de/scannet/ScanNet_TOS.pdf`) · ZInD README(`github.com/zillow/zind`)
- CubiCasa5K LICENSE · INRIA 3DGS LICENSE.md · gsplat LICENSE
- Apple RoomPlan: `developer.apple.com/documentation/roomplan`
- Hover 특허: `patents.google.com/patent/US12784343B2`, `US20210243362A1`
- Matterport Hybrid Depth 면책: `matterport.com/add-ons/matterpak`
