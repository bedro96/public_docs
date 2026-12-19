"""Fictional Korean retail DB (stores/products/customers/orders, ~500 rows) + schema introspection for the prompt."""
from __future__ import annotations

import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

SCHEMA = """
CREATE TABLE stores (store_id INTEGER PRIMARY KEY, name TEXT, city TEXT, opened_on TEXT);
CREATE TABLE products (product_id INTEGER PRIMARY KEY, name TEXT, category TEXT, unit_price INTEGER);
CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name TEXT, phone TEXT, city TEXT, tier TEXT, joined_on TEXT);
CREATE TABLE orders (order_id INTEGER PRIMARY KEY, customer_id INTEGER REFERENCES customers, product_id INTEGER REFERENCES products,
                     store_id INTEGER REFERENCES stores, quantity INTEGER, amount INTEGER, ordered_on TEXT, status TEXT);
"""
CITIES = ["서울", "부산", "대구", "인천", "광주", "대전", "수원", "제주"]
PRODUCTS = {
    "식품": ["제주 감귤", "한우 불고기", "유기농 쌀", "김치", "냉동 만두", "곡물 시리얼", "올리브유", "두부", "생수 2L", "견과류 세트"],
    "생활용품": ["주방 세제", "화장지 30롤", "욕실 슬리퍼", "텀블러", "수건 5매", "빨래 건조대", "방향제", "고무장갑", "수납 박스", "LED 스탠드"],
    "전자기기": ["무선 이어폰", "보조배터리", "USB 허브", "블루투스 스피커", "스마트 플러그", "웹캠", "키보드", "마우스", "충전 케이블", "공유기"],
    "의류": ["기모 후드티", "러닝화", "방한 장갑", "면 양말 3켤레", "청바지", "패딩 조끼", "니트 목도리", "트레이닝 팬츠", "비니", "레인코트"],
}
SURNAMES = "김이박최정강조윤장임한오서신권황안송류홍".replace(" ", "")
GIVEN = ["민준", "서연", "도윤", "지우", "하준", "서윤", "예준", "지민", "수아", "시우", "하은", "주원", "유진", "건우", "소율"]
END = date(2026, 12, 18)  # last order date; "today" in the demos is 2026-12-19


def build_retail_db(path: str | Path, seed: int = 11) -> Path:
    rng = random.Random(seed)
    path = Path(path)
    path.unlink(missing_ok=True)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    stores = [(i + 1, f"모두마켓 {c}{'중앙' if i < 4 else '역'}점", c, f"20{18 + i % 6}-0{1 + i % 9}-15") for i, c in enumerate(CITIES)]
    con.executemany("INSERT INTO stores VALUES (?,?,?,?)", stores)
    names = [(cat, n) for cat, ns in PRODUCTS.items() for n in ns]
    products = [(i + 1, n, cat, rng.randrange(8, 300) * 500) for i, (cat, n) in enumerate(names)]
    con.executemany("INSERT INTO products VALUES (?,?,?,?)", products)
    tiers = ["일반"] * 6 + ["실버"] * 3 + ["골드"]
    customers = [(i + 1, rng.choice(SURNAMES) + rng.choice(GIVEN), f"010-0000-{1000 + i:04d}", rng.choice(CITIES),
                  rng.choice(tiers), str(date(2024, 1, 1) + timedelta(days=rng.randrange(0, 900)))) for i in range(150)]
    con.executemany("INSERT INTO customers VALUES (?,?,?,?,?,?)", customers)
    orders = []
    for oid in range(1, 301):
        pid, price = rng.choice([(p[0], p[3]) for p in products])
        qty = rng.randrange(1, 6)
        status = rng.choices(["완료", "취소", "환불"], weights=[86, 8, 6])[0]
        day = END - timedelta(days=rng.randrange(0, 200))
        orders.append((oid, rng.randrange(1, 151), pid, rng.randrange(1, 9), qty, price * qty, str(day), status))
    con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?)", orders)
    con.commit()
    con.close()
    return path


def describe_schema(path: str | Path, hidden: dict[str, frozenset[str]], enum_cols=("status", "category", "tier", "city")) -> str:
    """Schema text for the prompt. Hidden (PII) columns are never shown, so the model cannot even name them.
    Low-cardinality text columns list their values: that single line prevents most 'WHERE status = "completed"' errors."""
    con = sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True)
    lines = []
    for (table,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall():
        cols = [c for c in con.execute(f"PRAGMA table_info({table})").fetchall() if c[1] not in hidden.get(table, ())]
        parts = []
        for _, name, ctype, *_ in cols:
            note = ""
            if name in enum_cols:
                vals = [v for (v,) in con.execute(f"SELECT DISTINCT {name} FROM {table} ORDER BY 1 LIMIT 12")]
                note = f" -- 값: {', '.join(map(str, vals))}"
            parts.append(f"  {name} {ctype}{note}")
        n = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        lines.append(f"TABLE {table} ({n}행)\n" + "\n".join(parts))
    con.close()
    return "\n".join(lines)
