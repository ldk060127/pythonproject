import datetime
import html
import json
import os
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
import requests
from bs4 import BeautifulSoup
import pandas as pd
import streamlit as st

st.set_page_config(page_title="스마트 냉장고", page_icon="🧊", layout="wide")

# 냉장고 외 모든 UI(호버, 포커스, 탭, 버튼, 상단바, 드롭다운)를 무채색으로 강제 고정
st.markdown(
    """
    <style>
    :root {
        --primary-color: #27272A !important;
    }
    /* 최상단 데코 라인 무채색 변경 */
    div[data-testid="stDecoration"] {
        background: linear-gradient(90deg, #18181B, #71717A) !important;
    }
    /* 모든 버튼(기본 + 마우스 호버 + 클릭 포커스) 무채색 */
    div.stButton > button[kind="primary"],
    div.stButton > button[data-testid="baseButton-primary"] {
        background-color: #18181B !important;
        border-color: #18181B !important;
        color: #FFFFFF !important;
    }
    div.stButton > button[kind="primary"]:hover,
    div.stButton > button[data-testid="baseButton-primary"]:hover,
    div.stButton > button[kind="primary"]:focus,
    div.stButton > button[data-testid="baseButton-primary"]:focus {
        background-color: #3F3F46 !important;
        border-color: #3F3F46 !important;
        color: #FFFFFF !important;
        box-shadow: none !important;
    }
    div.stButton > button[kind="secondary"],
    div.stButton > button[data-testid="baseButton-secondary"] {
        background-color: #F4F4F5 !important;
        border-color: #D4D4D8 !important;
        color: #18181B !important;
    }
    div.stButton > button[kind="secondary"]:hover,
    div.stButton > button[data-testid="baseButton-secondary"]:hover,
    div.stButton > button[kind="secondary"]:focus,
    div.stButton > button[data-testid="baseButton-secondary"]:focus {
        background-color: #E4E4E7 !important;
        border-color: #27272A !important;
        color: #18181B !important;
        box-shadow: none !important;
    }
    /* 탭(재료 넣기 / 수정·삭제) 선택 및 마우스 호버 색상 무채색 */
    button[data-baseweb="tab"],
    button[data-baseweb="tab"]:hover,
    button[data-baseweb="tab"]:focus,
    button[data-baseweb="tab"][aria-selected="true"] {
        color: #18181B !important;
    }
    button[data-baseweb="tab"]:hover p,
    button[data-baseweb="tab"][aria-selected="true"] p {
        color: #18181B !important;
        font-weight: 700 !important;
    }
    div[data-baseweb="tab-highlight"] {
        background-color: #18181B !important;
    }
    /* 입력창, 셀렉트박스, 멀티셀렉트(재료 선택), 날짜입력 호버 및 포커스 테두리 무채색 */
    div[data-baseweb="input"]:hover,
    div[data-baseweb="input"]:focus-within,
    div[data-baseweb="base-input"]:hover,
    div[data-baseweb="base-input"]:focus-within,
    div[data-baseweb="select"] > div:hover,
    div[data-baseweb="select"] > div:focus-within {
        border-color: #27272A !important;
        box-shadow: 0 0 0 1px #27272A !important;
    }
    /* Multiselect 선택 태그 무채색 */
    span[data-baseweb="tag"] {
        background-color: #27272A !important;
        color: #FFFFFF !important;
    }
    span[data-baseweb="tag"] span,
    span[data-baseweb="tag"] svg {
        color: #FFFFFF !important;
        fill: #FFFFFF !important;
    }
    /* 라디오 버튼(냉장/냉동) 선택 점 및 호버 무채색 */
    div[role="radiogroup"] label[data-baseweb="radio"] > div:first-child {
        border-color: #27272A !important;
    }
    div[role="radiogroup"] label[data-baseweb="radio"] > div:first-child > div {
        background-color: #18181B !important;
    }
    /* 기본 알림창(stAlert) 무채색 */
    div[data-testid="stAlert"] {
        background-color: #F4F4F5 !important;
        color: #18181B !important;
        border: 1px solid #D4D4D8 !important;
    }
    div[data-testid="stAlert"] svg {
        fill: #3F3F46 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

DATA_FILE = "fridge_data.json"

# 1. 확장 식재료 DB (80종: 냉장/냉동 기본 소비기한 & 아이콘)
SHELF_LIFE_DB = {
    "우유": {"냉장": 10, "냉동": 30, "icon": "🥛"},
    "계란": {"냉장": 21, "냉동": 30, "icon": "🥚"},
    "달걀": {"냉장": 21, "냉동": 30, "icon": "🥚"},
    "메추리알": {"냉장": 14, "냉동": 30, "icon": "🥚"},
    "치즈": {"냉장": 30, "냉동": 60, "icon": "🧀"},
    "슬라이스치즈": {"냉장": 45, "냉동": 90, "icon": "🧀"},
    "모짜렐라치즈": {"냉장": 21, "냉동": 90, "icon": "🧀"},
    "버터": {"냉장": 60, "냉동": 180, "icon": "🧈"},
    "요거트": {"냉장": 10, "냉동": 30, "icon": "🍨"},
    "생크림": {"냉장": 7, "냉동": 30, "icon": "🥛"},
    "두부": {"냉장": 7, "냉동": 30, "icon": "🧊"},
    "순두부": {"냉장": 5, "냉동": 20, "icon": "🧊"},
    "콩나물": {"냉장": 4, "냉동": 14, "icon": "🌱"},
    "숙주": {"냉장": 3, "냉동": 14, "icon": "🌱"},
    "김치": {"냉장": 60, "냉동": 120, "icon": "🥬"},
    "깍두기": {"냉장": 45, "냉동": 90, "icon": "🟥"},
    "단무지": {"냉장": 30, "냉동": 60, "icon": "🟨"},
    "어묵": {"냉장": 7, "냉동": 45, "icon": "🍢"},
    "맛살": {"냉장": 10, "냉동": 45, "icon": "🦀"},
    "햄": {"냉장": 14, "냉동": 60, "icon": "🍖"},
    "소시지": {"냉장": 14, "냉동": 60, "icon": "🌭"},
    "베이컨": {"냉장": 10, "냉동": 60, "icon": "🥓"},
    "대파": {"냉장": 7, "냉동": 45, "icon": "🧅"},
    "쪽파": {"냉장": 5, "냉동": 30, "icon": "🧅"},
    "양파": {"냉장": 14, "냉동": 45, "icon": "🧅"},
    "마늘": {"냉장": 21, "냉동": 90, "icon": "🧄"},
    "다진마늘": {"냉장": 14, "냉동": 90, "icon": "🧄"},
    "감자": {"냉장": 14, "냉동": 30, "icon": "🥔"},
    "고구마": {"냉장": 14, "냉동": 45, "icon": "🍠"},
    "당근": {"냉장": 14, "냉동": 45, "icon": "🥕"},
    "애호박": {"냉장": 7, "냉동": 30, "icon": "🥒"},
    "오이": {"냉장": 7, "냉동": 20, "icon": "🥒"},
    "가지": {"냉장": 5, "냉동": 30, "icon": "🍆"},
    "무": {"냉장": 14, "냉동": 45, "icon": "🥬"},
    "배추": {"냉장": 14, "냉동": 45, "icon": "🥬"},
    "양배추": {"냉장": 14, "냉동": 45, "icon": "🥬"},
    "상추": {"냉장": 4, "냉동": 14, "icon": "🥬"},
    "깻잎": {"냉장": 5, "냉동": 20, "icon": "🍃"},
    "시금치": {"냉장": 4, "냉동": 30, "icon": "🌿"},
    "부추": {"냉장": 4, "냉동": 30, "icon": "🌿"},
    "청양고추": {"냉장": 10, "냉동": 60, "icon": "🌶️"},
    "파프리카": {"냉장": 10, "냉동": 45, "icon": "🫑"},
    "피망": {"냉장": 10, "냉동": 45, "icon": "🫑"},
    "브로콜리": {"냉장": 5, "냉동": 45, "icon": "🥦"},
    "토마토": {"냉장": 7, "냉동": 45, "icon": "🍅"},
    "방울토마토": {"냉장": 7, "냉동": 45, "icon": "🍅"},
    "버섯": {"냉장": 5, "냉동": 30, "icon": "🍄"},
    "팽이버섯": {"냉장": 5, "냉동": 30, "icon": "🍄"},
    "새송이버섯": {"냉장": 7, "냉동": 30, "icon": "🍄"},
    "표고버섯": {"냉장": 7, "냉동": 45, "icon": "🍄"},
    "삼겹살": {"냉장": 4, "냉동": 60, "icon": "🥓"},
    "목살": {"냉장": 4, "냉동": 60, "icon": "🥩"},
    "돼지고기": {"냉장": 4, "냉동": 60, "icon": "🥩"},
    "다짐육": {"냉장": 2, "냉동": 45, "icon": "🥩"},
    "소고기": {"냉장": 4, "냉동": 90, "icon": "🥩"},
    "차돌박이": {"냉장": 3, "냉동": 60, "icon": "🥩"},
    "닭가슴살": {"냉장": 3, "냉동": 60, "icon": "🍗"},
    "닭다리살": {"냉장": 3, "냉동": 60, "icon": "🍗"},
    "닭볶음탕용": {"냉장": 3, "냉동": 60, "icon": "🍗"},
    "오리고기": {"냉장": 4, "냉동": 60, "icon": "🍖"},
    "새우": {"냉장": 2, "냉동": 60, "icon": "🦐"},
    "오징어": {"냉장": 2, "냉동": 60, "icon": "🦑"},
    "고등어": {"냉장": 2, "냉동": 60, "icon": "🐟"},
    "연어": {"냉장": 2, "냉동": 45, "icon": "🍣"},
    "갈치": {"냉장": 2, "냉동": 60, "icon": "🐟"},
    "바지락": {"냉장": 2, "냉동": 30, "icon": "🐚"},
    "꽃게": {"냉장": 2, "냉동": 45, "icon": "🦀"},
    "사과": {"냉장": 14, "냉동": 60, "icon": "🍎"},
    "딸기": {"냉장": 4, "냉동": 60, "icon": "🍓"},
    "바나나": {"냉장": 5, "냉동": 45, "icon": "🍌"},
    "포도": {"냉장": 7, "냉동": 60, "icon": "🍇"},
    "블루베리": {"냉장": 7, "냉동": 90, "icon": "🫐"},
    "귤": {"냉장": 14, "냉동": 45, "icon": "🍊"},
    "레몬": {"냉장": 21, "냉동": 60, "icon": "🍋"},
    "수박": {"냉장": 5, "냉동": 30, "icon": "🍉"},
    "복숭아": {"냉장": 5, "냉동": 45, "icon": "🍑"},
    "식빵": {"냉장": 5, "냉동": 30, "icon": "🍞"},
    "또띠아": {"냉장": 14, "냉동": 60, "icon": "🫓"},
    "떡국떡": {"냉장": 7, "냉동": 60, "icon": "⚪"},
    "떡볶이떡": {"냉장": 7, "냉동": 60, "icon": "🥢"},
    "우동사리": {"냉장": 14, "냉동": 60, "icon": "🍜"},
    "만두": {"냉장": 5, "냉동": 90, "icon": "🥟"},
    "돈까스": {"냉장": 3, "냉동": 60, "icon": "🍛"},
    "볶음밥": {"냉장": 3, "냉동": 90, "icon": "🍚"},
    "아이스크림": {"냉장": 1, "냉동": 90, "icon": "🍨"},
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
}

def clean_html(raw_html):
    return "\n".join(line.strip() for line in raw_html.splitlines() if line.strip())

def highlight_matched_ingredients(text, chosen_ingredients):
    escaped = html.escape(text)
    if not chosen_ingredients:
        return escaped
    unique_ings = sorted({ing.strip() for ing in chosen_ingredients if ing.strip()}, key=len, reverse=True)
    if not unique_ings:
        return escaped
    pattern = re.compile("(" + "|".join(re.escape(ing) for ing in unique_ings) + ")")
    return pattern.sub(
        r"<b style='color:#09090B; font-weight:800; background:#E4E4E7; padding:0 4px; border-radius:4px;'>\1</b>",
        escaped,
    )

def with_eul_reul(word):
    w = word.strip()
    if not w:
        return w
    last_char = w[-1]
    if "가" <= last_char <= "힣":
        has_batchim = (ord(last_char) - ord("가")) % 28 != 0
        return f"{w}{'을' if has_batchim else '를'}"
    return f"{w}를"

def get_icon(name):
    if name in SHELF_LIFE_DB:
        return SHELF_LIFE_DB[name]["icon"]
    for k, v in SHELF_LIFE_DB.items():
        if k in name:
            return v["icon"]
    if any(w in name for w in ["국", "탕", "찌개", "전골"]):
        return "🍲"
    if any(w in name for w in ["빵", "케이크", "쿠키", "베이글", "와플", "크로와상"]):
        return "🥐"
    if any(w in name for w in ["주스", "음료", "콜라", "사이다", "커피", "차", "맥주"]):
        return "🥤"
    if any(w in name for w in ["고기", "살", "갈비", "스테이크", "족발", "보쌈"]):
        return "🥩"
    if any(w in name for w in ["회", "어", "조개", "게", "낙지", "문어", "전복", "장"]):
        return "🐟"
    if any(w in name for w in ["면", "파스타", "라면", "국수", "스파게티"]):
        return "🍝"
    if any(w in name for w in ["떡", "한과", "약과"]):
        return "🍡"
    if any(w in name for w in ["소스", "드레싱", "잼", "청", "케첩", "마요네즈"]):
        return "🫙"
    return "🥗"

def format_status(days_left):
    if days_left is None:
        return ""
    if days_left < 0:
        return f"🚨 만료 (D+{-days_left})"
    elif days_left == 0:
        return "🔥 오늘까지! (D-Day)"
    elif days_left <= 3:
        return f"⚠️ 임박 (D-{days_left})"
    else:
        return f"🌿 여유 (D-{days_left})"

def refresh_items(items):
    today = datetime.date.today()
    refreshed = []
    for item in items:
        new_item = dict(item)
        exp_str = str(item.get("소비기한", "")).strip()
        if not exp_str:
            new_item["소비기한"] = ""
            new_item["남은일수"] = None
            new_item["상태"] = ""
        else:
            try:
                exp_date = datetime.datetime.strptime(exp_str, "%Y-%m-%d").date()
                days_left = (exp_date - today).days
                new_item["남은일수"] = days_left
                new_item["상태"] = format_status(days_left)
            except Exception:
                new_item["소비기한"] = ""
                new_item["남은일수"] = None
                new_item["상태"] = ""
        refreshed.append(new_item)
    return refreshed

def lookup_shelf_life_online(name, storage="냉장"):
    query = urllib.parse.quote(f"{name} {storage} 소비기한 보관기간")
    url = f"https://search.naver.com/search.naver?query={query}"
    try:
        res = requests.get(url, headers=HEADERS, timeout=5)
        soup = BeautifulSoup(res.text, "html.parser")
        text = soup.get_text(" ", strip=True)
        snippets = re.findall(r".{0,25}(?:소비기한|유통기한|보관|냉장|냉동).{0,35}", text)
        candidate_days = []
        for snip in snippets[:25]:
            for num_str, unit in re.findall(r"(\d+)\s*(일|주|주일|개월|달)", snip):
                num = int(num_str)
                if num <= 0:
                    continue
                if unit == "일" and 1 <= num <= 365:
                    candidate_days.append(num)
                elif unit in ("주", "주일") and 1 <= num <= 52:
                    candidate_days.append(num * 7)
                elif unit in ("개월", "달") and 1 <= num <= 24:
                    candidate_days.append(num * 30)
        if candidate_days:
            candidate_days.sort()
            if storage == "냉동":
                filtered = [d for d in candidate_days if d >= 14] or candidate_days
                return filtered[len(filtered) // 2], True
            else:
                filtered = [d for d in candidate_days if d <= 30] or candidate_days
                return filtered[len(filtered) // 2], True
    except Exception:
        pass
    return None, False

def calculate_expiry(ingredient_name, purchase_date_obj, storage="냉장", custom_input="", use_online_search=True):
    name = ingredient_name.strip()
    purchase_date = purchase_date_obj if isinstance(purchase_date_obj, datetime.date) else datetime.date.today()
    purchase_date_str = purchase_date.strftime("%Y-%m-%d")

    custom_str = str(custom_input).strip() if custom_input else ""
    source_note = ""
    expiry_date = None

    if custom_str:
        if re.match(r"^\d{4}-\d{2}-\d{2}$", custom_str):
            try:
                expiry_date = datetime.datetime.strptime(custom_str, "%Y-%m-%d").date()
                source_note = f"✍️ 직접 입력하신 만료일({custom_str})을 적용했습니다."
            except ValueError:
                pass
        if expiry_date is None:
            num_match = re.search(r"\d+", custom_str)
            if num_match:
                days_val = int(num_match.group())
                expiry_date = purchase_date + datetime.timedelta(days=days_val)
                source_note = f"✍️ 직접 입력하신 보관일수({days_val}일)를 적용했습니다."

    if expiry_date is None:
        info = SHELF_LIFE_DB.get(name)
        if not info:
            for k, v in SHELF_LIFE_DB.items():
                if k in name:
                    info = v
                    break
        if info:
            shelf_days = info[storage]
            expiry_date = purchase_date + datetime.timedelta(days=shelf_days)
            source_note = f"📚 내장 DB 기준({storage} {shelf_days}일)을 적용했습니다."

    if expiry_date is None:
        if use_online_search:
            found_days, ok = lookup_shelf_life_online(name, storage)
            if ok and found_days:
                expiry_date = purchase_date + datetime.timedelta(days=found_days)
                source_note = f"🔍 실시간 웹 검색으로 찾은 소비기한({storage} 약 {found_days}일)을 적용했습니다."
            else:
                source_note = "⚠️ 웹 검색 결과가 없어 소비기한을 빈칸으로 두었습니다."
        else:
            source_note = "📌 소비기한 정보가 없어 빈칸으로 두었습니다."

    if expiry_date is not None:
        expiry_str = expiry_date.strftime("%Y-%m-%d")
        days_left = (expiry_date - datetime.date.today()).days
    else:
        expiry_str = ""
        days_left = None

    return {
        "보관": storage,
        "재료명": name,
        "아이콘": get_icon(name),
        "구매일": purchase_date_str,
        "소비기한": expiry_str,
        "남은일수": days_left,
        "상태": format_status(days_left),
        "안내": source_note
    }

def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return refresh_items(json.load(f))
        except Exception:
            pass
    today = datetime.date.today()
    return [
        calculate_expiry("우유", today - datetime.timedelta(days=8), "냉장", use_online_search=False),
        calculate_expiry("삼겹살", today - datetime.timedelta(days=2), "냉장", use_online_search=False),
        calculate_expiry("대파", today - datetime.timedelta(days=5), "냉장", use_online_search=False),
        calculate_expiry("만두", today - datetime.timedelta(days=10), "냉동", use_online_search=False),
        calculate_expiry("닭가슴살", today - datetime.timedelta(days=5), "냉동", use_online_search=False),
    ]

def save_data(items):
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

# 2. 크롤링된 구어체·사투리·특수번호를 제거하고 표준 반말('~한다.')로 정제하는 함수
CIRCLE_NUM_RE = r"[\u2460-\u24FF\u2776-\u2793\u3251-\u32BF]"

def normalize_single_sentence(raw_sentence):
    t = re.sub(CIRCLE_NUM_RE, " ", raw_sentence)
    t = re.sub(r"^\s*(?:step\s*)?\d+\s*[.):\-]\s*", "", t, flags=re.IGNORECASE)
    t = re.sub(r"[※▶★☆♥♡]+.*$", "", t)
    t = re.sub(r"\([^)]*사진[^)]*\)", "", t)
    t = re.sub(r"[~!?]+", " ", t)
    t = re.sub(r"\.{2,}", " ", t)
    t = re.sub(r"\s+", " ", t).strip(" .,")

    if len(t) < 4:
        return ""

    slang_map = [
        (r"아빠\s*숟가락|아빠\s*수저", "큰술"),
        (r"밥\s*숟가락|밥\s*수저", "큰술"),
        (r"티\s*스푼|커피\s*스푼", "작은술"),
        (r"바울에", "볼에"),
        (r"삽겹살", "삼겹살"),
        (r"사진의\s*분량대로|사진처럼", "분량대로"),
        (r"이제\s*요기에|요기에|여기에다가", "여기에"),
        (r"양념을\s*할\s*껀디요|양념을\s*할\s*건데요|양념을\s*할건데요", "양념한다"),
        (r"할\s*껀디요|할\s*건데요|할건데요", "한다"),
        (r"맛난디|맛있는데", "맛있으므로"),
        (r"주시와유|주세유|주셔요", "준다"),
        (r"해\s*줍시다|합시다", "한다"),
        (r"준비해\s*줍시다|준비합시다", "준비한다"),
        (r"넣어\s*줍시다|넣읍시다", "넣는다"),
        (r"볶아\s*줍시다|볶읍시다", "볶는다"),
        (r"무쳐\s*줍시다|무칩시다", "무친다"),
        (r"생략\s*가능합니다|생략\s*가능해요|생략\s*가능|생략해도\s*됩니다|생략해도\s*돼요", "생략한다"),
    ]
    for pat, rep in slang_map:
        t = re.sub(pat, rep, t)

    t = re.sub(r"\s+", " ", t).strip(" .,")
    if len(t) < 4:
        return ""

    verb_replacements = [
        (r"(?:해|하)\s*주세요$", "한다"),
        (r"(?:해|하)\s*준다$", "한다"),
        (r"주시면\s*됩니다$", "한다"),
        (r"하시면\s*됩니다$", "한다"),
        (r"하면\s*됩니다$", "한다"),
        (r"하면\s*된다$", "한다"),
        (r"됩니다$", "된다"),
        (r"돼요$", "된다"),
        (r"합니다$", "한다"),
        (r"해요$", "한다"),
        (r"좋아요$", "좋다"),
        (r"괜찮아요$", "괜찮다"),
        (r"맛있어요$", "맛있다"),
        (r"(?:줄\s*거|할\s*거|될\s*거)(?:예요|에요)$", r"\1다"),
        (r"(?:예요|에요)$", "이다"),
        (r"(?:더라구요|더라고요|던데요)$", "다"),
        (r"만듭니다$", "만든다"), (r"만드세요$", "만든다"), (r"만들어요$", "만든다"),
        (r"넣습니다$", "넣는다"), (r"넣으세요$", "넣는다"), (r"넣어요$", "넣는다"), (r"넣어\s*준다$", "넣는다"),
        (r"볶습니다$", "볶는다"), (r"볶으세요$", "볶는다"), (r"볶아요$", "볶는다"), (r"볶아\s*준다$", "볶는다"),
        (r"끓입니다$", "끓인다"), (r"끓이세요$", "끓인다"), (r"끓여요$", "끓인다"), (r"끓여\s*준다$", "끓인다"),
        (r"썹니다$", "썬다"), (r"썰어\s*주세요$", "썬다"), (r"썰어요$", "썬다"), (r"썰으세요$", "썬다"), (r"썰어\s*준다$", "썬다"),
        (r"자릅니다$", "자른다"), (r"자르세요$", "자른다"), (r"잘라\s*주세요$", "자른다"), (r"잘라요$", "자른다"),
        (r"섞습니다$", "섞는다"), (r"섞으세요$", "섞는다"), (r"섞어\s*주세요$", "섞는다"), (r"섞어요$", "섞는다"), (r"섞어\s*준다$", "섞는다"),
        (r"무칩니다$", "무친다"), (r"무치세요$", "무친다"), (r"무쳐\s*주세요$", "무친다"), (r"무쳐요$", "무친다"), (r"무쳐\s*준다$", "무친다"),
        (r"굽습니다$", "굽는다"), (r"구우세요$", "굽는다"), (r"구워\s*주세요$", "굽는다"), (r"구워요$", "굽는다"), (r"구워\s*준다$", "굽는다"),
        (r"부칩니다$", "부친다"), (r"부치세요$", "부친다"), (r"부쳐\s*주세요$", "부친다"), (r"부쳐요$", "부친다"), (r"부쳐\s*준다$", "부친다"),
        (r"씻습니다$", "씻는다"), (r"씻으세요$", "씻는다"), (r"씻어\s*주세요$", "씻는다"), (r"씻어요$", "씻는다"), (r"씻어\s*준다$", "씻는다"),
        (r"다집니다$", "다진다"), (r"다지세요$", "다진다"), (r"다져\s*주세요$", "다진다"), (r"다져요$", "다진다"),
        (r"올립니다$", "올린다"), (r"올리세요$", "올린다"), (r"올려\s*주세요$", "올린다"), (r"올려요$", "올린다"), (r"올려\s*준다$", "올린다"),
        (r"뿌립니다$", "뿌린다"), (r"뿌리세요$", "뿌린다"), (r"뿌려\s*주세요$", "뿌린다"), (r"뿌려요$", "뿌린다"), (r"뿌려\s*준다$", "뿌린다"),
        (r"담습니다$", "담는다"), (r"담으세요$", "담는다"), (r"담아\s*주세요$", "담는다"), (r"담아요$", "담는다"), (r"담아\s*준다$", "담는다"),
        (r"덜어냅니다$", "덜어낸다"), (r"덜어내세요$", "덜어낸다"), (r"덜어내요$", "덜어낸다"),
        (r"익힙니다$", "익힌다"), (r"익히세요$", "익힌다"), (r"익혀\s*주세요$", "익힌다"), (r"익혀요$", "익힌다"), (r"익혀\s*준다$", "익힌다"),
        (r"줄입니다$", "줄인다"), (r"줄이세요$", "줄인다"), (r"줄여\s*주세요$", "줄인다"), (r"줄여요$", "줄인다"),
        (r"재웁니다$", "재운다"), (r"재우세요$", "재운다"), (r"재워\s*주세요$", "재운다"), (r"재워요$", "재운다"),
        (r"졸입니다$", "졸인다"), (r"졸이세요$", "졸인다"), (r"졸여\s*주세요$", "졸인다"), (r"졸여요$", "졸인다"),
        (r"데칩니다$", "데친다"), (r"데치세요$", "데친다"), (r"데쳐\s*주세요$", "데친다"), (r"데쳐요$", "데친다"),
        (r"줍니다$", "준다"), (r"주세요$", "준다"), (r"줘요$", "준다"),
        (r"완성입니다$", "완성한다"), (r"완성이에요$", "완성한다"), (r"완성$", "완성한다"),
        (r"생략$", "생략한다"),
        (r"넣기$", "넣는다"), (r"볶기$", "볶는다"), (r"끓이기$", "끓인다"),
        (r"썰기$", "썬다"), (r"자르기$", "자른다"), (r"섞기$", "섞는다"),
        (r"굽기$", "굽는다"), (r"씻기$", "씻는다"), (r"다지기$", "다진다"),
        (r"올리기$", "올린다"), (r"뿌리기$", "뿌린다"), (r"담기$", "담는다"),
        (r"익히기$", "익힌다"), (r"준비하기$", "준비한다"), (r"손질하기$", "손질한다"),
        (r"마무리하기$", "마무리한다"), (r"완성하기$", "완성한다"),
        (r"으세요$", "는다"), (r"세요$", "한다"),
        (r"습니다$", "한다"), (r"ㅂ니다$", "한다"),
        (r"(?:았|었|였)어요$", "았다"),
        (r"어요$", "한다"), (r"아요$", "한다"), (r"여요$", "한다"),
        (r"것$", "것이다"),
    ]

    matched_verb = False
    for pattern, repl in verb_replacements:
        if re.search(pattern, t):
            t = re.sub(pattern, repl, t)
            matched_verb = True
            break

    if not matched_verb:
        # 이미 '~다'로 끝나는 동사/형용사(자른다, 만다, 좋다, 익힌다 등)는 그대로 마침표만 붙임
        if re.search(r"[가-힣]다$", t) and not re.search(r"(?:사이다|체다|고다)$", t):
            return t + "."
        if re.search(r"(?:\d+\s*(?:T|t|큰술|작은술|스푼|개|g|ml|컵)|마늘|간장|고추장|고춧가루|설탕|소금|후추|미림|맛술|올리고당|참기름)$", t):
            return f"{with_eul_reul(t)} 준비한다."
        if t.endswith(("기", "음", "함")):
            t = t[:-1] + "한다"
        else:
            t = t + "한다"

    return t + "."

def extract_clean_steps(raw_blocks, max_steps=4):
    sentences = []
    for block in raw_blocks:
        parts = re.split(rf"{CIRCLE_NUM_RE}|\n", block)
        for p in parts:
            sub_sents = re.split(r"(?<!\d)[.!?]+(?!\d)", p)
            for s in sub_sents:
                cleaned = normalize_single_sentence(s)
                if cleaned and cleaned not in sentences:
                    sentences.append(cleaned)
                if len(sentences) >= max_steps:
                    break
            if len(sentences) >= max_steps:
                break
        if len(sentences) >= max_steps:
            break
    return [f"{idx}. {s}" for idx, s in enumerate(sentences, 1)]

# 3. 3대 레시피 크롤러
def fetch_10000recipe_detail(item_tuple):
    title, detail_url, ingredients = item_tuple
    ing_joined = ", ".join(ingredients)
    ing_obj = with_eul_reul(ing_joined)
    try:
        res = requests.get(detail_url, headers=HEADERS, timeout=5)
        soup = BeautifulSoup(res.text, "html.parser")
        ing_list = []
        for li in soup.select("div.ready_ingre3 ul li")[:6]:
            txt = re.sub(r"\s+", " ", li.get_text(" ", strip=True)).replace("구매", "").strip()
            if txt:
                ing_list.append(txt)
        ing_summary = ", ".join(ing_list) if ing_list else ing_joined

        raw_blocks = [st_tag.get_text(" ", strip=True) for st_tag in soup.select("div.view_step_cont")[:6]]
        steps = extract_clean_steps(raw_blocks, max_steps=4)

        if not steps:
            steps = [
                f"1. {ing_obj} 먹기 좋은 크기로 손질한다.",
                "2. 달군 팬에 기름을 두르고 중불에서 노릇하게 볶는다.",
                "3. 간장·다진마늘·후추로 간을 맞춰 한 번 더 볶아 완성한다."
            ]
        return {
            "출처": "만개의 레시피",
            "이모지": "🍳",
            "레시피명": title,
            "재료요약": ing_summary,
            "조리법": steps,
            "링크": detail_url
        }
    except Exception:
        return None

def crawl_10000recipe_combo(ingredients, limit=8):
    encoded = urllib.parse.quote(" ".join(ingredients))
    url = f"https://www.10000recipe.com/recipe/list.html?q={encoded}&order=reco"
    targets = []
    try:
        res = requests.get(url, headers=HEADERS, timeout=5)
        soup = BeautifulSoup(res.text, "html.parser")
        for item in soup.select("ul.common_sp_list_ul > li.common_sp_list_li")[:limit]:
            t = item.select_one("div.common_sp_caption_tit")
            a = item.select_one("a.common_sp_link")
            if t and a:
                targets.append((t.get_text(strip=True), "https://www.10000recipe.com" + a["href"], ingredients))
    except Exception:
        pass
    results = []
    if targets:
        with ThreadPoolExecutor(max_workers=6) as ex:
            for r in ex.map(fetch_10000recipe_detail, targets):
                if r:
                    results.append(r)
    return results

def crawl_homefoodwiki_combo(ingredients, limit=6):
    results = []
    ing_joined = ", ".join(ingredients)
    encoded = urllib.parse.quote(" ".join(ingredients))
    url = f"https://homefoodwiki.com/?s={encoded}"
    try:
        res = requests.get(url, headers=HEADERS, timeout=5)
        soup = BeautifulSoup(res.text, "html.parser")
        seen = set()
        for a in soup.select("article a, h2 a, h3 a"):
            title = a.get_text(strip=True)
            href = a.get("href", "")
            if title and href.startswith("http") and any(ing in title for ing in ingredients) and title not in seen:
                seen.add(title)
                steps = []
                try:
                    d_res = requests.get(href, headers=HEADERS, timeout=4)
                    d_soup = BeautifulSoup(d_res.text, "html.parser")
                    paras = [p.get_text(strip=True) for p in d_soup.select("div.entry-content p, div.entry-content li") if len(p.get_text(strip=True)) > 15]
                    steps = extract_clean_steps(paras[:5], max_steps=3)
                except Exception:
                    pass
                if not steps:
                    steps = [
                        f"1. {with_eul_reul(ing_joined)} 깨끗이 씻어 먹기 좋게 손질한다.",
                        "2. 센 불에서 빠르게 익혀 식감을 살린 뒤 기본 양념으로 마무리한다."
                    ]
                results.append({
                    "출처": "집밥백과",
                    "이모지": "📖",
                    "레시피명": title,
                    "재료요약": f"{ing_joined}, 기본 집밥 양념",
                    "조리법": steps,
                    "링크": href
                })
                if len(results) >= limit:
                    break
    except Exception:
        pass
    return results

def crawl_ddukddak_combo(ingredients, limit=6):
    results = []
    ing_joined = ", ".join(ingredients)
    query = urllib.parse.quote(f"뚝딱이형 {' '.join(ingredients)} 레시피")
    search_url = f"https://search.naver.com/search.naver?where=view&query={query}"
    try:
        res = requests.get(search_url, headers=HEADERS, timeout=5)
        soup = BeautifulSoup(res.text, "html.parser")
        titles = soup.select("a.title_link")
        descs = soup.select("div.dsc_area, a.dsc_link")
        for idx in range(min(limit, len(titles))):
            title = titles[idx].get_text(strip=True)
            href = titles[idx].get("href", "")
            post_url = href if href.startswith("http") else search_url
            snippet = descs[idx].get_text(" ", strip=True) if idx < len(descs) else ""
            steps = extract_clean_steps([snippet], max_steps=3) if snippet else []
            if not steps:
                steps = [
                    f"1. {with_eul_reul(ing_joined)} 한입 크기로 썰어 팬에 올린다.",
                    "2. 설탕 1스푼, 간장 2스푼, 굴소스 1스푼을 넣고 강불에 3분간 볶아 완성한다."
                ]
            results.append({
                "출처": "뚝딱 레시피",
                "이모지": "⚡",
                "레시피명": title,
                "재료요약": f"{ing_joined}, 간장·설탕·굴소스",
                "조리법": steps,
                "링크": post_url
            })
    except Exception:
        pass
    return results

def search_combo_recipes(ingredients):
    all_recipes = []
    all_recipes.extend(crawl_10000recipe_combo(ingredients, limit=8))
    all_recipes.extend(crawl_homefoodwiki_combo(ingredients, limit=6))
    all_recipes.extend(crawl_ddukddak_combo(ingredients, limit=6))

    existing_titles = {r["레시피명"] for r in all_recipes}

    if len(all_recipes) < 4 and len(ingredients) >= 4:
        for r in crawl_10000recipe_combo(ingredients[:3], limit=6):
            if r["레시피명"] not in existing_titles:
                all_recipes.append(r)
                existing_titles.add(r["레시피명"])

    if len(all_recipes) < 4 and len(ingredients) >= 2:
        for r in crawl_10000recipe_combo(ingredients[:2], limit=6):
            if r["레시피명"] not in existing_titles:
                all_recipes.append(r)
                existing_titles.add(r["레시피명"])

    combo_text = " · ".join(ingredients)
    ing_joined = ", ".join(ingredients)
    ing_obj = with_eul_reul(ing_joined)
    q_encoded = urllib.parse.quote(" ".join(ingredients))

    if not all_recipes:
        all_recipes = [
            {
                "출처": "만개의 레시피",
                "이모지": "🍳",
                "레시피명": f"{combo_text} 특제 간장 볶음",
                "재료요약": f"{ing_joined}, 진간장 2T, 다진마늘 1T, 올리고당 1T, 참기름",
                "조리법": [
                    f"1. {ing_obj} 먹기 좋은 한입 크기로 썰어 준비한다.",
                    "2. 중불로 달군 팬에 식용유를 두르고 재료를 넣어 3분간 볶는다.",
                    "3. 간장·다진마늘·올리고당을 넣고 양념이 배어들 때까지 2분 더 볶아 완성한다."
                ],
                "링크": f"https://www.10000recipe.com/recipe/list.html?q={q_encoded}"
            },
            {
                "출처": "뚝딱 레시피",
                "이모지": "⚡",
                "레시피명": f"5분 완성 {combo_text} 덮밥",
                "재료요약": f"{ing_joined}, 밥 1공기, 굴소스 1.5T, 후추 약간",
                "조리법": [
                    f"1. 준비한 {ing_obj} 팬에 넣고 강불에서 빠르게 익힌다.",
                    "2. 굴소스 1.5스푼과 물 3스푼을 넣고 자작하게 1분간 끓인다.",
                    "3. 따뜻한 밥 위에 듬뿍 올리고 후추를 뿌려 완성한다."
                ],
                "링크": f"https://search.naver.com/search.naver?where=view&query={urllib.parse.quote('뚝딱이형 ' + ' '.join(ingredients))}"
            },
            {
                "출처": "집밥백과",
                "이모지": "📖",
                "레시피명": f"얼큰한 {combo_text} 찌개",
                "재료요약": f"{ing_joined}, 고춧가루 1.5T, 국간장 1T, 다진마늘 1T, 물 400ml",
                "조리법": [
                    f"1. 냄비에 물 400ml와 손질한 {ing_obj} 넣고 끓인다.",
                    "2. 고춧가루, 국간장, 다진마늘을 풀어 넣고 중불에서 7분간 더 끓인다.",
                    "3. 기호에 따라 소금으로 간을 맞춘 뒤 한소끔 끓여 마무리한다."
                ],
                "링크": f"https://homefoodwiki.com/?s={q_encoded}"
            },
            {
                "출처": "만개의 레시피",
                "이모지": "🍳",
                "레시피명": f"고소한 {combo_text} 계란전",
                "재료요약": f"{ing_joined}, 계란 2개, 부침가루 2T, 소금 약간",
                "조리법": [
                    f"1. {ing_obj} 잘게 다져 볼에 담는다.",
                    "2. 계란 2개와 부침가루 2스푼, 소금을 넣고 고루 섞는다.",
                    "3. 기름 두른 팬에 한 숟가락씩 떠 올려 앞뒤로 노릇하게 부쳐낸다."
                ],
                "링크": f"https://www.10000recipe.com/recipe/list.html?q={q_encoded}"
            }
        ]
    return all_recipes

# 4. 2도어 파스텔 냉장고 HTML 렌더링 (냉장고 컬러 유지)
def build_shelf_items_html(items, empty_msg):
    if not items:
        return f"<div style='text-align:center; color:#78909C; font-size:12px; padding-top:35px;'>{empty_msg}</div>"
    sorted_items = sorted(items, key=lambda x: x["남은일수"] if x.get("남은일수") is not None else 999999)
    cards = []
    for item in sorted_items:
        d = item.get("남은일수")
        exp_str = str(item.get("소비기한", "")).strip()
        if d is None or not exp_str:
            sub_row = "<div style='height:15px; margin-top:4px;'></div>"
        else:
            exp_short = exp_str[5:].replace("-", ".")
            if d < 0:
                chip_bg, chip_color, d_text = "#FFCDD2", "#C62828", f"만료 D+{-d}"
            elif d == 0:
                chip_bg, chip_color, d_text = "#FFE0B2", "#E65100", "오늘까지!"
            elif d <= 3:
                chip_bg, chip_color, d_text = "#FFF9C4", "#F57F17", f"임박 D-{d}"
            else:
                chip_bg, chip_color, d_text = "#E8F5E9", "#2E7D32", f"D-{d}"
            sub_row = (
                f"<div style='display:flex; justify-content:space-between; align-items:center; margin-top:4px;'>"
                f"<span style='font-size:10.5px; color:#607D8B; font-weight:600;'>~{exp_short}</span>"
                f"<span style='font-size:10px; font-weight:700; background:{chip_bg}; color:{chip_color}; padding:1px 6px; border-radius:8px;'>{d_text}</span>"
                f"</div>"
            )
        cards.append(
            f"<div style='background:rgba(255,255,255,0.92); border-radius:14px; padding:7px 9px; box-shadow:0 3px 6px rgba(0,0,0,0.06); border:1.5px solid #FFFFFF;'>"
            f"<div style='font-size:13px; font-weight:700; color:#37474F;'>{item['아이콘']} {item['재료명']}</div>"
            f"{sub_row}</div>"
        )
    return f"<div style='display:grid; grid-template-columns:1fr 1fr; gap:8px; padding:4px;'>{''.join(cards)}</div>"

def render_fridge_html(items, freezer_open=False, fridge_open=False):
    freezer_items = [i for i in items if i["보관"] == "냉동"]
    fridge_items = [i for i in items if i["보관"] == "냉장"]
    f_checked = "checked" if freezer_open else ""
    r_checked = "checked" if fridge_open else ""
    freezer_inner = build_shelf_items_html(freezer_items, "❄️ 냉동실이 비어 있습니다")
    fridge_inner = build_shelf_items_html(fridge_items, "🥬 냉장실이 비어 있습니다")

    raw = f"""
    <style>
        .retro-stage {{ display:flex; flex-direction:column; align-items:center; padding:8px; user-select:none; }}
        .retro-fridge-body {{ width:340px; background:#ECEFF1; border:8px solid #CFD8DC; border-radius:38px; padding:10px; box-shadow:0 18px 35px rgba(55,71,79,0.18), inset 0 0 12px rgba(255,255,255,0.8); display:flex; flex-direction:column; gap:10px; position:relative; }}
        .freezer-box {{ position:relative; width:100%; height:175px; perspective:1100px; }}
        .fridge-box {{ position:relative; width:100%; height:310px; perspective:1100px; }}
        .door-toggle {{ display:none; }}
        .freezer-interior {{ width:100%; height:100%; background:linear-gradient(180deg, #E0F7FA 0%, #B2EBF2 100%); border-radius:24px 24px 12px 12px; border:4px solid #80DEEA; box-sizing:border-box; padding:10px; overflow-y:auto; }}
        .fridge-interior {{ width:100%; height:100%; background:linear-gradient(180deg, #FFFDE7 0%, #F1F8E9 100%); border-radius:12px 12px 24px 24px; border:4px solid #C5E1A5; box-sizing:border-box; padding:10px; overflow-y:auto; }}
        .comp-header {{ font-weight:700; font-size:12px; text-align:center; margin-bottom:6px; padding:2px 8px; border-radius:10px; background:rgba(255,255,255,0.75); }}
        .freezer-door {{ position:absolute; top:0; left:0; width:100%; height:100%; background:linear-gradient(145deg, #E1F5FE 0%, #B3E5FC 100%); border:4px solid #81D4FA; border-radius:26px 26px 12px 12px; box-sizing:border-box; transform-origin:left center; transition:transform 0.65s cubic-bezier(0.34, 1.56, 0.64, 1); cursor:pointer; display:flex; flex-direction:column; justify-content:center; align-items:center; box-shadow:4px 6px 14px rgba(0,0,0,0.12); z-index:10; }}
        .fridge-door {{ position:absolute; top:0; left:0; width:100%; height:100%; background:linear-gradient(145deg, #FFFDF7 0%, #DCEDC8 100%); border:4px solid #AED581; border-radius:12px 12px 26px 26px; box-sizing:border-box; transform-origin:left center; transition:transform 0.65s cubic-bezier(0.34, 1.56, 0.64, 1); cursor:pointer; display:flex; flex-direction:column; justify-content:center; align-items:center; box-shadow:4px 8px 16px rgba(0,0,0,0.12); z-index:10; }}
        .chrome-handle-top {{ position:absolute; right:16px; top:28%; width:11px; height:75px; background:linear-gradient(90deg, #90A4AE, #FFFFFF, #B0BEC5); border-radius:10px; box-shadow:-2px 3px 6px rgba(0,0,0,0.18); }}
        .chrome-handle-bottom {{ position:absolute; right:16px; top:25%; width:11px; height:120px; background:linear-gradient(90deg, #90A4AE, #FFFFFF, #B0BEC5); border-radius:10px; box-shadow:-2px 3px 6px rgba(0,0,0,0.18); }}
        .door-sticker {{ font-weight:700; background:rgba(255,255,255,0.88); padding:6px 16px; border-radius:20px; font-size:15px; box-shadow:0 3px 8px rgba(0,0,0,0.08); }}
        .magnet-deco {{ position:absolute; font-size:20px; }}
        #freezer-toggle:checked ~ .freezer-door {{ transform:rotateY(-118deg); }}
        #fridge-toggle:checked ~ .fridge-door {{ transform:rotateY(-118deg); }}
        .fridge-feet {{ display:flex; justify-content:space-between; width:260px; margin-top:-2px; }}
        .foot {{ width:28px; height:12px; background:#90A4AE; border-radius:0 0 10px 10px; }}
    </style>
    <div class="retro-stage">
        <div class="retro-fridge-body">
            <div class="freezer-box">
                <input type="checkbox" id="freezer-toggle" class="door-toggle" {f_checked}>
                <div class="freezer-interior">
                    <div class="comp-header" style="color:#00838F;">❄️ 냉동실 ({len(freezer_items)}개)</div>
                    {freezer_inner}
                </div>
                <label for="freezer-toggle" class="freezer-door" title="클릭해서 냉동실 열기/닫기">
                    <span class="magnet-deco" style="top:16px; left:22px;">🧊</span>
                    <span class="magnet-deco" style="bottom:18px; left:28px;">🍨</span>
                    <div class="door-sticker" style="color:#0277BD;">❄️ FREEZER</div>
                    <div style="font-size:11px; color:#0288D1; margin-top:6px; font-weight:600;">{len(freezer_items)}개 보관 중</div>
                    <div class="chrome-handle-top"></div>
                </label>
            </div>
            <div class="fridge-box">
                <input type="checkbox" id="fridge-toggle" class="door-toggle" {r_checked}>
                <div class="fridge-interior">
                    <div class="comp-header" style="color:#558B2F;">🌿 냉장실 ({len(fridge_items)}개)</div>
                    {fridge_inner}
                </div>
                <label for="fridge-toggle" class="fridge-door" title="클릭해서 냉장실 열기/닫기">
                    <span class="magnet-deco" style="top:24px; left:24px;">🍓</span>
                    <span class="magnet-deco" style="top:62px; left:44px;">🥛</span>
                    <span class="magnet-deco" style="bottom:28px; left:28px;">🍳</span>
                    <div class="door-sticker" style="color:#33691E;">🌿 FRIDGE</div>
                    <div style="font-size:11px; color:#558B2F; margin-top:6px; font-weight:600;">{len(fridge_items)}개 보관 중</div>
                    <div class="chrome-handle-bottom"></div>
                </label>
            </div>
        </div>
        <div class="fridge-feet"><div class="foot"></div><div class="foot"></div></div>
    </div>
    """
    return clean_html(raw)

# 무채색 레시피 카드 보드 + 원본 링크 + 일치 재료 볼드체 강조
def render_recipe_cards_html(visible_recipes, target_labels, chosen_ingredients, total_count):
    badges = " <span style='color:#71717A; font-weight:bold;'>+</span> ".join([
        f"<span style='background:#F4F4F5; color:#18181B; padding:3px 11px; border-radius:16px; font-weight:700; font-size:13px; border:1px solid #D4D4D8;'>{html.escape(lbl)}</span>"
        for lbl in target_labels
    ])
    cards = []
    for r in visible_recipes:
        link_url = html.escape(r.get("링크", "#"), quote=True)
        title_highlighted = highlight_matched_ingredients(r["레시피명"], chosen_ingredients)
        ing_highlighted = highlight_matched_ingredients(r["재료요약"], chosen_ingredients)
        steps_html = "".join([f"<div style='margin-bottom:4px;'>{html.escape(s)}</div>" for s in r["조리법"]])

        cards.append(
            f"<div style='background:#FAFAFA; display:flex; flex-direction:column; justify-content:space-between; gap:10px; padding:18px; border-radius:20px; border:1.5px solid #E4E4E7; box-shadow:0 4px 12px rgba(0,0,0,0.04);'>"
            f"<div style='display:flex; flex-direction:column; gap:10px;'>"
            f"<div style='display:flex; justify-content:space-between; align-items:flex-start; gap:10px;'>"
            f"<a href='{link_url}' target='_blank' rel='noopener noreferrer' style='font-size:16px; font-weight:700; color:#18181B; line-height:1.35; text-decoration:none;'>{title_highlighted}</a>"
            f"<span style='flex-shrink:0; background:#27272A; color:#FFFFFF; font-weight:700; font-size:12px; padding:3px 10px; border-radius:14px; white-space:nowrap;'>{r['이모지']} 출처: {html.escape(r['출처'])}</span>"
            f"</div>"
            f"<div style='font-size:12.5px; color:#3F3F46; background:#F4F4F5; padding:8px 11px; border-radius:10px; border:1px solid #E4E4E7;'><b>🧺 재료:</b> {ing_highlighted}</div>"
            f"<div style='font-size:13.5px; color:#27272A; line-height:1.55; background:#FFFFFF; padding:11px 13px; border-radius:12px; border:1px solid #E4E4E7;'>{steps_html}</div>"
            f"</div>"
            f"<div style='display:flex; justify-content:flex-end; margin-top:2px;'>"
            f"<a href='{link_url}' target='_blank' rel='noopener noreferrer' style='font-size:12px; font-weight:700; color:#18181B; background:#E4E4E7; padding:5px 12px; border-radius:12px; text-decoration:none;'>🔗 원본 레시피 보기 ↗</a>"
            f"</div>"
            f"</div>"
        )
    raw = f"""
    <div style="background:#F4F4F5; border:2px solid #D4D4D8; border-radius:24px; padding:20px; margin-top:10px;">
        <div style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px; background:#FFFFFF; padding:12px 18px; border-radius:18px; border:1.5px solid #E4E4E7; margin-bottom:16px;">
            <div style="display:flex; align-items:center; flex-wrap:wrap; gap:8px;">
                <span style="font-size:22px;">👩‍🍳</span>
                <span style="font-weight:700; font-size:16px; color:#18181B;">선택 재료 조합:</span>
                {badges}
            </div>
            <span style="font-size:12px; font-weight:700; color:#3F3F46; background:#F4F4F5; padding:4px 12px; border-radius:14px; border:1px solid #E4E4E7;">총 {total_count}개 중 {len(visible_recipes)}개 표시 중</span>
        </div>
        <div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(310px, 1fr)); gap:16px;">
            {''.join(cards)}
        </div>
    </div>
    """
    return clean_html(raw)

def render_monochrome_banner(msg_md):
    cleaned = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", html.escape(msg_md))
    cleaned = re.sub(r"`(.*?)`", r"<code style='background:#E4E4E7; color:#18181B; padding:1px 5px; border-radius:4px;'>\1</code>", cleaned)
    banner_html = f"""
    <div style="background:#F4F4F5; color:#18181B; border:1.5px solid #D4D4D8; border-radius:12px; padding:12px 16px; margin:10px 0 14px 0; font-size:14px; line-height:1.5;">
        {cleaned}
    </div>
    """
    st.markdown(clean_html(banner_html), unsafe_allow_html=True)

# 5. 세션 상태 초기화
if "fridge_items" not in st.session_state:
    st.session_state.fridge_items = load_data()
if "freezer_open" not in st.session_state:
    st.session_state.freezer_open = False
if "fridge_open" not in st.session_state:
    st.session_state.fridge_open = False
if "status_msg" not in st.session_state:
    st.session_state.status_msg = "💡 미등록 재료는 직접 입력하거나, 비워두면 웹에서 소비기한을 실시간으로 검색해 자동 적용합니다."
if "recipes" not in st.session_state:
    st.session_state.recipes = []
if "visible_count" not in st.session_state:
    st.session_state.visible_count = 4
if "target_labels" not in st.session_state:
    st.session_state.target_labels = []
if "chosen_ingredients" not in st.session_state:
    st.session_state.chosen_ingredients = []

# 6. 메인 UI 레이아웃
col_left, col_right = st.columns([1, 1.15], gap="large")

with col_left:
    st.markdown(
        render_fridge_html(
            st.session_state.fridge_items,
            st.session_state.freezer_open,
            st.session_state.fridge_open
        ),
        unsafe_allow_html=True
    )

with col_right:
    tab_add, tab_edit = st.tabs(["🛒 재료 넣기", "✏️ 수정 / 삭제"])

    with tab_add:
        storage_choice = st.radio("보관 칸", ["냉장", "냉동"], horizontal=True, key="add_storage")
        ing_name = st.text_input("식재료 이름", placeholder="예: 우유, 삼겹살, 연어장, 크로와상, 샤인머스캣...")
        c1, c2 = st.columns(2)
        with c1:
            purchase_dt = st.date_input("사 온 날짜", value=datetime.date.today(), key="add_date")
        with c2:
            custom_exp = st.text_input("소비기한 직접 입력 (선택)", placeholder="비우면 자동/실시간 검색 (예: 10 또는 2026-12-15)")

        if st.button("냉장고에 넣기", type="primary", use_container_width=True):
            if not ing_name.strip():
                st.session_state.status_msg = "⚠️ 재료 이름을 입력해 주세요."
            else:
                with st.spinner("소비기한을 확인하고 있습니다..."):
                    new_item = calculate_expiry(ing_name, purchase_dt, storage_choice, custom_exp, use_online_search=True)
                updated = [
                    i for i in st.session_state.fridge_items
                    if not (i["재료명"] == new_item["재료명"] and i["보관"] == storage_choice)
                ] + [new_item]
                st.session_state.fridge_items = updated
                save_data(updated)
                st.session_state.freezer_open = (storage_choice == "냉동")
                st.session_state.fridge_open = (storage_choice == "냉장")
                exp_info = f" (만료일: `{new_item['소비기한']}`)" if new_item["소비기한"] else ""
                st.session_state.status_msg = f"**{new_item['아이콘']} {new_item['재료명']}** 저장이 완료되었습니다. → {new_item['안내']}{exp_info}"
                st.rerun()

    with tab_edit:
        items = st.session_state.fridge_items
        if not items:
            render_monochrome_banner("냉장고가 비어 있습니다.")
        else:
            item_labels = [f"[{i['보관']}] {i['재료명']}" for i in items]
            selected_lbl = st.selectbox("재료 선택", item_labels)
            old_storage = selected_lbl.split("]")[0].replace("[", "").strip()
            target_name = selected_lbl.split("]")[1].strip()
            curr_item = next((i for i in items if i["재료명"] == target_name and i["보관"] == old_storage), items[0])

            new_storage = st.radio("보관 칸 변경", ["냉장", "냉동"], index=0 if old_storage == "냉장" else 1, horizontal=True, key="edit_storage")
            ec1, ec2 = st.columns(2)
            with ec1:
                try:
                    default_dt = datetime.datetime.strptime(curr_item["구매일"], "%Y-%m-%d").date()
                except Exception:
                    default_dt = datetime.date.today()
                new_dt = st.date_input("사 온 날짜 수정", value=default_dt, key="edit_date")
            with ec2:
                edit_custom_exp = st.text_input("소비기한 직접 수정 (선택)", placeholder="비우면 자동/실시간 검색 (예: 7 또는 2026-12-10)")

            bc1, bc2 = st.columns(2)
            with bc1:
                if st.button("수정 완료", use_container_width=True):
                    with st.spinner("소비기한을 다시 계산하고 있습니다..."):
                        edited_item = calculate_expiry(target_name, new_dt, new_storage, edit_custom_exp, use_online_search=True)
                    updated = [
                        edited_item if (i["재료명"] == target_name and i["보관"] == old_storage) else i
                        for i in items
                    ]
                    st.session_state.fridge_items = updated
                    save_data(updated)
                    st.session_state.freezer_open = (new_storage == "냉동")
                    st.session_state.fridge_open = (new_storage == "냉장")
                    exp_info = f" (만료일: `{edited_item['소비기한']}`)" if edited_item["소비기한"] else ""
                    st.session_state.status_msg = f"**{target_name}** 수정이 완료되었습니다. → {edited_item['안내']}{exp_info}"
                    st.rerun()
            with bc2:
                if st.button("꺼내기(삭제)", type="secondary", use_container_width=True):
                    updated = [i for i in items if not (i["재료명"] == target_name and i["보관"] == old_storage)]
                    st.session_state.fridge_items = updated
                    save_data(updated)
                    st.session_state.status_msg = f"🗑️ **{with_eul_reul(target_name)}** 냉장고에서 꺼냈습니다."
                    st.rerun()

    render_monochrome_banner(st.session_state.status_msg)
    if st.session_state.fridge_items:
        df = pd.DataFrame(st.session_state.fridge_items)[["보관", "재료명", "구매일", "소비기한", "상태"]]
        st.dataframe(df, use_container_width=True, hide_index=True)

st.divider()

# 7. 임박 재료 선택 & 조합 레시피 추천 (개수 제한 없음)
sorted_items = sorted(st.session_state.fridge_items, key=lambda x: x["남은일수"] if x.get("남은일수") is not None else 999999)
cb_options = []
label_to_name = {}
for item in sorted_items:
    d = item.get("남은일수")
    if d is None or not item.get("소비기한"):
        lbl = f"{item['아이콘']} {item['재료명']}"
    else:
        d_str = f"만료 D+{-d}" if d < 0 else ("D-Day" if d == 0 else f"D-{d}")
        lbl = f"{item['아이콘']} {item['재료명']} ({d_str})"
    cb_options.append(lbl)
    label_to_name[lbl] = item["재료명"]

selected_options = st.multiselect(
    "함께 요리할 재료를 선택해 주세요 (소비기한 임박순 · 개수 제한 없음)",
    options=cb_options,
    default=cb_options[:2] if len(cb_options) >= 2 else cb_options
)

if st.button("🍳 선택한 재료로 간단 레시피 보기", type="primary", use_container_width=True):
    if not selected_options:
        render_monochrome_banner("☝️ 위 선택창에서 함께 요리할 재료를 1개 이상 선택해 주세요.")
    else:
        chosen_ings = [label_to_name[lbl] for lbl in selected_options]
        with st.spinner("만개의 레시피 · 집밥백과 · 뚝딱 레시피에서 조리법을 찾고 있습니다..."):
            st.session_state.recipes = search_combo_recipes(chosen_ings)
            st.session_state.visible_count = 4
            st.session_state.target_labels = selected_options
            st.session_state.chosen_ingredients = chosen_ings

if st.session_state.recipes:
    total = len(st.session_state.recipes)
    vis = min(total, st.session_state.visible_count)
    st.markdown(
        render_recipe_cards_html(
            st.session_state.recipes[:vis],
            st.session_state.target_labels,
            st.session_state.chosen_ingredients,
            total
        ),
        unsafe_allow_html=True
    )
    rem = total - vis
    if rem > 0:
        if st.button(f"➕ 레시피 더보기 ({vis} / {total}개 표시 중 · {rem}개 더 있음)", use_container_width=True):
            st.session_state.visible_count += 4
            st.rerun()

text = re.sub(r'...', '한다.', text)
import re

def clean_recipe_step(text: str) -> str:
    # 1. 공백 정리 및 앞 번호(1., 2.) 제거
    text = re.sub(r'\s+', ' ', text).strip()
    text = re.sub(r'^\d+[\.\)]\s*', '', text)
    
    # 2. 끝에 붙은 특수문자(. ! ? ~) 제거
    text = re.sub(r'[.!?~]+$', '', text).strip()
    if not text:
        return ""

    # 3. 잘못 붙은 '한다' 중복 제거 (자른다한다 -> 자른다, 만다한다 -> 만다, 좋한다 -> 좋다)
    text = re.sub(r'다한다$', '다', text)
    text = re.sub(r'좋한다$', '좋다', text)
    text = re.sub(r'(어요|아요|예요|에요|더라구요|더라고요)한다$', r'\1', text)

    # 4. 구어체/존댓말 어미를 깔끔한 '~다'로 통일
    if re.search(r'주세요$', text):
        text = re.sub(r'주세요$', '준다', text)
    elif re.search(r'세요$', text):
        text = re.sub(r'세요$', '는다', text)
    else:
        replacements = [
            (r'(줄\s*거|할\s*거|될\s*거)(예요|에요)$', r'\1다'),
            (r'(예요|에요)$', '다'),
            (r'(더라구요|더라고요|던데요)$', '다'),
            (r'(습니다|ㅂ니다)$', '다'),
            (r'해요$', '한다'),
            (r'(아요|어요|여요|죠|지요|요)$', '다'),
        ]
        for pattern, repl in replacements:
            if re.search(pattern, text):
                text = re.sub(pattern, repl, text)
                break

    # 5. 마침표 하나로 마무리
    if not text.endswith('.'):
        text += '.'
        
    return text
# Streamlit 화면 출력 부분 예시
for idx, step in enumerate(recipe["steps"], 1):
    clean_step = clean_recipe_step(step)  # 출력 직전에 한 번 더 정제!
    st.write(f"{idx}. {clean_step}")
