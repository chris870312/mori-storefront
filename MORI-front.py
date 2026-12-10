from datetime import datetime
import pandas as pd
import streamlit as st
import gspread
from google.oauth2.service_account import Credentials

# --- 1. 基本設定 ---
st.set_page_config(page_title="MORI 飾物所｜線上選購", page_icon="💍", layout="wide")

st.markdown("""
    <style>
    .stApp { background-color: #FAF6F0; color: #3E3A39; }
    .stButton>button { background-color: #8D6E63; color: white; border-radius: 6px; border: none; font-weight: bold; }
    .stButton>button:hover { background-color: #6D4C41; color: white; }
    </style>
""", unsafe_allow_html=True)

DEFAULT_SHIP_LOC = "總倉庫"
LOCATIONS = ["總倉庫", "蝦皮", "賣貨便"]

# --- 2. Google Sheets 連線與讀寫工具 ---
@st.cache_resource
def get_gsheet_client():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
    creds_dict = dict(st.secrets["gcp_service_account"])
    creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
    return gspread.authorize(creds)

def get_spreadsheet():
    client = get_gsheet_client()
    sheet_url = st.secrets["sheet_url"]
    return client.open_by_url(sheet_url)

def load_inventory() -> pd.DataFrame:
    sh = get_spreadsheet()
    ws = sh.worksheet("inventory")
    records = ws.get_all_records()
    if not records:
        return pd.DataFrame()
    df = pd.DataFrame(records)
    for loc in LOCATIONS:
        if loc not in df.columns:
            df[loc] = 0
        df[loc] = pd.to_numeric(df[loc], errors="coerce").fillna(0).astype(int)
    df["售價"] = pd.to_numeric(df.get("售價", 0), errors="coerce").fillna(0)
    if "類別" not in df.columns:
        df["類別"] = "其他"
    if "上架狀態" not in df.columns:
        df["上架狀態"] = "上架"
    df["庫存總計"] = df[LOCATIONS].sum(axis=1)
    return df

def deduct_inventory_and_log(cart_items: dict, ship_loc: str, order_id: str, cust_name: str):
    sh = get_spreadsheet()
    ws_inv = sh.worksheet("inventory")
    ws_log = sh.worksheet("history_log")

    records = ws_inv.get_all_records()
    df = pd.DataFrame(records)

    for sku, qty in cart_items.items():
        matched = df[(df["商品代號"].astype(str) == sku) & (df["上架狀態"] == "上架")]
        if matched.empty or int(matched.iloc[0][ship_loc]) < qty:
            return False, f"抱歉，商品「{sku}」目前庫存不足或已下架，請調整數量後再試。"

    headers = ws_inv.row_values(1)
    loc_col_idx = headers.index(ship_loc) + 1
    total_col_idx = headers.index("庫存總計") + 1 if "庫存總計" in headers else None

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_rows = []

    for sku, qty in cart_items.items():
        row_idx_in_df = df[df["商品代號"].astype(str) == sku].index[0]
        sheet_row_num = int(row_idx_in_df) + 2

        new_loc_qty = int(df.at[row_idx_in_df, ship_loc]) - int(qty)
        ws_inv.update_cell(sheet_row_num, loc_col_idx, new_loc_qty)

        if total_col_idx:
            df.at[row_idx_in_df, ship_loc] = new_loc_qty
            new_total = sum(int(df.at[row_idx_in_df, l]) for l in LOCATIONS if l in df.columns)
            ws_inv.update_cell(sheet_row_num, total_col_idx, new_total)

        log_rows.append([now_str, sku, "出貨", int(qty), f"{ship_loc} 出貨", f"官網訂單 {order_id}（{cust_name}）"])

    if log_rows:
        ws_log.append_rows(log_rows)

    return True, "OK"

def append_order(order_record: list) -> None:
    sh = get_spreadsheet()
    ws_orders = sh.worksheet("orders")
    ws_orders.append_row(order_record)

def create_payment_session(order_id: str, amount: float, payment_method: str) -> dict:
    if payment_method == "ATM 轉帳 / 網銀匯款":
        return {"status": "待匯款", "pay_info": "匯款帳號：(822) 1234-5678-9012"}
    elif payment_method == "超商代碼繳費（預留金流）":
        return {"status": "待繳費", "pay_info": f"繳費代碼：MORI{order_id[-6:]}"}
    return {"status": "貨到付款 / 待確認", "pay_info": "依物流取貨付款"}

# --- 3. 前台畫面與購物車邏輯 ---
st.title("💍 MORI 飾物所")
st.caption("簡約・日常・質感選物｜全館現貨供應中")

if "cart" not in st.session_state:
    st.session_state.cart = {}

try:
    inv_df = load_inventory()
except Exception:
    st.error("⚠️ 系統連線異常，請稍後再試或聯繫客服。")
    st.exception(e)
    st.stop()

col_shop, col_cart = st.columns([2.2, 1])

with col_shop:
    f_col1, f_col2 = st.columns([1, 2])
    categories = ["全部"] + sorted(inv_df["類別"].dropna().astype(str).unique().tolist()) if not inv_df.empty else ["全部"]
    selected_cat = f_col1.selectbox("商品分類", categories)
    keyword = f_col2.text_input("搜尋商品", placeholder="輸入商品名稱或關鍵字...")

    if inv_df.empty:
        st.info("目前尚未有上架商品，敬請期待！")
    else:
        view_df = inv_df[inv_df["上架狀態"] == "上架"].copy()
        if selected_cat != "全部":
            view_df = view_df[view_df["類別"] == selected_cat]
        if keyword.strip():
            mask = view_df[["商品代號", "商品名稱", "類別"]].astype(str).apply(
                lambda s: s.str.contains(keyword.strip(), case=False)
            ).any(axis=1)
            view_df = view_df[mask]

        if view_df.empty:
            st.info("找不到符合條件的商品，試試看其他分類吧！")
        else:
            for _, row in view_df.iterrows():
                sku = str(row["商品代號"])
                name = str(row["商品名稱"])
                cat = str(row["類別"])
                price = float(row["售價"])
                avail = int(row[DEFAULT_SHIP_LOC])

                with st.container(border=True):
                    c1, c2, c3, c4 = st.columns([3.5, 1.5, 1.5, 2])
                    stock_badge = f"剩餘 {avail} 件" if avail > 0 else "已售完"
                    c1.markdown(f"**{name}**  \n`{cat}` ｜ {stock_badge}")
                    c2.markdown(f"**NT$ {price:g}**")
                    add_qty = c3.number_input(
                        "數量", min_value=1, max_value=max(1, avail), value=1,
                        key=f"qty_{sku}", label_visibility="collapsed", disabled=(avail <= 0)
                    )
                    if c4.button("加入購物車", key=f"add_{sku}", disabled=(avail <= 0), use_container_width=True):
                        curr_in_cart = st.session_state.cart.get(sku, 0)
                        if curr_in_cart + add_qty > avail:
                            st.warning(f"「{name}」庫存僅剩 {avail} 件。")
                        else:
                            st.session_state.cart[sku] = curr_in_cart + add_qty
                            st.toast(f"已加入購物車：{name} x {add_qty}")

with col_cart:
    with st.container(border=True):
        st.subheader("🛒 您的購物車")
        if not st.session_state.cart:
            st.info("購物車還是空的，快去挑選喜歡的飾品吧！")
        else:
            total_amount = 0.0
            summary_items = []
            remove_keys = []

            for sku, qty in st.session_state.cart.items():
                matched = inv_df[(inv_df["商品代號"].astype(str) == sku) & (inv_df["上架狀態"] == "上架")]
                if matched.empty:
                    remove_keys.append(sku)
                    continue
                r = matched.iloc[0]
                subtotal = float(r["售價"]) * qty
                total_amount += subtotal
                summary_items.append(f"{r['商品名稱']}({sku}) x{qty}")

                r1, r2 = st.columns([4, 1])
                r1.write(f"• **{r['商品名稱']}** x {qty}  \n  NT$ {subtotal:g}")
                if r2.button("✕", key=f"rm_{sku}", help="移除商品"):
                    remove_keys.append(sku)

            for k in remove_keys:
                st.session_state.cart.pop(k, None)
            if remove_keys:
                st.rerun()

            st.divider()
            st.markdown(f"#### 訂單總計：NT$ {total_amount:g}")

            with st.form("checkout_form"):
                cust_name = st.text_input("收件人姓名 *")
                cust_phone = st.text_input("聯絡電話 *", placeholder="09xx-xxx-xxx")
                payment_method = st.selectbox(
                    "付款方式",
                    ["ATM 轉帳 / 網銀匯款", "超商代碼繳費（預留金流）", "貨到付款 / 待確認"],
                )
                logistics_method = st.selectbox(
                    "取貨方式",
                    ["7-11 店到店", "全家 店到店", "宅配到府"],
                )
                address_info = st.text_input("超商門市名稱/店號 或 收件地址 *")
                submitted = st.form_submit_button("確認送出訂單", use_container_width=True)

                if submitted:
                    if not cust_name.strip() or not cust_phone.strip() or not address_info.strip():
                        st.error("請完整填寫收件人姓名、聯絡電話與收件資訊。")
                    else:
                        with st.spinner("正在為您保留庫存並建立訂單..."):
                            order_id = f"ORD{datetime.now().strftime('%Y%m%d%H%M%S')}"
                            ok, msg = deduct_inventory_and_log(
                                st.session_state.cart, DEFAULT_SHIP_LOC, order_id, cust_name.strip()
                            )
                            if not ok:
                                st.error(msg)
                            else:
                                pay_res = create_payment_session(order_id, total_amount, payment_method)
                                order_row = [
                                    order_id,
                                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                    cust_name.strip(),
                                    cust_phone.strip(),
                                    payment_method,
                                    logistics_method,
                                    address_info.strip(),
                                    DEFAULT_SHIP_LOC,
                                    " / ".join(summary_items),
                                    total_amount,
                                    f"{pay_res['status']}（{pay_res['pay_info']}）",
                                ]
                                append_order(order_row)
                                st.session_state.cart = {}
                                st.success(f"🎉 訂單建立成功！您的訂單編號為：**{order_id}**")
                                st.info(f"付款資訊：{pay_res['pay_info']}（請截圖保存以便查詢）")
