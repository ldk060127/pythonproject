import datetime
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

def with_eul_reul(word):
    """받침 유무에 따라 자연스럽게 '을' 또는 '를'을 붙이는 함수"""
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
        try:
            exp_date = datetime.datetime.strptime(item["소비기한"], "%Y-%m-%d").date()
            days_left = (exp_date - today).days
        except Exception:
            days_left = item.get("남은일수", 7)
        new_item = dict(item)
        new_item["남은일수"] = days_left
        new_item["상태"] = format_status(days_left)
        refreshed.append(new_item)
    return refreshed

def lookup_shelf_life_online(name, storage="
