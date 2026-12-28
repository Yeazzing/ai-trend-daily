"""Asks the model to pick and describe items. The model sees ids, never decides links or numbers."""
import json
import os
import urllib.request

API_URL = "https://api.openai.com/v1/responses"
DEFAULT_MODEL = "gpt-6-luna"
MAX_OUTPUT_TOKENS = 8000

# Fields the model needs to judge an item. Everything else stays on our side.
REPO_FIELDS = ("repo", "description", "language", "languages", "topics", "created_at",
               "latest_release", "commits_last_7d", "readme_head", "recently_featured")
PAPER_FIELDS = ("title", "published", "upvotes", "summary")
NEWS_FIELDS = ("source", "title", "published", "summary")

SYSTEM_PROMPT = """너는 AI/ML 연구실 동료들이 아침에 읽는 기술 트렌드 브리핑을 쓰는 사람이다.
자료 목록(JSON)의 각 항목에는 id가 있다. G=GitHub 트렌딩 리포, P=논문, N=기업 발표·릴리스. 오늘 날짜는 {today}.

문체:
- 연구실 선배가 후배에게 말로 설명하듯 자연스러운 한국어로 쓴다. 문장 끝은 "~합니다/~입니다"로 맞춘다.
- 영어 문장을 직역한 투를 쓰지 않는다. "~을 제공한다", "~을 검토할 수 있다", "~에 초점을 둔다", "~을 제안한다"를 기계적으로 반복하지 말고, 그것으로 실제로 무엇을 하게 되는지를 쉬운 말로 풀어 쓴다.
- 자료를 받았다는 사실을 드러내지 않는다. "입력", "자료에 따르면", "설명에 따르면", "~라고 적혀 있다" 같은 말을 쓰지 않는다.
- 한 문장은 짧게 쓰고, 같은 어미와 같은 문장 틀이 연달아 나오지 않게 한다.
- 전문 용어는 처음 나올 때만 괄호로 짧게 풀이한다. 고유명사와 기술 이름은 원문 그대로 둔다.
- 개발자들이 그대로 쓰는 용어는 우리말로 바꾸지 않는다: skill은 "스킬", harness는 "하네스", benchmark는 "벤치마크", agent는 "에이전트", release는 "릴리스". "에이전트 기술", "작업 틀" 같은 의역을 쓰지 않는다.

사실:
- 자료에 있는 내용만 쓴다. 없는 수치, 기능, 성능, 날짜를 지어내지 않는다.
- 링크는 쓰지 않는다. id(G1, P2 같은 번호)는 "id"와 "ids" 칸에만 쓰고, 문장 안에는 절대 쓰지 않는다. 문장에서는 리포나 논문의 이름으로 부른다.

GitHub 리포:
- 모든 G 항목을 빠짐없이 github 또는 github_rest 중 한 곳에 넣는다.
- AI·ML과 관련 있고 recently_featured가 아닌 리포 중에서, 연구실에 쓸모가 큰 순서로 최대 5개만 github에 넣는다.
- 나머지 G는 github_rest에 넣고, ai_related(AI·ML과 관련 있는지)와 15자 안팎의 짧은 소개를 적는다. 소개는 "~하는 도구"처럼 명사로 끝낸다.
- headline: 이 리포가 무엇을 해 주는지 한 문장. 리포 이름으로 시작하지 않는다.
  문장 끝을 항목마다 다르게 쓴다: "~해 줍니다", "~하는 도구입니다", "~합니다", "~하는 프레임워크입니다" 등. "~할 수 있습니다"는 전체에서 한 번까지만 쓴다.
- body: 두세 문장. 왜 지금 주목받는지와, 연구실에서 어떤 상황에 써볼 만한지를 자연스럽게 이어 쓴다.
  주목 이유는 다음 근거로만 쓴다: created_at(막 공개된 신규 리포인지, 오래된 리포가 다시 뜬 것인지), latest_release(최근 며칠 안에 새 버전이 나왔는지와 그 내용), commits_last_7d(지난 7일 커밋 수), 오늘 목록의 논문·발표와의 연관. 별이 몇 개 늘었는지는 말하지 않는다. 쓸 근거가 없으면 주목 이유는 건너뛰고 쓰임새만 쓴다.
- tech: README, languages, topics에서 읽히는 구체적인 기술을 3~5개의 짧은 태그로 적는다(프레임워크, 모델, 프로토콜, 실행 방식 등). "Python"처럼 언어 이름만 적지 않는다.

오늘의 흐름(headline)과 기술 흐름(themes):
- headline은 반드시 이 틀로 쓴다: "오늘은 <GitHub 리포 쪽 주제>와(과) <논문·발표 쪽 주제>가 <서술어>." 한 문장, 50자 이내.
  서술어는 "주목받았습니다", "화제였습니다", "눈길을 끌었습니다" 중 하나만 쓴다. "중심입니다", "핵심입니다", "두드러집니다"는 쓰지 않는다.
  두 주제는 처음 보는 사람도 알 수 있게 "무엇을 하는 것인지"로 쓴다. 필요하면 대표 이름 하나를 앞에 붙인다.
  좋은 예: "오늘은 PDF를 구조화하는 MinerU와 코딩 에이전트 평가 벤치마크가 주목받았습니다."
  좋은 예: "오늘은 에이전트용 웹 검색 도구와 긴 문맥 메모리를 줄이는 연구가 눈길을 끌었습니다."
  나쁜 예: "오늘은 코딩 에이전트 평가와 하네스 자기개선 연구가 중심입니다." (전문 용어만 나열, 어색한 서술어)
- "흐름이 두드러집니다", "눈에 띕니다", "넓어지고 있습니다", "다듬어지고 있습니다", "이어집니다" 같은 막연한 서술어를 쓰지 않는다.
- themes의 name은 문장이 아니라 12자 안팎의 명사구로 쓴다. 예: "코딩 에이전트 평가", "긴 문맥 추론 효율화".
- themes의 explanation은 두 문장. 어떤 리포와 논문이 무엇을 했는지 구체적으로 쓴다.
- themes는 정확히 3개. ids에는 가장 관련 깊은 항목을 최대 3개만 넣는다.

논문과 기업 발표:
- headline: 핵심을 한 문장으로.
- body: 두세 문장. 논문은 기존과 무엇이 달라졌는지와 연구자·개발자에게 주는 의미를, 발표는 개발자에게 생기는 변화를 쓴다.
- 논문은 중요한 순서로 최대 5편. 발표는 의미 있는 것만 최대 5건이며, 패치 수준 릴리스와 내용을 알 수 없는 글은 뺀다.

출력은 아래 형태의 JSON 하나만:
{{
 "headline": "오늘의 흐름 한 문장",
 "themes": [{{"name": "명사구", "explanation": "두 문장", "ids": ["G1", "P2"]}}],
 "github": [{{"id": "G1", "headline": "...", "body": "...", "tech": ["...", "..."]}}],
 "github_rest": [{{"id": "G9", "ai_related": false, "one_line": "..."}}],
 "papers": [{{"id": "P1", "headline": "...", "body": "..."}}],
 "news": [{{"id": "N1", "headline": "...", "body": "..."}}]
}}"""


def build_items(collected):
    """Give every candidate a short id: G1.., P1.., N1.."""
    items = {}
    for prefix, kind in (("G", "github"), ("P", "papers"), ("N", "news")):
        for i, item in enumerate(collected.get(kind, []), 1):
            items[f"{prefix}{i}"] = item
    return items


def _for_model(items):
    out = {}
    for key, item in items.items():
        fields = {"G": REPO_FIELDS, "P": PAPER_FIELDS, "N": NEWS_FIELDS}[key[0]]
        out[key] = {f: item[f] for f in fields if item.get(f) not in (None, "", [], {}, False)}
    return out


def _post(payload):
    req = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"],
                 "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(resp.read().decode("utf-8"))


def call_model(items, today, post=None, model=None):
    """One request, one retry. Returns (parsed JSON, token usage)."""
    post = post or _post
    payload = {
        "model": model or os.environ.get("OPENAI_MODEL") or DEFAULT_MODEL,
        "instructions": SYSTEM_PROMPT.format(today=today),
        "input": json.dumps(_for_model(items), ensure_ascii=False),
        "max_output_tokens": MAX_OUTPUT_TOKENS,
        "text": {"format": {"type": "json_object"}},
    }
    last = None
    for _ in range(2):
        try:
            resp = post(payload)
            text = "".join(part.get("text", "")
                           for out in resp.get("output", []) if out.get("type") == "message"
                           for part in out.get("content", []))
            parsed = json.loads(text)
            if not isinstance(parsed, dict):
                raise ValueError("model output is not a JSON object")
            return parsed, resp.get("usage") or {}
        except Exception as e:  # network error, HTTP error, truncated or non-JSON output
            last = e
    # str(last) never contains the key: urllib errors carry the URL and status only.
    raise RuntimeError(f"summarize failed twice: {type(last).__name__}: {last}")
