# AI 트렌드 데일리

GitHub 트렌딩 리포와 최근 AI 기술 동향을 평일 오전 8시(KST)에 자동으로 모아 한국어로 요약하고, 웹사이트에 올립니다.

사이트: https://yeazzing.github.io/ai-trend-daily/

## 무엇이 실리나요

| 구분 | 출처 | 건수 |
|---|---|---|
| GitHub 트렌딩 | github.com/trending (일간) | AI 관련 상위 최대 5개를 자세히, 나머지는 한 줄씩 |
| 논문 | Hugging Face daily papers | 최대 5편 |
| 기업 발표·릴리스 | `sources.json`의 RSS/Atom 피드, 최근 3일 | 최대 5건 |

이미 실은 논문과 발표는 다시 싣지 않습니다. 리포는 한 번 자세히 실으면 14일 동안 다시 자세히 싣지 않되, 그 사이 새 릴리스가 나오면 다시 후보가 됩니다.

요약은 AI가 쓰고 사람이 검토하지 않습니다. 링크, 별 수, 날짜는 수집한 원본 데이터에서 붙이므로 AI가 바꿀 수 없습니다. 중요한 내용은 링크된 원문에서 확인하세요.

## 어떻게 돌아가나요

```
평일 08:00 KST  GitHub Actions (.github/workflows/daily.yml)
  1. 수집       trend/github.py, trend/papers.py, trend/feeds.py
  2. 중복 제외   trend/history.py   (data/history.json)
  3. 요약       trend/summarize.py (OpenAI API)
  4. 저장       trend/report.py    (data/reports/YYYY-MM-DD.json)
  5. 사이트     trend/render.py    (GitHub Pages로 배포)
```

요약이 실패하면 아무것도 저장하지 않고 실행이 실패로 끝납니다. 사이트에는 전날 리포트가 그대로 남습니다.

## 설정

| 무엇 | 어디서 |
|---|---|
| OpenAI 키 | 리포 Settings → Secrets and variables → Actions → Secrets의 `OPENAI_API_KEY` |
| 모델 바꾸기 | 같은 화면 Variables에 `OPENAI_MODEL` 추가 (없으면 `gpt-6-luna`) |
| 출처 추가·삭제 | `sources.json` 수정 |
| 문체, 선별 기준 | `trend/summarize.py`의 `SYSTEM_PROMPT` |
| 화면 모양 | `trend/render.py` |
| 실행 시각 | `.github/workflows/daily.yml`의 `cron` |

지금 바로 새 리포트를 만들려면 리포의 Actions 탭에서 "Daily report"를 골라 "Run workflow"를 누릅니다.

## 내 컴퓨터에서 실행

Python 3.10 이상만 있으면 됩니다. 설치할 패키지는 없습니다.

```bash
python -m unittest                      # 테스트 (네트워크를 쓰지 않습니다)

export OPENAI_API_KEY=...               # 요약에 필요
export GITHUB_TOKEN=...                 # 선택. 없으면 GitHub API 호출 한도가 낮습니다
python -m trend.run daily               # 오늘 리포트 생성
python -m trend.run site --out _site    # 사이트 생성 후 _site/index.html 열기
```

## 비용

평일 하루 한 번 OpenAI API를 호출합니다. `gpt-6-luna` 기준 1회 약 0.004달러, 한 달 약 0.12달러입니다(2026년 12월 측정).
