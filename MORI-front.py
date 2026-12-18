import html
import json
from datetime import date
import streamlit as st
import streamlit.components.v1 as components

import mori_store as ms   # ✨ 與後台共用的資料層（要跟這個檔案一起放上 GitHub）

st.set_page_config(page_title="MORI 飾物所", page_icon="🌲", layout="wide")
st.markdown("""
<style>
.promo-bar { background: linear-gradient(90deg,#795548,#A1887F); color:#fff; border-radius:12px;
             padding:10px 16px; margin:-6px 0 14px 0; font-weight:600; line-height:1.9; }
.promo-chip { display:inline-block; margin-right:18px; }
</style>
""", unsafe_allow_html=True)

ss = st.session_state
ss.setdefault("cart", {})          # {商品代號: 數量}
ss.setdefault("member", None)      # 登入中的會員資料 (dict)
ss.setdefault("coupon_code", "")   # 已套用的折扣碼
ss.setdefault("flash", None)       # 下單成功等一次性訊息

ms.init_storage()
inv_df = ms.load_inventory()
member_id = ss.member["會員帳號"] if ss.member else ""

# ---------------- 標題 + 行銷方案橫幅（功能 2） ----------------
st.title("🛍️ MORI 飾物所")
promo_lines = ms.promo_banner_lines()
if promo_lines:
    chips = "".join(f"<span class='promo-chip'>🎉 {html.escape(t)}</span>" for t in promo_lines)
    st.markdown(f"<div class='promo-bar'>{chips}</div>", unsafe_allow_html=True)

if ss.flash:
    st.success(ss.flash)
    ss.flash = None

# ---------------- 側邊欄：會員登入 / 註冊（功能 3） ----------------
with st.sidebar:
    st.subheader("👤 MORI 會員")
    if ss.member:
        st.success(f"歡迎回來，{ss.member['姓名']}！")
        st.caption(f"會員等級：{ss.member['會員等級']}")
        if st.button("登出", **ms.WIDE):
            ss.member = None
            ss.coupon_code = ""
            st.rerun()
    else:
        tab_login, tab_reg = st.tabs(["登入", "註冊"])
        with tab_login:
            with st.form("login_form"):
                ident = st.text_input("手機號碼或 Email")
                pw = st.text_input("密碼", type="password")
                if st.form_submit_button("登入", **ms.WIDE):
                    ok, res = ms.login_member(ident, pw)
                    if ok:
                        ss.member = res
                        ss.flash = f"登入成功，歡迎 {res['姓名']}！"
                        st.rerun()
                    else:
                        st.error(res)
            st.caption("忘記密碼請私訊 MORI 客服協助重設。")
        with tab_reg:
            with st.form("register_form"):
                r_phone = st.text_input("手機號碼 *（登入帳號）", placeholder="0912345678")
                r_name = st.text_input("姓名 *")
                r_email = st.text_input("Email（選填，可用來登入）")
                r_pw = st.text_input("密碼 *（至少 6 碼）", type="password")
                r_pw2 = st.text_input("再輸入一次密碼 *", type="password")
                r_bday = st.date_input("生日（選填）", value=None, min_value=date(1940, 1, 1), max_value=date.today())
                r_addr = st.text_input("常用收件地址或超商門市（選填）")
                r_agree = st.checkbox("我同意 MORI 保存我的資料以處理訂單與會員服務")
                if st.form_submit_button("註冊會員", **ms.WIDE):
                    if r_pw != r_pw2:
                        st.error("兩次輸入的密碼不一樣")
                    elif not r_agree:
                        st.error("請勾選同意條款")
                    else:
                        ok, res = ms.register_member(r_phone, r_name, r_pw, r_email, r_bday or "", r_addr)
                        if ok:
                            ss.member = res
                            ss.flash = f"🎉 註冊成功！歡迎加入 MORI，{res['姓名']}"
                            st.rerun()
                        else:
                            st.error(res)


# ---------------- 共用小工具 ----------------
def card_box():
    try:
        return st.container(border=True)
    except TypeError:   # 舊版 Streamlit 沒有 border 參數
        return st.container()


def cover_html(photos):
    if photos:
        return (f"<img src='{html.escape(photos[0], quote=True)}' loading='lazy' "
                "style='width:100%;aspect-ratio:1/1;object-fit:cover;border-radius:10px'>")
    return ("<div style='width:100%;aspect-ratio:1/1;border-radius:10px;background:#F3E9DC;"
            "display:flex;align-items:center;justify-content:center;font-size:48px'>💍</div>")


def open_product(sku):
    st.query_params["sku"] = sku   # 網址會變成 ...streamlit.app/?sku=商品代號，可直接分享
    st.rerun()


def close_product():
    if "sku" in st.query_params:
        del st.query_params["sku"]
    st.rerun()


def gallery_html(photos) -> str:
    """商品頁的相簿：大圖 + 左右箭頭 + 縮圖列（點縮圖切換、可左右滑、鍵盤方向鍵）。"""
    urls = json.dumps(photos or [], ensure_ascii=False).replace("</", "<\\/")
    return """
<style>
  body{margin:0;font-family:sans-serif}
  .main{position:relative;width:100%;height:460px;background:#F7F2EC;border-radius:12px;overflow:hidden;
        display:flex;align-items:center;justify-content:center;user-select:none}
  .main img{max-width:100%;max-height:100%;object-fit:contain}
  .empty{font-size:80px}
  .nav{position:absolute;top:50%;transform:translateY(-50%);border:none;background:rgba(255,255,255,.9);
       width:40px;height:40px;border-radius:50%;font-size:24px;line-height:40px;cursor:pointer;color:#5D4037;
       box-shadow:0 1px 5px rgba(0,0,0,.25)}
  .nav:hover{background:#fff}
  .prev{left:12px}.next{right:12px}
  .count{position:absolute;bottom:10px;right:12px;background:rgba(0,0,0,.45);color:#fff;font-size:12px;
         padding:2px 9px;border-radius:10px}
  .thumbs{display:flex;gap:10px;margin-top:12px;flex-wrap:wrap}
  .thumbs img{width:68px;height:68px;object-fit:cover;border-radius:8px;cursor:pointer;
              border:2px solid transparent;opacity:.65;transition:opacity .15s}
  .thumbs img:hover{opacity:1}
  .thumbs img.on{border-color:#795548;opacity:1}
</style>
<div class="main" id="main">
  <img id="big" alt="">
  <button class="nav prev" id="prev" aria-label="上一張">&#8249;</button>
  <button class="nav next" id="next" aria-label="下一張">&#8250;</button>
  <span class="count" id="cnt"></span>
</div>
<div class="thumbs" id="th"></div>
<script>
const U = __URLS__; let i = 0;
const main = document.getElementById('main'), big = document.getElementById('big'),
      th = document.getElementById('th'), cnt = document.getElementById('cnt');
function show(k){
  i = (k + U.length) % U.length; big.src = U[i]; cnt.textContent = (i + 1) + ' / ' + U.length;
  [...th.children].forEach((e, j) => e.className = (j === i ? 'on' : ''));
}
if (!U.length) {
  main.innerHTML = '<div class="empty">💍</div>';
} else {
  U.forEach((s, k) => { const t = document.createElement('img'); t.src = s; t.onclick = () => show(k); th.appendChild(t); });
  document.getElementById('prev').onclick = () => show(i - 1);
  document.getElementById('next').onclick = () => show(i + 1);
  if (U.length < 2) { ['prev','next','cnt'].forEach(x => document.getElementById(x).style.display = 'none'); th.style.display = 'none'; }
  let x0 = null;
  main.addEventListener('touchstart', e => x0 = e.touches[0].clientX, {passive: true});
  main.addEventListener('touchend', e => { if (x0 === null) return; const dx = e.changedTouches[0].clientX - x0;
    if (Math.abs(dx) > 40) show(i + (dx < 0 ? 1 : -1)); x0 = null; });
  document.addEventListener('keydown', e => { if (e.key === 'ArrowLeft') show(i - 1); if (e.key === 'ArrowRight') show(i + 1); });
  show(0);
}
try {  // 打開商品頁時捲回最上面
  const d = window.parent.document;
  d.querySelectorAll('section.main, [data-testid="stMain"], [data-testid="stAppViewContainer"]').forEach(e => e.scrollTo(0, 0));
  window.parent.scrollTo(0, 0);
} catch (e) {}
</script>""".replace("__URLS__", urls)


def render_product_page(sku: str) -> None:
    m = inv_df[(inv_df["商品代號"] == sku) & (inv_df["上架狀態"] == "上架")]
    if st.button("← 回到商品列表"):
        close_product()
    if m.empty:
        st.info("這個商品目前沒有販售，看看其他商品吧！")
        return
    row = m.iloc[0]
    name, cat, price = row["商品名稱"], row["類別"], float(row["售價"])
    avail, photos = int(row[ms.FRONT_SHIP_LOC]), ms.get_photos(row)

    left, right = st.columns([1.25, 1])
    with left:
        h = 560 if len(photos) > 1 else 475
        if hasattr(st, "iframe"):   # 新版 Streamlit
            st.iframe(gallery_html(photos), height=h)
        else:                       # 舊版 Streamlit
            components.html(gallery_html(photos), height=h, scrolling=False)
    with right:
        st.markdown(f"## {html.escape(name)}")
        st.caption(f"商品代號：{sku}｜類別：{cat}")
        st.markdown(f"# NT$ {ms.money(price)}")
        promos = [r for _, r in ms.active_promotions().iterrows() if r["適用類別"] in ("", "全部", cat)]
        for r in promos:
            st.markdown(f"<span style='display:inline-block;background:#F3E9DC;color:#5D4037;border-radius:12px;"
                        f"padding:3px 10px;margin:2px 4px 2px 0;font-size:0.9em'>🎉 {html.escape(r['方案名稱'])}｜"
                        f"{html.escape(ms.describe_promo(r))}</span>", unsafe_allow_html=True)
        st.write("")
        st.write(f"現貨 **{avail}** 件" if avail > 0 else "🚫 目前已售完")
        in_cart = ss.cart.get(sku, 0)
        if in_cart:
            st.caption(f"購物車裡已有 {in_cart} 件")
        qty = st.number_input("數量", min_value=1, max_value=max(1, avail), value=1, key=f"pqty_{sku}")
        if st.button("🛒 加入購物車", key=f"padd_{sku}", disabled=(avail <= 0), type="primary", **ms.WIDE):
            if in_cart + qty > avail:
                st.warning(f"庫存只剩 {avail} 件（購物車已有 {in_cart} 件）")
            else:
                ss.cart[sku] = in_cart + qty
                st.toast(f"已加入 {name} x {qty}")
                st.rerun()
        n_cart = sum(ss.cart.values())
        if n_cart and st.button(f"前往結帳（購物車 {n_cart} 件）", key="goto_cart", **ms.WIDE):
            close_product()


# ---------------- 單一商品頁（網址帶 ?sku=商品代號 時顯示） ----------------
_qp_sku = st.query_params.get("sku", "")
if _qp_sku:
    render_product_page(str(_qp_sku))
    st.stop()

tab_shop, tab_me = st.tabs(["🛍️ 選購商品", "📦 會員中心"])

# =====================================================================
# 選購 + 購物車
# =====================================================================
with tab_shop:
    col_shop, col_cart = st.columns([2, 1])

    with col_shop:
        f_col1, f_col2 = st.columns([1, 1.5])
        categories = ["全部"] + sorted(inv_df["類別"].unique().tolist())
        selected_cat = f_col1.selectbox("商品分類", categories)
        keyword = f_col2.text_input("搜尋商品名稱或代號", "")

        # 前台只顯示後台設定為「上架」的商品（功能 1）
        view_df = inv_df[inv_df["上架狀態"] == "上架"].copy()
        if selected_cat != "全部":
            view_df = view_df[view_df["類別"] == selected_cat]
        if keyword.strip():
            k = keyword.strip()
            view_df = view_df[view_df["商品名稱"].str.contains(k, case=False, regex=False)
                              | view_df["商品代號"].str.contains(k, case=False, regex=False)]

        if view_df.empty:
            st.info("目前此分類或搜尋條件下沒有商品。")
        rows = list(view_df.iterrows())
        for start_i in range(0, len(rows), 3):   # 每列 3 張商品卡
            grid = st.columns(3)
            for col, (_, row) in zip(grid, rows[start_i:start_i + 3]):
                sku, name, cat = row["商品代號"], row["商品名稱"], row["類別"]
                price, avail = float(row["售價"]), int(row[ms.FRONT_SHIP_LOC])
                photos = ms.get_photos(row)
                with col, card_box():
                    st.markdown(cover_html(photos), unsafe_allow_html=True)
                    if st.button("🔍 查看商品", key=f"view_{sku}", **ms.WIDE):
                        open_product(sku)
                    stock_txt = f"現貨 {avail} 件" if avail > 0 else "🚫 已售完"
                    st.markdown(f"**{html.escape(name)}**  \n<span style='color:#888;font-size:0.85em'>{html.escape(sku)}｜{html.escape(cat)}｜{stock_txt}</span>",
                                unsafe_allow_html=True)
                    st.markdown(f"### NT$ {ms.money(price)}")
                    add_qty = st.number_input("數量", min_value=1, max_value=max(1, avail), value=1, key=f"qty_{sku}")
                    if st.button("🛒 加入購物車", key=f"add_{sku}", disabled=(avail <= 0), **ms.WIDE):
                        in_cart = ss.cart.get(sku, 0)
                        if in_cart + add_qty > avail:
                            st.warning(f"庫存只剩 {avail} 件（購物車已有 {in_cart} 件）")
                        else:
                            ss.cart[sku] = in_cart + add_qty
                            st.toast(f"已加入 {name} x {add_qty}")
                            st.rerun()

    with col_cart:
        st.subheader("🛒 購物車")
        items, gone = ms.build_cart(ss.cart, inv_df)
        if gone:   # 後台下架 → 自動從購物車移除
            for s in gone: ss.cart.pop(s, None)
            st.warning(f"有商品已下架，已從購物車移除：{', '.join(gone)}")

        if not items:
            st.info("購物車目前是空的，請先從左側加入商品。")
        else:
            price = ms.price_cart(items, ss.coupon_code, member_id)

            for it in items:
                r1, r2 = st.columns([5, 1])
                warn = f"　⚠️ 庫存只剩 {it['avail']}" if it["qty"] > it["avail"] else ""
                r1.write(f"• **{it['name']}** x {it['qty']} = NT$ {ms.money(it['price'] * it['qty'])}{warn}")
                if r2.button("✕", key=f"rm_{it['sku']}"):
                    ss.cart.pop(it["sku"], None)
                    st.rerun()

            st.divider()
            st.write(f"商品小計：NT$ {ms.money(price['subtotal'])}")
            if price["promo_disc"] > 0:
                st.write(f"🎉 {price['promo_name']}：**-NT$ {ms.money(price['promo_disc'])}**")
            for h in ms.promo_hints(items):
                st.caption(f"💡 {h}")

            # ---- 折扣碼（功能 4） ----
            k1, k2 = st.columns([3, 1.3])
            code_in = k1.text_input("折扣碼", placeholder="輸入折扣碼", label_visibility="collapsed", key="coupon_input")
            if k2.button("套用", **ms.WIDE):
                ss.coupon_code = code_in.strip().upper()
                st.rerun()
            if ss.coupon_code:
                cp = price["coupon"]
                if cp["ok"]:
                    st.write(f"🎟️ {cp['msg']}：**-NT$ {ms.money(price['coupon_disc'])}**")
                else:
                    st.warning(f"🎟️ {ss.coupon_code}：{cp['msg']}")
                if st.button("取消使用折扣碼"):
                    ss.coupon_code = ""
                    st.rerun()

            st.markdown(f"### 應付金額：NT$ {ms.money(price['total'])}")

            # ---- 結帳 ----
            m = ss.member or {}
            with st.form("checkout_form"):
                if not ss.member:
                    st.caption("💡 登入會員可自動帶入資料、查詢訂單，還能使用會員專屬折扣碼")
                cust_name = st.text_input("收件人姓名 *", value=m.get("姓名", ""))
                cust_phone = st.text_input("聯絡電話 *", value=m.get("會員帳號", ""))
                payment_method = st.selectbox("付款方式", ["ATM 轉帳 / 超商代碼", "信用卡 / 線上刷卡（預留金流 API）", "貨到付款 / 待確認"])
                logistics_method = st.selectbox("物流方式", ["7-11 交貨便 / 賣貨便（預留物流 API）", "全家店到店", "宅配到府"])
                address_info = st.text_input("收件地址或超商門市名稱 *", value=m.get("預設收件資訊", ""))
                save_addr = st.checkbox("存成我的常用收件資訊", value=False) if ss.member else False
                submitted = st.form_submit_button(f"送出訂單（NT$ {ms.money(price['total'])}）", **ms.WIDE)

                if submitted:
                    if not cust_name.strip() or not cust_phone.strip() or not address_info.strip():
                        st.error("請完整填寫姓名、電話與收件資訊。")
                    else:
                        ok, res = ms.place_order(
                            ss.cart,
                            {"姓名": cust_name.strip(), "電話": cust_phone.strip(), "收件資訊": address_info.strip()},
                            member_id, payment_method, logistics_method, ss.coupon_code,
                        )
                        if ok:
                            if save_addr:
                                ss.member = ms.update_member(member_id, 預設收件資訊=address_info.strip())
                            ss.cart, ss.coupon_code = {}, ""
                            ss.flash = (f"✅ 訂單 {res['訂單編號']} 已成立！應付 NT$ {ms.money(res['訂單金額'])}｜{res['pay_info']}"
                                        + ("　（可到「會員中心」查詢訂單）" if member_id else ""))
                            st.rerun()
                        else:
                            st.error(res)

# =====================================================================
# 會員中心
# =====================================================================
with tab_me:
    if not ss.member:
        st.info("請先從左側登入或註冊會員。")
    else:
        mem = ss.member
        st.subheader(f"👋 {mem['姓名']} 的會員中心")
        st.caption(f"帳號：{mem['會員帳號']}｜等級：{mem['會員等級']}｜加入時間：{mem['註冊時間'][:10]}")

        st.markdown("#### 📦 我的訂單")
        orders = ms.read_table("orders")
        mine = orders[orders["會員帳號"] == mem["會員帳號"]].iloc[::-1]
        if mine.empty:
            st.caption("還沒有訂單喔，快去逛逛吧！")
        else:
            st.dataframe(mine[["訂單編號", "下單時間", "商品明細", "行銷折抵", "折扣碼折抵", "訂單金額", "物流方式", "訂單狀態"]],
                         hide_index=True, **ms.WIDE)

        a, b = st.columns(2)
        with a:
            st.markdown("#### ✏️ 修改資料")
            with st.form("profile_form"):
                p_name = st.text_input("姓名", value=mem["姓名"])
                p_email = st.text_input("Email", value=mem["Email"])
                p_addr = st.text_input("常用收件資訊", value=mem["預設收件資訊"])
                if st.form_submit_button("儲存"):
                    if p_email.strip() and not ms.EMAIL_RE.match(p_email.strip()):
                        st.error("Email 格式不正確")
                    else:
                        ss.member = ms.update_member(mem["會員帳號"], 姓名=p_name.strip(), Email=p_email.strip().lower(), 預設收件資訊=p_addr.strip())
                        ss.flash = "✅ 會員資料已更新"
                        st.rerun()
        with b:
            st.markdown("#### 🔑 修改密碼")
            with st.form("pw_form", clear_on_submit=True):
                old_pw = st.text_input("目前密碼", type="password")
                new_pw = st.text_input("新密碼（至少 6 碼）", type="password")
                new_pw2 = st.text_input("再輸入一次新密碼", type="password")
                if st.form_submit_button("更新密碼"):
                    if not ms.check_password(mem["會員帳號"], old_pw):
                        st.error("目前密碼不正確")
                    elif len(new_pw) < 6 or new_pw != new_pw2:
                        st.error("新密碼至少 6 碼，且兩次要輸入一樣")
                    else:
                        ms.set_password(mem["會員帳號"], new_pw)
                        st.success("密碼已更新")
