#!/usr/bin/env python
# coding: utf-8

# In[1]:


import os
from datetime import datetime
import pandas as pd
import streamlit as st

INVENTORY_FILE = "inventory_db.xlsx"
LOG_FILE = "history_log.xlsx"
ORDERS_FILE = "orders_db.xlsx"
LOCATIONS = ["總倉庫", "蝦皮", "賣貨便"]


def load_inventory() -> pd.DataFrame:
    if not os.path.exists(INVENTORY_FILE):
        st.error(f"找不到 {INVENTORY_FILE}，請先執行一次 ERP 初始化庫存檔。")
        st.stop()
    df = pd.read_excel(INVENTORY_FILE)
    for loc in LOCATIONS:
        if loc not in df.columns:
            df[loc] = 0
        df[loc] = pd.to_numeric(df[loc], errors="coerce").fillna(0).astype(int)
    df["成本"] = pd.to_numeric(df.get("成本", 0), errors="coerce").fillna(0)
    df["售價"] = pd.to_numeric(df.get("售價", 0), errors="coerce").fillna(0)
    if "類別" not in df.columns:
        df["類別"] = "其他"
    df["類別"] = df["類別"].fillna("其他").astype(str)
    if "上架狀態" not in df.columns:
        df["上架狀態"] = "上架"
    df["上架狀態"] = df["上架狀態"].fillna("上架").astype(str)
    df["庫存總計"] = df[LOCATIONS].sum(axis=1)
    return df


def save_inventory(df: pd.DataFrame) -> None:
    df["庫存總計"] = df[LOCATIONS].sum(axis=1)
    df.to_excel(INVENTORY_FILE, index=False)


def append_history_log(sku: str, action: str, amount: int, place: str, note: str) -> None:
    new_row = {
        "時間": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "商品代號": sku,
        "動作": action,
        "數量": amount,
        "來源/目標": place,
        "備註": note,
    }
    if os.path.exists(LOG_FILE):
        log_df = pd.read_excel(LOG_FILE)
    else:
        log_df = pd.DataFrame(columns=["時間", "商品代號", "動作", "數量", "來源/目標", "備註"])
    log_df = pd.concat([log_df, pd.DataFrame([new_row])], ignore_index=True)
    log_df.to_excel(LOG_FILE, index=False)


def append_order(order_record: dict) -> None:
    if os.path.exists(ORDERS_FILE):
        orders_df = pd.read_excel(ORDERS_FILE)
    else:
        orders_df = pd.DataFrame(
            columns=[
                "訂單編號",
                "下單時間",
                "客戶姓名",
                "聯絡電話",
                "付款方式",
                "物流方式",
                "收件資訊",
                "出貨倉庫",
                "商品明細",
                "訂單金額",
                "訂單狀態",
            ]
        )
    orders_df = pd.concat([orders_df, pd.DataFrame([order_record])], ignore_index=True)
    orders_df.to_excel(ORDERS_FILE, index=False)


def create_payment_session(order_id: str, amount: float, payment_method: str) -> dict:
    if payment_method == "信用卡 / 線上刷卡（預留金流 API）":
        return {"status": "待付款（需串接金流回呼）", "pay_info": f"模擬金流交易序號 PAY-{order_id}"}
    if payment_method == "ATM 轉帳 / 超商代碼":
        return {"status": "待繳費", "pay_info": "模擬虛擬帳號 822-12345678901234"}
    return {"status": "貨到付款 / 待確認", "pay_info": "依物流/人工對帳"}


st.set_page_config(page_title="MORI 飾物所 前台下單系統", layout="wide")
st.title("🛍️ MORI 飾物所｜前台下單原型")

if "cart" not in st.session_state:
    st.session_state.cart = {}

inv_df = load_inventory()

# --- 側邊欄：快速上下架管理 ---
with st.sidebar:
    st.subheader("🏷️ 商品上下架管理")
    if not inv_df.empty:
        sku_options = [
            f"{r['商品代號']}｜{r['商品名稱']}（目前：{r['上架狀態']}）"
            for _, r in inv_df.iterrows()
        ]
        selected_label = st.selectbox("選擇商品", sku_options)
        selected_sku = selected_label.split("｜")[0]
        curr_status = inv_df.loc[inv_df["商品代號"].astype(str) == selected_sku, "上架狀態"].values[0]
        new_status = st.radio("設定狀態", ["上架", "下架"], index=0 if curr_status == "上架" else 1, horizontal=True)
        if st.button("更新上下架狀態", use_container_width=True):
            inv_df.loc[inv_df["商品代號"].astype(str) == selected_sku, "上架狀態"] = new_status
            if new_status == "下架" and selected_sku in st.session_state.cart:
                st.session_state.cart.pop(selected_sku, None)
            save_inventory(inv_df)
            st.success(f"{selected_sku} 已設為「{new_status}」")
            st.rerun()

col_shop, col_cart = st.columns([2, 1])

with col_shop:
    st.subheader("可選購商品")
    f_col1, f_col2, f_col3 = st.columns([1.2, 1.3, 1.5])
    ship_loc = f_col1.selectbox("系統扣庫來源倉", LOCATIONS, index=0)

    categories = ["全部"] + sorted(inv_df["類別"].dropna().astype(str).unique().tolist())
    selected_cat = f_col2.selectbox("商品分類", categories)
    keyword = f_col3.text_input("搜尋商品名稱或代號", "")

    # 前台只顯示「上架」商品
    view_df = inv_df[inv_df["上架狀態"] == "上架"].copy()
    if selected_cat != "全部":
        view_df = view_df[view_df["類別"] == selected_cat]
    if keyword.strip():
        mask = view_df.astype(str).apply(lambda s: s.str.contains(keyword.strip(), case=False)).any(axis=1)
        view_df = view_df[mask]

    if view_df.empty:
        st.info("目前此分類或搜尋條件下沒有已上架商品。")
    else:
        for _, row in view_df.iterrows():
            sku = str(row["商品代號"])
            name = str(row["商品名稱"])
            cat = str(row["類別"])
            price = float(row["售價"])
            avail = int(row[ship_loc])

            c1, c2, c3, c4 = st.columns([3, 1.5, 1.5, 2])
            c1.markdown(f"**{name}** (`{sku}`)  \n類別：{cat}｜{ship_loc}可售：**{avail}** 件")
            c2.markdown(f"**NT$ {price:g}**")
            add_qty = c3.number_input("數量", min_value=1, max_value=max(1, avail), value=1, key=f"qty_{sku}", label_visibility="collapsed")
            if c4.button("加入購物車", key=f"add_{sku}", disabled=(avail <= 0)):
                current_in_cart = st.session_state.cart.get(sku, 0)
                if current_in_cart + add_qty > avail:
                    st.warning(f"{name} 超過 {ship_loc} 可售庫存（最多 {avail} 件）。")
                else:
                    st.session_state.cart[sku] = current_in_cart + add_qty
                    st.toast(f"已加入 {name} x {add_qty}")

with col_cart:
    st.subheader("🛒 購物車與結帳")
    if not st.session_state.cart:
        st.info("購物車目前是空的，請先從左側加入商品。")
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
            r1.write(f"• **{r['商品名稱']}** x {qty} = NT$ {subtotal:g}")
            if r2.button("✕", key=f"rm_{sku}"):
                remove_keys.append(sku)

        for k in remove_keys:
            st.session_state.cart.pop(k, None)
        if remove_keys:
            st.rerun()

        st.divider()
        st.markdown(f"### 商品小計：NT$ {total_amount:g}")

        with st.form("checkout_form"):
            cust_name = st.text_input("客戶姓名 *")
            cust_phone = st.text_input("聯絡電話 *")
            payment_method = st.selectbox(
                "付款方式",
                ["ATM 轉帳 / 超商代碼", "信用卡 / 線上刷卡（預留金流 API）", "貨到付款 / 待確認"],
            )
            logistics_method = st.selectbox(
                "物流方式",
                ["7-11 交貨便 / 賣貨便（預留物流 API）", "全家店到店", "宅配到府"],
            )
            address_info = st.text_input("收件地址或超商門市名稱 *")
            submitted = st.form_submit_button("送出訂單並扣庫存", use_container_width=True)

            if submitted:
                if not cust_name.strip() or not cust_phone.strip() or not address_info.strip():
                    st.error("請完整填寫客戶姓名、聯絡電話與收件資訊。")
                else:
                    latest_df = load_inventory()
                    stock_ok = True
                    for sku, qty in st.session_state.cart.items():
                        m = latest_df[(latest_df["商品代號"].astype(str) == sku) & (latest_df["上架狀態"] == "上架")]
                        if m.empty or int(m.iloc[0][ship_loc]) < qty:
                            st.error(f"商品 {sku} 目前未上架或在「{ship_loc}」庫存不足，請調整數量。")
                            stock_ok = False
                            break

                    if stock_ok:
                        order_id = f"ORD{datetime.now().strftime('%Y%m%d%H%M%S')}"
                        pay_res = create_payment_session(order_id, total_amount, payment_method)

                        for sku, qty in st.session_state.cart.items():
                            idx = latest_df[latest_df["商品代號"].astype(str) == sku].index[0]
                            latest_df.at[idx, ship_loc] = int(latest_df.at[idx, ship_loc]) - int(qty)
                            append_history_log(
                                sku=sku,
                                action="出貨",
                                amount=int(qty),
                                place=f"{ship_loc} 出貨",
                                note=f"前台訂單 {order_id}（{cust_name}）",
                            )

                        save_inventory(latest_df)
                        append_order(
                            {
                                "訂單編號": order_id,
                                "下單時間": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                "客戶姓名": cust_name.strip(),
                                "聯絡電話": cust_phone.strip(),
                                "付款方式": payment_method,
                                "物流方式": logistics_method,
                                "收件資訊": address_info.strip(),
                                "出貨倉庫": ship_loc,
                                "商品明細": " / ".join(summary_items),
                                "訂單金額": total_amount,
                                "訂單狀態": f"{pay_res['status']}（{pay_res['pay_info']}）",
                            }
                        )
                        st.session_state.cart = {}
                        st.success(f"訂單 {order_id} 已建立並完成扣庫存！{pay_res['pay_info']}")
                        st.rerun()


# In[ ]:




