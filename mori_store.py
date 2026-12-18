# -*- coding: utf-8 -*-
"""
mori_store.py ── MORI 飾物所｜前台 + 後台「共用」的資料層與商業邏輯

前台 (MORI-front.py) 和後台 (my_erp.py) 都 import 這個檔案，
所以「上下架、行銷方案、折扣碼、會員、訂單」都只有一份資料，自然就會連動。

儲存方式（自動判斷）：
  1. secrets 裡有 gcp_service_account + gsheet_key → 用 Google Sheets
     （雲端前台 + 本機後台讀寫同一份資料，正式上線請用這個）
  2. 沒有設定 → 用本機 Excel 檔（只適合前後台在同一台電腦上測試）
"""
from __future__ import annotations

import hashlib
import hmac
import math
import os
import re
import secrets as _secrets
from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st

# 新舊版 Streamlit 相容：1.50 以上用 width="stretch"，舊版用 use_container_width=True
_ST_VER = tuple(int(x) for x in re.findall(r"\d+", st.__version__)[:2])
WIDE = {"width": "stretch"} if _ST_VER >= (1, 50) else {"use_container_width": True}

# ====================================================================
# 1. 基本設定
# ====================================================================
TZ = timezone(timedelta(hours=8))   # 台灣時間（Streamlit Cloud 主機是 UTC，不轉會差 8 小時）

LOCATIONS = ["總倉庫", "蝦皮", "賣貨便"]
CATEGORY_OPTIONS = ["耳環", "項鍊", "戒指", "手環", "其他"]
FRONT_SHIP_LOC = "總倉庫"            # 前台訂單一律從這個倉扣庫存

PROMO_TYPES = ["滿額折現", "滿額打折", "任選N件特價"]
COUPON_TYPES = ["折抵金額", "打折", "買N送M"]
MAX_PHOTOS = 5                       # 每個商品最多幾張照片
PHOTO_SEP = " | "                    # 照片網址在試算表裡的分隔符號
MEMBER_LEVELS = ["一般會員", "VIP"]
MEMBER_STATUS = ["正常", "停用"]
ORDER_STATUS_OPTIONS = ["待付款", "待繳費", "貨到付款 / 待確認", "已付款", "備貨中", "已出貨", "已完成", "已取消"]
YES_NO = ["是", "否"]

TABLES = {
    "inventory": dict(
        file="inventory_db.xlsx",
        columns=["商品代號", "商品名稱", "類別", "成本", "售價", *LOCATIONS, "庫存總計", "上架狀態", "商品照片"],
        numeric=["成本", "售價", *LOCATIONS, "庫存總計"],
        defaults={"類別": "其他", "上架狀態": "上架"},
    ),
    "history_log": dict(
        file="history_log.xlsx",
        columns=["時間", "商品代號", "動作", "數量", "來源/目標", "備註"],
        numeric=["數量"],
        defaults={},
    ),
    "orders": dict(
        file="orders_db.xlsx",
        columns=["訂單編號", "下單時間", "會員帳號", "客戶姓名", "聯絡電話", "付款方式", "物流方式",
                 "收件資訊", "出貨倉庫", "商品明細", "商品小計", "行銷方案", "行銷折抵",
                 "折扣碼", "折扣碼折抵", "訂單金額", "訂單狀態"],
        numeric=["商品小計", "行銷折抵", "折扣碼折抵", "訂單金額"],
        defaults={},
    ),
    "promotions": dict(
        file="promotions_db.xlsx",
        columns=["方案編號", "方案名稱", "類型", "門檻", "優惠值", "適用類別", "可累計",
                 "開始日期", "結束日期", "啟用", "前台顯示文字"],
        numeric=["門檻", "優惠值"],
        defaults={"適用類別": "全部", "可累計": "否", "啟用": "是"},
    ),
    "coupons": dict(
        file="coupons_db.xlsx",
        columns=["折扣碼", "類型", "優惠值", "最低消費", "使用上限", "每人限用一次", "僅限會員",
                 "開始日期", "結束日期", "啟用", "備註", "適用商品", "購買件數", "可累計"],
        numeric=["優惠值", "最低消費", "使用上限", "購買件數"],
        defaults={"每人限用一次": "否", "僅限會員": "否", "啟用": "是", "可累計": "否"},
    ),
    "subscribers": dict(
        file="subscribers_db.xlsx",
        columns=["訂閱時間", "Email", "會員帳號", "狀態"],
        numeric=[],
        defaults={"狀態": "訂閱中"},
    ),
    "site": dict(
        file="site_db.xlsx",
        columns=["項目", "內容"],
        numeric=[],
        defaults={},
    ),
    "members": dict(
        file="members_db.xlsx",
        columns=["會員帳號", "姓名", "Email", "生日", "預設收件資訊", "密碼雜湊", "密碼鹽",
                 "註冊時間", "最後登入", "會員等級", "狀態", "備註"],
        numeric=[],
        defaults={"會員等級": "一般會員", "狀態": "正常"},
    ),
}


def now_str() -> str:
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")


def today_str() -> str:
    return datetime.now(TZ).strftime("%Y-%m-%d")


def money(x) -> str:
    x = float(x)
    return f"{x:,.0f}" if x == int(x) else f"{x:,.1f}"


def _yes(v) -> bool:
    return str(v).strip().lower() in ("是", "y", "yes", "true", "1")


def _date10(v) -> str:
    """把各種日期寫法統一成 YYYY-MM-DD；空白回傳空字串。"""
    s = str(v).strip()
    if not s or s.lower() in ("nan", "nat", "none"):
        return ""
    if re.fullmatch(r"\d+(\.\d+)?", s):          # Excel / Sheets 的日期序號
        return (datetime(1899, 12, 30) + timedelta(days=float(s))).strftime("%Y-%m-%d")
    try:
        return pd.to_datetime(s).strftime("%Y-%m-%d")
    except Exception:
        return "?"


# ====================================================================
# 2. 儲存層（Excel / Google Sheets 自動切換）
# ====================================================================
def has_secrets() -> bool:
    """有 secrets.toml 才去讀，避免舊版 Streamlit 在畫面上跳出紅色「No secrets found」。"""
    try:
        return bool(st.secrets.load_if_toml_exists())
    except Exception:
        return False


def get_secret(key: str, sub: str | None = None, default=""):
    if not has_secrets():
        return default
    try:
        v = st.secrets[key]
        return v[sub] if sub else v
    except Exception:
        return default


def storage_mode() -> str:
    if get_secret("gcp_service_account", default=None) is not None and get_secret("gsheet_key"):
        return "gsheets"
    return "excel"


def _normalize(name: str, df: pd.DataFrame) -> pd.DataFrame:
    """補齊欄位、轉型、填預設值，確保前後台拿到的格式永遠一致。"""
    spec = TABLES[name]
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    df = df.loc[:, [c for c in df.columns if c and not c.startswith("Unnamed")]]
    for col in spec["columns"]:
        if col not in df.columns:
            df[col] = ""
    for col in df.columns:
        if col in spec["numeric"]:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
        else:
            df[col] = df[col].fillna("").astype(str).str.strip()
            df.loc[df[col].str.lower().isin(["nan", "none"]), col] = ""
    for col, val in spec["defaults"].items():
        df.loc[df[col] == "", col] = val
    if name == "inventory":
        df = df[df["商品代號"] != ""].copy()
        df["庫存總計"] = df[LOCATIONS].sum(axis=1)
    extra = [c for c in df.columns if c not in spec["columns"]]
    return df[spec["columns"] + extra].reset_index(drop=True)


def _for_output(name: str, df: pd.DataFrame) -> pd.DataFrame:
    """存檔前整理數字：整數存整數，小數留一位。"""
    out = df.copy()
    for col in TABLES[name]["numeric"]:
        out[col] = out[col].apply(lambda x: int(x) if float(x).is_integer() else round(float(x), 1))
    return out


# ---------- Excel ----------
def _excel_read(name: str) -> pd.DataFrame:
    path = TABLES[name]["file"]
    if not os.path.exists(path):
        return pd.DataFrame(columns=TABLES[name]["columns"])
    return pd.read_excel(path, dtype=str, keep_default_na=False)


def _excel_write(name: str, df: pd.DataFrame) -> None:
    df.to_excel(TABLES[name]["file"], index=False)


# ---------- Google Sheets ----------
@st.cache_resource(show_spinner=False)
def _gs_book():
    import gspread
    gc = gspread.service_account_from_dict(dict(st.secrets["gcp_service_account"]))
    return gc.open_by_key(st.secrets["gsheet_key"])


def _gs_get_or_create_ws(name: str):
    import gspread
    book = _gs_book()
    try:
        return book.worksheet(name)
    except gspread.WorksheetNotFound:
        cols = TABLES[name]["columns"]
        ws = book.add_worksheet(title=name, rows=200, cols=max(26, len(cols)))
        ws.update(values=[cols], range_name="A1")
        return ws


@st.cache_resource(show_spinner=False)
def _gs_ws_cached(name: str):
    return _gs_get_or_create_ws(name)


def _gs_read_raw(name: str) -> pd.DataFrame:
    values = _gs_ws_cached(name).get_all_values(value_render_option="UNFORMATTED_VALUE")
    if not values:
        return pd.DataFrame(columns=TABLES[name]["columns"])
    header = [str(h).strip() for h in values[0]]
    width = len(header)
    rows = [(list(r) + [""] * width)[:width] for r in values[1:] if any(str(c).strip() for c in r)]
    df = pd.DataFrame(rows, columns=header)
    keep = [i for i, h in enumerate(header) if h]
    return df.iloc[:, keep]


@st.cache_data(ttl=15, show_spinner=False)
def _gs_read_cached(name: str) -> pd.DataFrame:
    return _gs_read_raw(name)   # 快取 15 秒，避免撞到 Google API 每分鐘讀取上限


def _py(v):
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float):
        if math.isnan(v):
            return ""
        if v.is_integer():
            return int(v)
    return v


def _gs_write(name: str, df: pd.DataFrame) -> None:
    ws = _gs_get_or_create_ws(name)   # 寫入時抓最新的工作表資訊
    data = [list(df.columns)] + [[_py(v) for v in row] for row in df.itertuples(index=False, name=None)]
    n_rows, n_cols = len(data), len(df.columns)
    if ws.row_count < n_rows:
        ws.add_rows(n_rows - ws.row_count + 50)
    if ws.col_count < n_cols:
        ws.add_cols(n_cols - ws.col_count)
    ws.update(values=data, range_name="A1", value_input_option="RAW")
    if ws.row_count > n_rows:   # 清掉舊資料比較長時殘留的列
        ws.batch_clear([f"A{n_rows + 1}:ZZ"])


# ---------- 對外介面 ----------
def read_table(name: str, fresh: bool = False) -> pd.DataFrame:
    if storage_mode() == "gsheets":
        raw = _gs_read_raw(name) if fresh else _gs_read_cached(name)
    else:
        raw = _excel_read(name)
    return _normalize(name, raw)


def write_table(name: str, df: pd.DataFrame) -> None:
    out = _for_output(name, _normalize(name, df))
    if storage_mode() == "gsheets":
        _gs_write(name, out)
        _gs_read_cached.clear()
    else:
        _excel_write(name, out)


@st.cache_resource(show_spinner=False)
def _gs_init() -> bool:
    for name in TABLES:
        _gs_ws_cached(name)
    return True


def init_storage() -> None:
    """建立還不存在的資料表（第一次執行時）。"""
    if storage_mode() == "gsheets":
        _gs_init()
        return
    if not os.path.exists(TABLES["inventory"]["file"]):
        write_table("inventory", pd.DataFrame({
            "商品代號": ["TM5332", "TM5308", "TM5353"],
            "商品名稱": ["簡約復古星星", "百搭不對稱星星", "纏繞星星"],
            "類別": ["耳環"] * 3, "成本": [25, 99, 99], "售價": [100, 399, 399],
            "總倉庫": [0] * 3, "蝦皮": [0] * 3, "賣貨便": [0] * 3, "上架狀態": ["上架"] * 3,
        }))
    for name in TABLES:
        if name != "inventory" and not os.path.exists(TABLES[name]["file"]):
            write_table(name, pd.DataFrame(columns=TABLES[name]["columns"]))


def migrate_excel_to_gsheets() -> list[str]:
    """把本機 Excel 檔的資料整批搬到 Google Sheets（只在 gsheets 模式下使用）。"""
    done = []
    for name, spec in TABLES.items():
        if os.path.exists(spec["file"]):
            df = _normalize(name, _excel_read(name))
            _gs_write(name, _for_output(name, df))
            done.append(f"{spec['file']} → {name}（{len(df)} 筆）")
    _gs_read_cached.clear()
    return done


# ====================================================================
# 3. 庫存 & 歷史紀錄
# ====================================================================
def load_inventory(fresh: bool = False) -> pd.DataFrame:
    return read_table("inventory", fresh=fresh)


def save_inventory(df: pd.DataFrame) -> None:
    write_table("inventory", df)


EDITABLE_FIELDS = ["商品名稱", "類別", "成本", "售價"]


def update_products(changes: dict) -> list[tuple]:
    """只更新有改動的商品欄位。changes = {商品代號: {"售價": 450, ...}}
    會先重新讀取最新庫存再寫回，不會蓋掉前台剛扣掉的庫存數量。
    回傳實際變更 [(商品代號, 欄位, 舊值, 新值), ...]"""
    inv = load_inventory(fresh=True)
    done = []
    for sku, fields in changes.items():
        mask = inv["商品代號"] == str(sku)
        if not mask.any():
            continue
        for f, new in fields.items():
            if f not in EDITABLE_FIELDS:
                continue
            old = inv.loc[mask, f].iloc[0]
            if f in ("成本", "售價"):
                new = round(float(new), 1)
                if float(old) == new:
                    continue
            else:
                new = str(new).strip()
                if str(old) == new or not new:
                    continue
            inv.loc[mask, f] = new
            done.append((str(sku), f, old, new))
    if done:
        save_inventory(inv)
        add_logs([(sku, "修改資料", 0, "-", f"{f}：{money(o) if f in ('成本', '售價') else o} → {money(n) if f in ('成本', '售價') else n}")
                  for sku, f, o, n in done])
    return done


def add_logs(rows: list[tuple]) -> None:
    """一次寫入多筆紀錄。rows = [(商品代號, 動作, 數量, 來源/目標, 備註), ...]"""
    if not rows:
        return
    t = now_str()
    new = pd.DataFrame([{"時間": t, "商品代號": r[0], "動作": r[1], "數量": r[2],
                         "來源/目標": r[3], "備註": r[4]} for r in rows])
    log_df = read_table("history_log", fresh=True)
    write_table("history_log", pd.concat([log_df, new], ignore_index=True))


def add_log(sku, action, amount, place="-", note="-") -> None:
    add_logs([(sku, action, amount, place, note)])


# ====================================================================
# 4. 行銷方案
# ====================================================================
def _scope(cat) -> str:
    return "" if str(cat) in ("", "全部") else f"{cat}類"


def fmt_zhe(v) -> str:
    """90 → 9 折、85 → 85 折"""
    v = float(v)
    return f"{v / 10:g} 折" if v % 10 == 0 else f"{v:g} 折"


def promo_status(row) -> str:
    if not _yes(row["啟用"]):
        return "已停用"
    today, s, e = today_str(), _date10(row["開始日期"]), _date10(row["結束日期"])
    if s and today < s:
        return "未開始"
    if e and today > e:
        return "已結束"
    return "進行中"


def describe_promo(row) -> str:
    th, val, sc = float(row["門檻"]), float(row["優惠值"]), _scope(row["適用類別"])
    cum = _yes(row["可累計"])
    if row["類型"] == "滿額折現":
        return f"{sc}滿 {money(th)} 折 {money(val)}" + ("（可累計）" if cum else "")
    if row["類型"] == "滿額打折":
        return f"{sc}滿 {money(th)} 享 {fmt_zhe(val)}"
    if row["類型"] == "任選N件特價":
        return f"{sc}任選 {int(th)} 件 {money(val)} 元" + ("（可多組）" if cum else "")
    return str(row["方案名稱"])


def active_promotions() -> pd.DataFrame:
    p = read_table("promotions")
    if p.empty:
        return p
    return p[p.apply(promo_status, axis=1) == "進行中"]


def promo_banner_lines() -> list[str]:
    lines = []
    for _, r in active_promotions().iterrows():
        txt = r["前台顯示文字"] or f"{r['方案名稱']}｜{describe_promo(r)}"
        e = _date10(r["結束日期"])
        lines.append(txt + (f"（至 {e[5:].replace('-', '/')}）" if e and not r["前台顯示文字"] else ""))
    return lines


def _eligible(row, items):
    cat = str(row["適用類別"])
    return [i for i in items if cat in ("", "全部") or i["cat"] == cat]


def calc_promo_discount(row, items: list[dict]) -> float:
    """items: [{'price':.., 'qty':.., 'cat':..}, ...]"""
    el = _eligible(row, items)
    sub = sum(i["price"] * i["qty"] for i in el)
    th, val, cum = float(row["門檻"]), float(row["優惠值"]), _yes(row["可累計"])
    if sub <= 0 or th <= 0 or val <= 0:
        return 0
    disc = 0.0
    if row["類型"] == "滿額折現":
        if sub >= th:
            disc = (sub // th) * val if cum else val
    elif row["類型"] == "滿額打折":
        if sub >= th and val < 100:
            disc = sub * (1 - val / 100)
    elif row["類型"] == "任選N件特價":
        n = int(th)
        units = sorted([i["price"] for i in el for _ in range(int(i["qty"]))], reverse=True)
        groups = len(units) // n if cum else min(1, len(units) // n)
        for g in range(groups):   # 由高價商品開始湊組（對客人最划算）
            saving = sum(units[g * n:(g + 1) * n]) - val
            if saving > 0:
                disc += saving
    return round(min(disc, sub))


def best_promotion(items: list[dict]) -> tuple[str, float]:
    """多個活動同時符合時，自動套用折扣最多的那一個（不疊加）。"""
    best = ("", 0)
    for _, p in active_promotions().iterrows():
        d = calc_promo_discount(p, items)
        if d > best[1]:
            best = (p["方案名稱"], d)
    return best


def promo_hints(items: list[dict]) -> list[str]:
    """購物車小提示：再買多少就能享優惠。"""
    hints = []
    if not items:
        return hints
    for _, p in active_promotions().iterrows():
        if calc_promo_discount(p, items) > 0:
            continue
        el = _eligible(p, items)
        th, sc = float(p["門檻"]), _scope(p["適用類別"])
        if p["類型"] in ("滿額折現", "滿額打折"):
            gap = th - sum(i["price"] * i["qty"] for i in el)
            if gap > 0:
                hints.append(f"再買 {sc}NT$ {money(gap)} 即可享「{p['方案名稱']}」")
        elif p["類型"] == "任選N件特價":
            gap = int(th) - sum(int(i["qty"]) for i in el)
            if gap > 0:
                hints.append(f"再挑 {gap} 件{sc}商品即可享「{p['方案名稱']}」")
    return hints


def validate_promo_row(r) -> str:
    """回傳錯誤訊息；沒問題回傳空字串。"""
    name = str(r.get("方案名稱", "")).strip()
    if not name:
        return "方案名稱不能空白"
    if r.get("類型") not in PROMO_TYPES:
        return f"「{name}」類型必須是 {'/'.join(PROMO_TYPES)}"
    try:
        th, val = float(r.get("門檻", 0)), float(r.get("優惠值", 0))
    except (TypeError, ValueError):
        return f"「{name}」門檻與優惠值必須是數字"
    if th <= 0 or val <= 0:
        return f"「{name}」門檻與優惠值都要大於 0"
    if r["類型"] == "滿額打折" and not (1 <= val <= 99):
        return f"「{name}」折數請填 1~99（90 = 9 折）"
    if r["類型"] == "任選N件特價" and (th != int(th) or th < 1):
        return f"「{name}」件數必須是正整數"
    s, e = _date10(r.get("開始日期", "")), _date10(r.get("結束日期", ""))
    if "?" in (s, e):
        return f"「{name}」日期格式請用 YYYY-MM-DD"
    if s and e and s > e:
        return f"「{name}」開始日期晚於結束日期"
    return ""


# ====================================================================
# 5. 折扣碼
# ====================================================================
def coupon_skus(c) -> list[str]:
    """折扣碼的適用商品代號清單；空清單 = 全單適用。"""
    return [x for x in re.split(r"[,，\s]+", str(c.get("適用商品", "")).strip()) if x]


def describe_coupon(c) -> str:
    val, mn = float(c["優惠值"]), float(c["最低消費"])
    scope = "指定商品" if coupon_skus(c) else ""
    head = f"{scope}滿 {money(mn)} " if mn > 0 else scope
    if c["類型"] == "買N送M":
        return f"{head}買 {int(float(c['購買件數']))} 送 {int(val)}".strip()
    if c["類型"] == "打折":
        return f"{head}享 {fmt_zhe(val)}" if head else f"全單 {fmt_zhe(val)}"
    cum = "（每滿一次折一次）" if _yes(c.get("可累計", "否")) and mn > 0 else ""
    return (f"{head}折 {money(val)} 元" if head else f"折 {money(val)} 元") + cum


def calc_coupon_discount(c, items: list[dict], after_promo: float) -> tuple[float, str]:
    """回傳 (折抵金額, 無法使用時的原因)。指定商品的門檻以「那些商品的小計」計算。"""
    skus = coupon_skus(c)
    if skus:
        el = [i for i in items if i["sku"] in skus]
        if not el:
            return 0, f"此折扣碼僅限指定商品使用（{', '.join(skus)}），購物車裡沒有這些商品"
        base = sum(i["price"] * i["qty"] for i in el)
    else:
        el, base = items, after_promo
    mn, val = float(c["最低消費"]), float(c["優惠值"])
    what = "指定商品" if skus else ""
    if base < mn:
        return 0, f"此折扣碼需{what}滿 NT$ {money(mn)} 才能使用（還差 NT$ {money(mn - base)}）"
    if c["類型"] == "折抵金額":
        disc = (base // mn) * val if (_yes(c.get("可累計", "否")) and mn > 0) else val
    elif c["類型"] == "打折":
        disc = base * (1 - val / 100)
    else:   # 買N送M：每 N+M 件一組，組內最便宜的 M 件免費
        n, m = int(float(c["購買件數"])), int(val)
        units = sorted([i["price"] for i in el for _ in range(int(i["qty"]))], reverse=True)
        if len(units) < n + m:
            return 0, f"此折扣碼需購買 {n + m} 件{what or '商品'}（買 {n} 送 {m}），目前 {len(units)} 件"
        disc = 0.0
        for g in range(len(units) // (n + m)):
            disc += sum(units[g * (n + m):(g + 1) * (n + m)][n:])
    return round(min(disc, base, after_promo)), ""


def coupon_usage(orders_df: pd.DataFrame | None = None) -> pd.Series:
    orders_df = read_table("orders") if orders_df is None else orders_df
    valid = orders_df[(orders_df["折扣碼"] != "") & ~orders_df["訂單狀態"].str.contains("取消")]
    return valid["折扣碼"].str.upper().value_counts()


def validate_coupon(code: str, amount: float, member_id: str = "", orders_df=None, items=None) -> dict:
    code = str(code).strip().upper()
    res = {"ok": False, "code": code, "discount": 0, "msg": ""}
    if not code:
        res["msg"] = "請輸入折扣碼"
        return res
    cps = read_table("coupons")
    m = cps[cps["折扣碼"].str.upper() == code]
    if m.empty:
        res["msg"] = "查無此折扣碼"
        return res
    c = m.iloc[0]
    if promo_status(c) != "進行中":
        res["msg"] = "此折扣碼目前無法使用（未開始、已過期或已停用）"
        return res
    if (_yes(c["僅限會員"]) or _yes(c["每人限用一次"])) and not member_id:
        res["msg"] = "此折扣碼限會員使用，請先登入會員"
        return res
    orders_df = read_table("orders") if orders_df is None else orders_df
    used = orders_df[(orders_df["折扣碼"].str.upper() == code) & ~orders_df["訂單狀態"].str.contains("取消")]
    limit = int(float(c["使用上限"]))
    if limit > 0 and len(used) >= limit:
        res["msg"] = "此折扣碼已被使用完畢"
        return res
    if _yes(c["每人限用一次"]) and (used["會員帳號"] == member_id).any():
        res["msg"] = "您已經使用過這個折扣碼囉"
        return res
    items = items if items is not None else [{"sku": "", "price": amount, "qty": 1, "cat": ""}]
    disc, why = calc_coupon_discount(c, items, amount)
    if why:
        res["msg"] = why
        return res
    res.update(ok=True, discount=disc, msg=f"已套用 {code}（{describe_coupon(c)}）")
    return res


def validate_coupon_row(r) -> str:
    code = str(r.get("折扣碼", "")).strip().upper()
    if not re.fullmatch(r"[A-Z0-9_\-]{3,20}", code):
        return f"折扣碼「{code}」只能用英文、數字、-、_，長度 3~20"
    if r.get("類型") not in COUPON_TYPES:
        return f"「{code}」類型必須是 {'/'.join(COUPON_TYPES)}"
    try:
        val, mn, lim = float(r.get("優惠值", 0)), float(r.get("最低消費", 0)), float(r.get("使用上限", 0))
        n = float(r.get("購買件數", 0) or 0)
    except (TypeError, ValueError):
        return f"「{code}」優惠值、最低消費、使用上限、購買件數必須是數字"
    if r["類型"] == "買N送M" and (n < 1 or n != int(n) or val != int(val)):
        return f"「{code}」買N送M 的「購買件數」和「送幾件」都必須是 1 以上的整數"
    if val <= 0:
        return f"「{code}」優惠值要大於 0"
    if r["類型"] == "打折" and not (1 <= val <= 99):
        return f"「{code}」折數請填 1~99（90 = 9 折）"
    if mn < 0 or lim < 0 or lim != int(lim):
        return f"「{code}」最低消費不能是負數，使用上限必須是 0 以上的整數"
    s, e = _date10(r.get("開始日期", "")), _date10(r.get("結束日期", ""))
    if "?" in (s, e):
        return f"「{code}」日期格式請用 YYYY-MM-DD"
    if s and e and s > e:
        return f"「{code}」開始日期晚於結束日期"
    return ""


# ====================================================================
# 6. 會員
# ====================================================================
PHONE_RE = re.compile(r"^09\d{8}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PRIVATE = ("密碼雜湊", "密碼鹽")


def _clean_phone(p) -> str:
    return re.sub(r"[\s\-]", "", str(p))


def _hash_pw(pw: str, salt_hex: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), bytes.fromhex(salt_hex), 120_000).hex()


def public_member(row) -> dict:
    return {k: v for k, v in dict(row).items() if k not in _PRIVATE}


def register_member(phone, name, password, email="", birthday="", address="") -> tuple[bool, object]:
    phone, email, name = _clean_phone(phone), str(email).strip().lower(), str(name).strip()
    if not PHONE_RE.match(phone):
        return False, "手機號碼格式不正確（例：0912345678）"
    if not name:
        return False, "請填寫姓名"
    if email and not EMAIL_RE.match(email):
        return False, "Email 格式不正確"
    if len(password) < 6:
        return False, "密碼至少 6 碼"
    df = read_table("members", fresh=True)
    if (df["會員帳號"] == phone).any():
        return False, "這支手機已經註冊過了，請直接登入"
    if email and (df["Email"].str.lower() == email).any():
        return False, "這個 Email 已經被使用了"
    salt = _secrets.token_hex(16)
    row = {"會員帳號": phone, "姓名": name, "Email": email, "生日": str(birthday or ""),
           "預設收件資訊": str(address).strip(), "密碼雜湊": _hash_pw(password, salt), "密碼鹽": salt,
           "註冊時間": now_str(), "最後登入": now_str(), "會員等級": "一般會員", "狀態": "正常", "備註": ""}
    write_table("members", pd.concat([df, pd.DataFrame([row])], ignore_index=True))
    return True, public_member(row)


def login_member(identifier, password) -> tuple[bool, object]:
    ident = str(identifier).strip()
    df = read_table("members", fresh=True)
    m = df[df["Email"].str.lower() == ident.lower()] if "@" in ident else df[df["會員帳號"] == _clean_phone(ident)]
    if m.empty:
        return False, "帳號或密碼錯誤"
    r = m.iloc[0]
    if not r["密碼鹽"] or not hmac.compare_digest(_hash_pw(password, r["密碼鹽"]), r["密碼雜湊"]):
        return False, "帳號或密碼錯誤"
    if r["狀態"] == "停用":
        return False, "此帳號已被停用，請聯繫 MORI 客服"
    df.loc[df["會員帳號"] == r["會員帳號"], "最後登入"] = now_str()
    write_table("members", df)
    return True, public_member(df[df["會員帳號"] == r["會員帳號"]].iloc[0])


def get_member(phone) -> dict | None:
    df = read_table("members")
    m = df[df["會員帳號"] == str(phone)]
    return None if m.empty else public_member(m.iloc[0])


def update_member(phone, **fields) -> dict:
    df = read_table("members", fresh=True)
    mask = df["會員帳號"] == str(phone)
    for k, v in fields.items():
        if k in df.columns and k not in _PRIVATE and k != "會員帳號":
            df.loc[mask, k] = str(v)
    write_table("members", df)
    return public_member(df[mask].iloc[0])


def set_password(phone, new_password: str) -> None:
    df = read_table("members", fresh=True)
    mask = df["會員帳號"] == str(phone)
    salt = _secrets.token_hex(16)
    df.loc[mask, "密碼鹽"] = salt
    df.loc[mask, "密碼雜湊"] = _hash_pw(new_password, salt)
    write_table("members", df)


def check_password(phone, password: str) -> bool:
    df = read_table("members", fresh=True)
    m = df[df["會員帳號"] == str(phone)]
    return (not m.empty) and hmac.compare_digest(_hash_pw(password, m.iloc[0]["密碼鹽"]), m.iloc[0]["密碼雜湊"])


def member_order_stats(orders_df: pd.DataFrame | None = None) -> pd.DataFrame:
    orders_df = read_table("orders") if orders_df is None else orders_df
    valid = orders_df[(orders_df["會員帳號"] != "") & ~orders_df["訂單狀態"].str.contains("取消")]
    return valid.groupby("會員帳號").agg(訂單數=("訂單編號", "count"), 累計消費=("訂單金額", "sum"))



# ====================================================================
# 6.5 商品照片（存放在 ImgBB 圖床，試算表只記網址）
# ====================================================================
def get_photos(row_or_value) -> list[str]:
    v = row_or_value.get("商品照片", "") if hasattr(row_or_value, "get") else row_or_value
    return [u.strip() for u in str(v).split("|") if u.strip().startswith("http")][:MAX_PHOTOS]


def set_photos(sku: str, urls: list[str]) -> None:
    inv = load_inventory(fresh=True)
    mask = inv["商品代號"] == str(sku)
    if not mask.any():
        raise ValueError(f"找不到商品 {sku}")
    inv.loc[mask, "商品照片"] = PHOTO_SEP.join(urls[:MAX_PHOTOS])
    save_inventory(inv)


def _shrink_image(data: bytes, max_side: int = 1200) -> bytes:
    """壓縮成最長邊 1200px。有透明背景的圖（例如 LOGO）存成 PNG 保留透明，其他存成 JPG。"""
    from PIL import Image, ImageOps
    import io
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
    has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
    img.thumbnail((max_side, max_side))
    out = io.BytesIO()
    if has_alpha:
        img.convert("RGBA").save(out, "PNG", optimize=True)
    else:
        img.convert("RGB").save(out, "JPEG", quality=85, optimize=True)
    return out.getvalue()


def upload_photo(data: bytes, name: str = "") -> str:
    """上傳到 ImgBB，回傳圖片網址。需要在 secrets 設定 imgbb_key。"""
    import base64
    import requests
    key = get_secret("imgbb_key")
    if not key:
        raise RuntimeError("尚未設定 imgbb_key，請在 .streamlit/secrets.toml 加上 imgbb_key = \"...\"")
    payload = {"image": base64.b64encode(_shrink_image(data)).decode()}
    if name:
        payload["name"] = re.sub(r"[^A-Za-z0-9_\-]", "_", name)[:60]
    r = requests.post("https://api.imgbb.com/1/upload", params={"key": key}, data=payload, timeout=60)
    js = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code != 200 or not js.get("success"):
        msg = (js.get("error") or {}).get("message") if isinstance(js.get("error"), dict) else js.get("error")
        raise RuntimeError(f"上傳失敗（{r.status_code}）：{msg or r.text[:200]}")
    return js["data"]["url"]


# ====================================================================
# 6.6 前台外觀設定（公告、標語、LOGO、主視覺照片…）
# ====================================================================
SITE_DEFAULTS = {
    "公告文字": "ADDS A NOTE TO YOUR LIFE · MORI 飾物所 正式開幕",
    "主標語": "ADDS A NOTE TO YOUR LIFE.",
    "副標語": "不需要太多，一點細節就很剛好。",
    "頁首LOGO": "",
    "主視覺LOGO": "",
    "圓形照片1": "",
    "圓形照片2": "",
    "品牌故事照片": "",
    "品牌故事標題": "The Power of Stillness:\nBuilding Self Amidst the Noise",
    "品牌故事內容": ("Amidst the chaotic city rhythm, we choose to build strength in stillness. MORI holds a sharp and "
                 "steadfast aesthetic stance against fleeting trends. We offer no temporary gilding—only eternal "
                 "belonging, returning jewelry to its essence as your most solid, silent armor.\n\n"
                 "We know that \"simplicity\" is the ultimate complexity. MORI conceals masterful craftsmanship "
                 "beneath pure silhouettes, making every detail appear effortless. It is a gentle footnote to "
                 "life—unassuming, yet adding an undeniable texture to your daily presence in every gesture."),
    "Instagram": "https://www.instagram.com/mori_acc_life/",
    "聯絡Email": "mori.acc2026@gmail.com",
    "LINE": "",
    "頁尾LOGO": "",
}
SITE_IMAGE_KEYS = ["頁首LOGO", "主視覺LOGO", "頁尾LOGO", "圓形照片1", "圓形照片2", "品牌故事照片"]


def subscribe(email: str, member_id: str = "") -> tuple[bool, str]:
    """電子報訂閱：同一個 Email 只會記錄一次。"""
    email = str(email).strip().lower()
    if not EMAIL_RE.match(email):
        return False, "Email 格式不正確"
    df = read_table("subscribers", fresh=True)
    if (df["Email"].str.lower() == email).any():
        return True, "你已經訂閱過囉，謝謝你的支持！"
    row = {"訂閱時間": now_str(), "Email": email, "會員帳號": member_id or "", "狀態": "訂閱中"}
    write_table("subscribers", pd.concat([df, pd.DataFrame([row])], ignore_index=True))
    return True, "訂閱成功！新品上架時會第一時間通知你。"


def get_site() -> dict:
    df = read_table("site")
    saved = {r["項目"]: r["內容"] for _, r in df.iterrows() if r["項目"]}
    out = dict(SITE_DEFAULTS)
    for k, v in saved.items():
        if k in out and (v or k in SITE_IMAGE_KEYS):
            out[k] = v.replace("\\n", "\n")
    return out


def set_site(updates: dict) -> None:
    cur = get_site()
    cur.update({k: str(v) for k, v in updates.items() if k in SITE_DEFAULTS})
    write_table("site", pd.DataFrame([{"項目": k, "內容": v} for k, v in cur.items()]))

# ====================================================================
# 7. 購物車 & 下單
# ====================================================================
def build_cart(cart: dict, inv_df: pd.DataFrame) -> tuple[list[dict], list[str]]:
    """把 session 裡的 {商品代號: 數量} 轉成明細；回傳 (items, 已下架/不存在的代號)。"""
    items, gone = [], []
    for sku, qty in cart.items():
        m = inv_df[inv_df["商品代號"] == str(sku)]
        if m.empty or m.iloc[0]["上架狀態"] != "上架":
            gone.append(str(sku))
            continue
        r = m.iloc[0]
        items.append({"sku": str(sku), "name": r["商品名稱"], "cat": r["類別"], "price": float(r["售價"]),
                      "qty": int(qty), "avail": int(r[FRONT_SHIP_LOC])})
    return items, gone


def price_cart(items: list[dict], coupon_code: str = "", member_id: str = "", orders_df=None) -> dict:
    subtotal = sum(i["price"] * i["qty"] for i in items)
    promo_name, promo_disc = best_promotion(items)
    after_promo = subtotal - promo_disc
    coupon = validate_coupon(coupon_code, after_promo, member_id, orders_df, items) if coupon_code else None
    coupon_disc = coupon["discount"] if coupon and coupon["ok"] else 0
    return {"subtotal": subtotal, "promo_name": promo_name, "promo_disc": promo_disc,
            "coupon": coupon, "coupon_disc": coupon_disc, "total": max(0, after_promo - coupon_disc)}


def create_payment_session(order_id: str, amount: float, payment_method: str) -> dict:
    if payment_method.startswith("信用卡"):
        return {"status": "待付款", "pay_info": f"模擬金流交易序號 PAY-{order_id}"}
    if payment_method.startswith("ATM"):
        return {"status": "待繳費", "pay_info": "模擬虛擬帳號 822-12345678901234"}
    return {"status": "貨到付款 / 待確認", "pay_info": "依物流/人工對帳"}


def place_order(cart: dict, customer: dict, member_id: str, payment_method: str,
                logistics_method: str, coupon_code: str = "") -> tuple[bool, object]:
    """customer = {'姓名':..., '電話':..., '收件資訊':...}"""
    inv = load_inventory(fresh=True)
    items, gone = build_cart(cart, inv)
    if gone:
        return False, f"商品 {', '.join(gone)} 已下架，請從購物車移除後再結帳"
    if not items:
        return False, "購物車是空的"
    for it in items:
        if it["qty"] > it["avail"]:
            return False, f"「{it['name']}」庫存不足（目前剩 {it['avail']} 件），請調整數量"
    orders = read_table("orders", fresh=True)
    price = price_cart(items, coupon_code, member_id, orders)
    if coupon_code and not price["coupon"]["ok"]:
        return False, f"折扣碼無法使用：{price['coupon']['msg']}"

    order_id = f"ORD{datetime.now(TZ):%Y%m%d%H%M%S}{_secrets.randbelow(100):02d}"
    for it in items:
        inv.loc[inv["商品代號"] == it["sku"], FRONT_SHIP_LOC] -= it["qty"]
    save_inventory(inv)
    add_logs([(it["sku"], "出貨", it["qty"], f"{FRONT_SHIP_LOC} 出貨",
               f"前台訂單 {order_id}（{customer['姓名']}）") for it in items])

    pay = create_payment_session(order_id, price["total"], payment_method)
    record = {
        "訂單編號": order_id, "下單時間": now_str(), "會員帳號": member_id or "",
        "客戶姓名": customer["姓名"], "聯絡電話": customer["電話"], "付款方式": payment_method,
        "物流方式": logistics_method, "收件資訊": customer["收件資訊"], "出貨倉庫": FRONT_SHIP_LOC,
        "商品明細": " / ".join(f"{i['name']}({i['sku']}) x{i['qty']}" for i in items),
        "商品小計": price["subtotal"], "行銷方案": price["promo_name"], "行銷折抵": price["promo_disc"],
        "折扣碼": price["coupon"]["code"] if price["coupon"] else "", "折扣碼折抵": price["coupon_disc"],
        "訂單金額": price["total"], "訂單狀態": f"{pay['status']}（{pay['pay_info']}）",
    }
    write_table("orders", pd.concat([orders, pd.DataFrame([record])], ignore_index=True))
    return True, {**record, "pay_info": pay["pay_info"]}
