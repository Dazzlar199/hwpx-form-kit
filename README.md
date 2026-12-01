# hwpx-form-kit

한컴 저장 기능 없이 HWPX 서식(신청서·동의서 등)을 채우고, 인쇄 PDF 에 서명 이미지를 넣고, 제출 전에 빠뜨린 칸을 기계로 점검하는 작은 파이썬 도구 모음입니다.

맥용 한컴오피스는 뷰어라서 서식을 열어 볼 수는 있어도 저장할 수 없습니다. 이 도구는 hwpx(zip) 안의 `Contents/section0.xml` 을 직접 고쳐 사본을 만듭니다. 옛 `.hwp` 서식은 `hwp2hwpx` 로 먼저 바꿉니다.

[English summary below](#english)

## 들어 있는 것

| 모듈 / 명령 | 하는 일 | 필요한 것 |
|---|---|---|
| `hwpx_form_kit.Doc` | 표 칸 채우기, 글자 바꾸기, □→■ 체크, 표 잘림 방지, 쪽 나눔, 남은 빈칸 경고 | 표준 라이브러리만 |
| `load_applicant()` | 성명·연락처 같은 지원자 값을 YAML 에서 실행 때 읽음(스크립트에 개인정보를 적지 않게) | (선택) PyYAML |
| `hwpx-sign` | 인쇄 PDF 의 '(서명 또는 인)' 자리를 지우고 서명 이미지를 넣음. 법정대리인·팀원 줄은 비움 | PyMuPDF |
| `hwpx-precheck` | 날짜 빈칸, 안 칠한 동의 □, 남은 자리표시, 주민번호 모양, 서명 없는 서명란, 용량, 글자 수(cp949 바이트 포함) 점검. 쪽 모음 png | PyMuPDF, Pillow |
| `hwp2hwpx` | pyhwp 의 XML 덤프를 단순한 hwpx 로 변환(글자·문단 모양, 표, 중첩 표) | lxml, pyhwp |
| `scripts/hprint.sh` | **선택, 한컴오피스(맥) 필요.** 한컴으로 열어 '인쇄 → PDF로 저장'을 자동으로 누름 | macOS, 한컴오피스 HWP(한국어 메뉴), 손쉬운 사용 권한 |

## 설치

```bash
pip install -e ".[pdf]"          # 채우기 + 서명 + 점검
pip install -e ".[pdf,hwp,yaml]" # hwp 변환과 PyYAML 까지
pip install pyhwp                # .hwp 를 XML 로 덤프할 때(hwp5proc)
```

`Doc`(채우기)만 쓸 거면 의존성이 없습니다.

## 사용 예시

```bash
cp applicant.example.yaml applicant.yaml   # 내 값으로 고침(.gitignore 에 들어 있음)
```

```python
from hwpx_form_kit import Doc, load_applicant, today

A = load_applicant("applicant.yaml")
d = Doc("form.hwpx")
d.cell("<hp:t>성  명</hp:t>", 1, 0, [A.name])           # 앵커 뒤 첫 (열, 행) 칸을 줄 목록으로
d.cell("<hp:t>성  명</hp:t>", 1, 1, [A.birth("{y}. {m}. {d}.")])
d.sub("<hp:t>2026년    월    일</hp:t>", f"<hp:t>{today()}</hp:t>")
d.check("동의")                                         # '□ 동의' → '■ 동의' ('동의하지 않음'은 그대로)
d.flow_tables()                                         # 글자처럼 취급한 표 → 본문 흐름 표
d.save("out/form_filled.hwpx")                          # 남은 빈칸이 있으면 경고
```

앵커는 section0.xml 안의 글자 그대로입니다. 서식마다 칸 이름 사이 공백이 다르니(`성  명`, `성 명`) 먼저 `unzip -p form.hwpx Contents/section0.xml` 로 확인하세요.

```bash
scripts/hprint.sh out/form_filled.hwpx out/print.pdf      # 선택: 한컴(맥)으로 인쇄 PDF
hwpx-sign out/print.pdf out/signed.pdf --sig signature.png  # 또는 --applicant applicant.yaml
hwpx-precheck out/ --limit-mb 10 --expect-name "내 이름" --sheet out/sheets
hwpx-precheck statement.txt --chars 4000

hwp5proc xml form.hwp > form.xml && hwp2hwpx form.xml form.hwpx
```

가짜 값으로 전체 흐름을 돌려 보려면 `python examples/demo.py` (결과는 `examples/out/`). 테스트는 `pip install -e ".[test]" && pytest`.
테스트와 예시의 서식·서명·PDF 는 모두 코드로 그린 가짜입니다.

## 서식이 깨지는 곳과 요령

실제 기관 서식을 채우면서 깨졌던 것들입니다.

**채우기**
- 표가 '글자처럼 취급'(`treatAsChar="1"`)이면 한컴이 쪽을 못 넘기고 넘친 부분을 **잘라 버립니다** → `flow_tables()`.
- 공고문과 서식이 한 파일에 든 hwpx 는 모든 표를 흐르게 하면 표 순서가 뒤섞일 수 있습니다 → 넘치는 표만 `flow_tables([앵커])` 하고, 그 표의 `pageBreak="NONE"` 을 `"CELL"` 로 바꿉니다. 서식별로 PDF 를 나눌 땐 `page_break_before("<hp:t>서식 2</hp:t>")`.
- 칸 고정 높이가 커서(예: `height="65523"`) 한 쪽을 다 먹으면 → `d.xml = d.xml.replace('height="65523"', 'height="20000"', 1)`.
- 제목 줄만 앞 쪽 끝에 남으면 → `page_break_before(앵커)`. 표와 같은 문단에 붙은 글은 문단을 갈라야 합니다(`</hp:run></hp:p><hp:p … pageBreak="1">`).
- 안내문 글자 모양(회색 기울임, 파란 굵게, 좁은 장평)을 물려받으면 → `cell(…, cp="본문 charPr 번호")`. 가운데 정렬 칸에 긴 글은 `para=` 에 양쪽 정렬 문단 모양 번호.
- 긴 서술 칸은 신청서가 정해진 쪽 수에 들어가게 줄입니다. 채운 뒤에는 꼭 인쇄 PDF 로 쪽마다 봅니다.

**서명·동의**
- 동의 □ 는 필수·선택 모두 확인하고, 날짜는 **제출하는 날**로 맞춥니다(`today()` 를 제출 당일 다시 실행).
- "자필로 '동의'라고 쓰십시오" 칸은 타자 글자 대신 손글씨 그림을 넣어야 하는 경우가 있습니다(타자 '동의'를 보완 요청받는 사례). "성함을 정자로" 요구도 마찬가지입니다.
- `hwpx-sign` 은 '(서명 또는 인)' 글자를 지우고 그 자리에 서명합니다. 아래 글과 겹치면 `--h 24 --dy -3`. 공고문 쪽을 빼려면 `--only-signed`.
- 법정대리인·보호자·공동출품자·팀원 줄은 건너뜁니다. 한컴 인쇄본은 '(인)'이 '(' '인' ')' 로 떨어져 나오거나 공백이 `$` 로 나오기도 해서 낱말·글자 단위로 찾습니다.
- 표 머리칸이 '서명 또는 날인'인 동의서는 머리칸에 서명이 들어가므로, 본인 줄 칸에 직접 넣어야 합니다(`precheck` 는 머리칸 바로 아래 서명을 인정).
- 주민등록번호·계좌번호 칸은 비워 두고 본인이 직접 채웁니다. `precheck` 는 주민번호 모양이 보이면 경고합니다.

**점검**
- `hwpx-precheck` 경고가 0 이어야 합니다. 아니면 고치거나 왜 괜찮은지 메모합니다.
- `--sheet` 로 만든 쪽 모음 png 를 직접 열어 표 잘림, 빈 쪽, 서명 위치, 체크 표시, 날짜를 눈으로 봅니다.
- 인쇄 PDF 는 글자 순서가 뒤섞여 '년 월 일'만 따로 나오므로 날짜 빈칸은 hwpx 에서 봅니다.
- 웹 입력칸이 글자 수를 cp949 바이트로 세는 경우가 있어 `--chars` 는 두 기준을 다 봅니다.

## 한계

- 첫 구역(`section0.xml`)만 고칩니다. 여러 구역 서식은 `Doc(path, section="Contents/section1.xml")` 로 따로 엽니다.
- 문자열 기반 편집이라 앵커가 정확해야 하고, 결과 레이아웃은 한컴으로 인쇄해 봐야 확정됩니다. 이 저장소의 테스트는 XML 구조만 확인합니다.
- `hwp2hwpx` 는 단순한 서식용입니다. 그림, 머리말·꼬리말, 필드, 새 번호 매기기는 옮기지 않습니다. pyhwp 가 읽지 못하는 hwp 는 변환할 수 없습니다.
- `hprint.sh` 는 macOS + 한컴오피스 HWP + 한국어 메뉴 이름에 묶여 있고, 한컴 버전에 따라 대화상자 구조가 바뀌면 고쳐야 합니다.
- 서명 위치 찾기는 PDF 에 글자 정보가 있어야 합니다(스캔 이미지 PDF 는 안 됨).
- 법적 효력이 있는 전자서명이 아닙니다. 서명 이미지를 붙이는 도구입니다.

---

## English

**hwpx-form-kit** fills Korean HWPX forms without Hancom's save feature, stamps a signature image onto the printed PDF, and runs pre-submission checks.

- `Doc`: edit `Contents/section0.xml` in place — fill table cells by anchor + (col,row), replace text, tick `□ 동의` boxes (leaves "do not agree" alone), un-inline tables so Hancom does not clip them, force page breaks, warn about leftover blanks. Standard library only.
- `load_applicant()`: read personal values from a git-ignored YAML file at run time (see `applicant.example.yaml`).
- `hwpx-sign`: find markers such as `(서명 또는 인)` (also when Hancom splits them into separate glyphs), erase them and place a PNG signature; guardian/team rows are skipped. Needs PyMuPDF.
- `hwpx-precheck`: empty dates, unticked consent, placeholders, resident-number patterns, unsigned fields, file size, character limits (also as cp949 bytes), contact sheet PNG. Needs PyMuPDF + Pillow.
- `hwp2hwpx`: convert a pyhwp XML dump of a simple `.hwp` form to `.hwpx`. Needs lxml and pyhwp.
- `scripts/hprint.sh`: **optional, requires Hancom Office HWP for macOS** (Korean UI) to print to PDF via UI scripting.

Install: `pip install -e ".[pdf]"`. Try: `python examples/demo.py`. Test: `pip install -e ".[test]" && pytest`.

Limits: first section only by default; string-based editing needs exact anchors; final layout must be verified by printing in Hancom; `hwp2hwpx` skips images, headers/footers and fields; signature placement needs a text-based PDF; this is not a legally binding e-signature tool.

License: MIT
