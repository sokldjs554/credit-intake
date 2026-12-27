# 여신 서류 검수 · 새 합성 서식

## ZIP에서 바로 보기

압축을 풀고 `index.html`을 열면 합성 7건의 판독 기록을 볼 수 있다. `forms.html`은 H07의 이전 서식과 새 서식 13쪽을 나란히 보여준다. `print/H07/input.pdf`는 새 서식으로 만든 실제 추론 입력이다. 예제의 회사, 이름, 숫자는 모두 가상이다.

- H07의 신청서, 사업자등록증, 재무제표, 거래내역서에서 기업번호를 비교한다. 한국어 OCR이 네 번 모두 첫 글자를 3으로 읽었다. 숫자 재판독은 네 곳 모두 8로 읽었다.
- 썸네일에서 재무제표 6쪽과 거래내역서 11쪽을 열면 금액 열의 우측 정렬과 항목별 표 머리글을 볼 수 있다. 확대 화면에서는 화살표나 방향키로 쪽을 넘길 수 있다. 닫으면 기존 검수 위치가 유지된다.
- H02는 중복 신청서, H03은 증명서 만료, H06은 쪽 번호 가림, N05는 타사 등록증 혼입, N08은 매출 단위 누락이다. N05에서 여러 번호를 보류해 혼입 원인을 정확히 특정하지 못한다.
- 입력 PDF에서 추출한 위치 그대로 판독값과 근거 줄을 표시한다. 3배 렌더링된 1008×1410 원본을 무손실 WebP로 담았다. 선택 표시와 검수 버튼은 원문 이미지 밖에 있다.

## 왜 분류층도 바꿨나

새 서식에서는 정해진 영역 안의 제목 글자와 쪽 번호를 읽어도 이미지 분류가 달라졌다. 예를 들어 H07의 사업자등록증은 제목 OCR 두 번이 일치했지만 이전 분류층은 신청서를 1순위로 예측했다. 새 서식의 별도 가상 기업 6곳에서 서류 30개를 만들어 기존 분류층만 80회 추가 학습했다. ResNet-18, INT8 경계 모델, 제목과 종류의 일치 조건, 금액과 날짜 검사, 숫자 재판독 기준은 유지했다.

| 같은 새 서식에서 확인한 항목 | 기존 분류층 | 추가 학습한 분류층 |
|---|---:|---:|
| 종류 확정 후 정답 | 13 | 31 |
| 종류 확정 후 오답 | 0 | 0 |
| 분류 보류 | 18 | 0 |

분모는 분할을 통과한 6건의 31개 서류다. H06 한 건은 분류 전에 중단됐다. 검수 전체를 통과해 모의 등록된 접수는 H07·N01 두 건이다. 나머지 다섯 건은 보류됐다. 같은 서식의 합성 회귀 검사이며 H07은 디자인 점검에도 사용했다. 실제 금융 서류 또는 처음 본 서식에 대한 일반화 수치로 사용할 수 없다. 실험 기록의 이전 서식 수치와 새 서식 결과는 분리했다.

## 코드와 재현

이 ZIP은 기존 프로젝트 `107f0eb` 기준 변경분과 별도로 열 수 있는 HTML, 합성 PDF, 검증 기록을 담았다. 패치는 기존 프로젝트 루트에서 한 번만 적용한다. 전체 CPU 실행은 기존 저장소의 `docs/review-app.md` 안내에 따라 환경과 모델 캐시를 준비한다. 아래의 `$work`는 모델과 한국어 OCR 파일을 준비한 경로다. 새 입력을 만들려면 아직 존재하지 않는 폴더를 지정한다.

```bash
git apply --check /path/to/changes.patch
git apply /path/to/changes.patch
export OMP_THREAD_LIMIT=1
python -m tools.refresh_print "$work" "$work" local/print123 --pdf-only
python -m tools.package_view local/print123 local/print123.html
python -m tools.check_print_view local/print123 local/print123.html
python -m pytest -q tests/test_review_app.py tests/test_review41.py tests/test_review44.py tests/test_packet_view.py tests/test_print_edition.py
python -m webapp.server "$work" "$work" local/print123 --port 8840
```

서버를 열고 예제 직접 분석을 누르면 추론이 실행된다. 미지원 외부 PDF는 모의 등록할 수 없다. 기존 서식만 담은 폴더를 지정하면 해당 서식의 분류층과 기록을 사용한다. 새 분류층 학습과 7건 전체 판독을 다시 실행해 별도 폴더에 기록하려면 다음 명령을 쓴다.

```bash
python -m tools.refresh_print "$work" "$work" local/replay-pdf --out local/replay-records
```

`records/ui-123/`의 index.json, training.json, 예제별 JSON과 검증 로그를 참조한다. Chromium 브라우저의 화면 크기를 변경해 확인했다. 실제 휴대폰 및 실제 은행 업무망은 검증 범위에 포함하지 않았다.
