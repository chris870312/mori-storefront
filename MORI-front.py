import html
import json
from datetime import date
import streamlit as st
import streamlit.components.v1 as components

import mori_store as ms   # ✨ 與後台共用的資料層（要跟這個檔案一起放上 GitHub）

st.set_page_config(page_title="MORI 飾物所", page_icon="🌲", layout="wide", initial_sidebar_state="collapsed")

# =====================================================================
# 品牌色票與樣式（依照 MORI 視覺參考稿）
# =====================================================================
INK, BROWN, LOGO_BROWN, OAT, CREAM, SOFT = "#2E2620", "#655247", "#6E503C", "#E8DCCB", "#F7F3ED", "#EFE6D9"
_CSS = f"""
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,400;0,500;1,400&family=EB+Garamond:wght@400;500&family=Noto+Sans+TC:wght@300;400;500&family=Noto+Serif+TC:wght@400;500&display=swap" rel="stylesheet">
<style>
.stApp {{ background:{CREAM}; color:{INK}; }}
.stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea, .stApp button, .stApp td, .stApp th {{
  font-family:'Noto Sans TC', sans-serif; }}
.stApp h1, .stApp h2, .stApp h3, .stApp h4 {{ font-family:'Noto Serif TC', serif !important; font-weight:400 !important;
  color:{INK}; letter-spacing:.06em; }}
header[data-testid="stHeader"] {{ display:none; }}
.block-container {{ padding-top:0 !important; padding-bottom:0 !important; max-width:1280px; }}
[data-testid="stSidebar"], [data-testid="collapsedControl"] {{ display:none; }}

/* 一般按鈕：細框、直角 */
.stButton > button, .stFormSubmitButton > button {{ border-radius:0; border:1px solid {BROWN}; background:transparent;
  color:{INK}; letter-spacing:.1em; box-shadow:none; }}
.stButton > button:hover, .stFormSubmitButton > button:hover {{ background:{BROWN}; color:{CREAM}; border-color:{BROWN}; }}
.stButton > button:focus:not(:active) {{ color:{INK}; border-color:{BROWN}; }}
.stButton > button[kind="primary"], .stFormSubmitButton > button {{ background:{BROWN}; color:{CREAM}; }}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button:hover {{ background:{INK}; border-color:{INK}; color:{CREAM}; }}
.stButton > button:disabled {{ opacity:.45; }}
/* 輸入框 */
div[data-baseweb="input"], div[data-baseweb="select"] > div, div[data-baseweb="textarea"] {{ border-radius:0 !important; }}
div[data-baseweb="input"]:focus-within, div[data-baseweb="select"] > div:focus-within {{ border-color:{BROWN} !important; }}
button[data-baseweb="tab"][aria-selected="true"], button[data-baseweb="tab"][aria-selected="true"] p {{ color:{BROWN} !important; }}
div[data-baseweb="tab-highlight"] {{ background:{BROWN} !important; }}
[data-testid="stVerticalBlockBorderWrapper"] {{ border-radius:0 !important; border-color:rgba(101,82,71,.18) !important; background:#FBF9F5; }}

/* 頁首：LOGO、選單、圖示 */
[class*="st-key-nav_"] button, [class*="st-key-hdr_"] button {{ border:0 !important; background:transparent !important;
  color:{INK} !important; padding:6px 4px !important; min-height:40px; box-shadow:none !important; }}
[class*="st-key-nav_"] button p {{ font-size:14px !important; letter-spacing:.08em; white-space:nowrap; }}
[class*="st-key-nav_"] button:hover p, [class*="st-key-hdr_"] button:hover p {{ color:{BROWN}; }}
[class*="st-key-nav_"][class*="_on"] button p {{ border-bottom:1px solid {INK}; padding-bottom:2px; }}
[class*="st-key-navrow"] [data-testid="stHorizontalBlock"] {{ justify-content:center; gap:34px !important; flex-wrap:nowrap !important; }}
[class*="st-key-navrow"] [data-testid="stColumn"] {{ flex:0 0 auto !important; width:auto !important; min-width:0 !important; }}
[class*="st-key-navrow"] [data-testid="stColumn"] .stButton, [class*="st-key-navrow"] [data-testid="stColumn"] button {{ width:auto !important; }}
.st-key-hdr_logo button p {{ font-family:'Cormorant Garamond', serif !important; font-size:34px !important;
  letter-spacing:.06em; color:{LOGO_BROWN}; line-height:1; }}
.st-key-hdr_cart button p, .st-key-hdr_member button p, .st-key-hdr_search button p {{ font-size:13px !important; }}
.mori-topbar {{ background:{BROWN}; color:{CREAM}; text-align:center; font-size:13px; letter-spacing:.12em;
  padding:11px 16px; box-shadow:0 0 0 100vmax {BROWN}; clip-path:inset(0 -100vmax); margin-bottom:6px; }}
.mori-rule {{ height:1px; background:rgba(101,82,71,.16); box-shadow:0 0 0 100vmax rgba(101,82,71,.16);
  clip-path:inset(0 -100vmax); margin:4px 0 22px; }}
.stApp .mori-eyebrow {{ font-family:'Cormorant Garamond', serif; font-size:16px; letter-spacing:.24em; color:{BROWN}; margin:0 0 6px; }}
.stApp .mori-h2 {{ font-family:'Noto Serif TC', serif; font-size:28px; letter-spacing:.1em; margin:0 0 22px; color:{INK}; }}
.stApp .mori-card-name {{ font-size:15px; letter-spacing:.06em; margin:6px 0 2px; color:{INK}; }}
.stApp .mori-card-meta {{ font-size:12px; color:{BROWN}; letter-spacing:.04em; }}
.stApp .mori-card-price {{ font-size:16px; letter-spacing:.04em; margin:6px 0 4px; color:{INK}; }}
.mori-chip {{ display:inline-block; background:{SOFT}; color:{BROWN}; padding:3px 10px; margin:2px 4px 2px 0; font-size:.88em; }}
.st-key-footer {{ background:{LOGO_BROWN}; box-shadow:0 0 0 100vmax {LOGO_BROWN};
  clip-path:inset(0 -100vmax -100vmax -100vmax); margin-top:90px; padding:56px 8px 28px; }}
.st-key-footer p, .st-key-footer span {{ color:{CREAM}; }}
.stApp .mori-ft-head {{ font-family:'Cormorant Garamond', serif; font-size:17px; letter-spacing:.18em; color:{CREAM};
  margin:0 0 10px; }}
[class*="st-key-ft_"] button {{ border:0 !important; background:transparent !important; padding:0 !important;
  min-height:0 !important; box-shadow:none !important; justify-content:flex-start; }}
[class*="st-key-ft_"] button p {{ color:{OAT} !important; font-size:14px !important; letter-spacing:.06em; }}
[class*="st-key-ft_"] button:hover p {{ color:{CREAM} !important; text-decoration:underline; }}
.mori-footer {{ background:{LOGO_BROWN}; color:{CREAM}; margin-top:80px; padding:56px 8px 28px;
  box-shadow:0 0 0 100vmax {LOGO_BROWN}; clip-path:inset(0 -100vmax -100vmax -100vmax); }}
.mori-footer a {{ color:{OAT} !important; text-decoration:none; }}

@media (max-width: 640px) {{
  .st-key-hdr_logo button p {{ font-size:28px !important; }}
  [class*="st-key-navrow"] [data-testid="stHorizontalBlock"] {{ justify-content:flex-start; overflow-x:auto; gap:18px !important; }}
  [class*="st-key-navrow"] [data-testid="stColumn"], [class*="st-key-iconrow"] [data-testid="stColumn"] {{
    min-width:auto !important; width:auto !important; flex:0 0 auto !important; }}
  [class*="st-key-iconrow"] [data-testid="stHorizontalBlock"] {{ flex-wrap:nowrap !important; justify-content:flex-end; }}
}}
</style>
"""
# Markdown 遇到空白行會中斷 HTML 區塊，所以把空白行拿掉；樣式和最上方公告列一起送出，避免多一條空白
_CSS = "\n".join(line for line in _CSS.splitlines() if line.strip())

ss = st.session_state
ss.setdefault("cart", {})          # {商品代號: 數量}
ss.setdefault("member", None)      # 登入中的會員資料 (dict)
ss.setdefault("coupon_code", "")   # 已套用的折扣碼
ss.setdefault("flash", None)       # 下單成功等一次性訊息
ss.setdefault("view", "shop")      # shop / cart / member / story
ss.setdefault("show_search", False)
ss.setdefault("hero", True)
ss.setdefault("cat", "全部")
ss.setdefault("kw", "")

ms.init_storage()
inv_df = ms.load_inventory()
site = ms.get_site()
member_id = ss.member["會員帳號"] if ss.member else ""
NAV_CATS = [c for c in ms.CATEGORY_OPTIONS if c != "其他"]
EN = {"全部": "ALL ITEMS", "耳環": "EARRINGS", "項鍊": "NECKLACES", "戒指": "RINGS", "手環": "BRACELETS", "手鍊": "BRACELETS", "其他": "OTHERS"}



# =====================================================================
# ✏️ 可自行修改的文字：常見問題、保養說明、隱私權政策
#    （數字和規定請依 MORI 實際做法調整，例如出貨天數、運費、保固）
# =====================================================================
SHIP_DAYS = "3–5 個工作天"   # 付款確認後多久出貨

FAQ = [
    ("如何下單？",
     "在商品頁選好數量後按「加入購物車」，再點右上角的購物袋進入結帳，填寫收件資訊、選擇付款與物流方式後送出即可。"
     "訂單成立後畫面會顯示訂單編號；登入會員的話，也可以在「會員中心」隨時查詢。"),
    ("有哪些付款方式？",
     "目前提供 ATM 轉帳／超商代碼、信用卡線上刷卡，以及貨到付款。選擇 ATM 或超商代碼時，請在期限內完成付款，"
     "我們確認款項後就會為你安排出貨。"),
    ("下單後多久會出貨？",
     f"現貨商品於付款確認後約 {SHIP_DAYS}出貨（不含週末及國定假日）。如遇新品上市或活動期間訂單較多，"
     "可能稍有延遲，我們會主動通知你。"),
    ("有哪些運送方式？運費怎麼算？",
     "可選擇 7-11 交貨便／賣貨便、全家店到店或宅配到府。運費依你選擇的物流方式計算，"
     "如有運費相關問題，歡迎透過「聯絡我們」詢問。"),
    ("訂單成立後可以修改或取消嗎？",
     "商品出貨前都可以修改或取消，請盡快透過「聯絡我們」告訴我們你的訂單編號與需要調整的內容。"
     "商品一旦寄出就無法修改，需改走退貨流程。"),
    ("可以退換貨嗎？",
     "依消費者保護法，網路購物享有收到商品後 7 天的猶豫期，期間內可以申請退貨，無須說明理由。"
     "為了讓下一位顧客也能收到完整的商品，請將商品連同原包裝、配件一起寄回。"
     "依顧客要求製作的客製化商品（例如刻字），會在下單前另外告知不適用 7 天猶豫期。"),
    ("收到的商品有瑕疵或寄錯怎麼辦？",
     "非常抱歉造成你的困擾！請在收到商品 7 天內拍下商品與包裝的照片，透過「聯絡我們」提供訂單編號，"
     "我們確認後會儘快為你更換，往返運費由 MORI 負擔。"),
    ("配戴後皮膚會過敏嗎？",
     "每個人的膚質不同，若你的耳朵或皮膚比較敏感，建議選擇 925 純銀、醫療鋼或抗敏材質的款式，"
     "購買前也可以先詢問我們商品的材質。配戴時如有紅、腫、癢等不適，請立即取下並停止配戴。"),
    ("飾品會氧化、變色嗎？",
     "銀飾和金屬飾品接觸空氣、汗水、香水後，自然會慢慢氧化，這是正常現象。"
     "只要依照「保養說明」的方式配戴與收納，就能大幅延長飾品的光澤。"),
    ("飾品壞掉可以維修嗎？",
     "如果遇到斷裂、扣頭鬆脫、掉鑽等情況，歡迎拍照透過「聯絡我們」詢問，我們會協助評估可以如何處理。"),
    ("加入會員有什麼好處？",
     "加入會員後，結帳時會自動帶入你的資料，可以隨時查詢訂單紀錄，還能使用會員專屬的折扣碼。"),
    ("忘記會員密碼怎麼辦？",
     "請透過「聯絡我們」提供你註冊的手機號碼，我們確認身分後會協助你重設密碼。"
     "登入後也可以在「會員中心」自行修改密碼。"),
]

CARE_TIPS = [
    ("最後戴上、最先取下",
     "化妝、噴香水、擦乳液之後再戴上飾品；回家後第一件事先把飾品取下。化學成分是飾品變色的主要原因。"),
    ("避開水、汗水與化學物質",
     "洗澡、游泳、泡溫泉、運動、做家事前請取下飾品。海水、泳池的氯、溫泉的硫磺都會加速氧化。"),
    ("配戴後輕輕擦拭",
     "每次取下後，用乾淨的軟布（例如眼鏡布）把汗水和油脂擦乾淨再收起來。"),
    ("分開、密封收納",
     "每件飾品分別放進夾鏈袋，擠出空氣後封好，可以隔絕空氣減緩氧化，也避免互相刮傷或鍊子打結。"
     "收納盒裡可以放一包乾燥劑，並放在不潮濕、不直曬的地方。"),
    ("睡覺時記得取下",
     "睡覺翻身容易壓到、勾到飾品，造成變形或斷裂。"),
]
CARE_BY_MATERIAL = [
    ("925 純銀",
     "銀飾氧化變黑是正常現象，可以用拭銀布輕輕擦拭恢復光澤。洗銀水請避免用在有鍍層、珍珠或寶石的部位。"),
    ("鍍金、鍍玫瑰金",
     "鍍層很薄，請避免用拭銀布或粗糙的布用力擦，以免把鍍層磨掉。只要用軟布輕輕擦乾淨即可。"),
    ("醫療鋼、不鏽鋼",
     "不容易氧化、也比較耐水，但長時間接觸汗水或海水仍可能失去光澤，配戴後擦乾就能維持得很好。"),
    ("珍珠",
     "珍珠是有機寶石，怕酸、怕汗、怕香水。配戴後用軟布擦拭，平放收納，避免和其他飾品碰撞。"),
    ("水鑽、天然石",
     "避免碰撞和摔落，以免掉鑽或裂開。黏鑽款請不要泡水，以免黏膠鬆脫。"),
]

PRIVACY_UPDATED = "2026 年 12 月 18 日"
PRIVACY = [
    ("一、適用範圍",
     "本隱私權政策適用於你使用 MORI 飾物所網站（以下稱「本網站」）時，我們蒐集、處理及利用你個人資料的方式。"),
    ("二、我們蒐集的資料",
     "當你註冊會員、下單或訂閱電子報時，我們可能蒐集：姓名、手機號碼、Email、生日、收件地址或超商門市、"
     "訂單與消費紀錄。會員密碼會先經過加密（雜湊）處理後才儲存，任何人（包括 MORI）都無法看到你的原始密碼。"),
    ("三、蒐集目的與利用方式",
     "我們只會在下列目的範圍內使用你的資料：處理訂單、付款與出貨、提供會員服務與客服聯繫、訂單與商品相關通知，"
     "以及在你訂閱電子報時寄送新品與活動消息。"),
    ("四、資料的利用期間、地區與對象",
     "我們會在本網站營運期間，以及法令規定或為履行契約所需的期間內保存你的資料。"
     "為了完成出貨與付款，會在必要範圍內將收件資訊提供給物流與金流合作廠商。"
     "本網站使用雲端服務（例如 Google 試算表、Streamlit 網站平台）儲存與運作資料，資料可能存放於這些服務的伺服器所在地。"
     "除上述情況或依法令要求外，我們不會將你的個人資料出售、交換或提供給其他第三方。"),
    ("五、你的權利",
     "依個人資料保護法，你可以向我們請求：查詢或閱覽、製給複製本、補充或更正、停止蒐集處理或利用，以及刪除你的個人資料。"
     "請透過「聯絡我們」提出申請，我們會在確認身分後儘速處理。若你選擇不提供必要的資料，我們可能無法完成你的訂單或會員服務。"),
    ("六、資料安全",
     "我們會採取合理的技術與管理措施保護你的個人資料，避免遭到未經授權的存取、竄改或外洩。"),
    ("七、Cookie 與瀏覽紀錄",
     "本網站會使用必要的 Cookie 或瀏覽器暫存資料，維持你的購物車內容與登入狀態。你可以在瀏覽器設定中停用 Cookie，"
     "但部分功能可能因此無法正常使用。"),
    ("八、電子報",
     "訂閱電子報後，如果不想再收到消息，隨時可以透過「聯絡我們」告訴我們，我們會將你從名單中移除。"),
    ("九、政策修訂",
     "我們可能因法令或服務調整而修訂本政策，修訂後會公布於本頁面。"),
]

# =====================================================================
# 共用小工具
# =====================================================================
def esc(x) -> str:
    return html.escape(str(x), quote=True)


def cols(spec, **kw):
    try:
        return st.columns(spec, vertical_alignment="center", **kw)
    except TypeError:   # 舊版 Streamlit 沒有 vertical_alignment
        return st.columns(spec, **kw)


def keyed_container(key):
    try:
        return st.container(key=key)
    except TypeError:   # 舊版 Streamlit 沒有 key 參數
        return st.container()


def note(text):
    st.markdown(f"<div style='background:{SOFT};color:{BROWN};padding:14px 16px;font-size:14px;letter-spacing:.04em'>"
                f"{esc(text)}</div>", unsafe_allow_html=True)


def card_box():
    try:
        return st.container(border=True)
    except TypeError:   # 舊版 Streamlit 沒有 border 參數
        return st.container()


def icon_button(label, icon, emoji, key, **kw):
    try:
        return st.button(label, icon=icon, key=key, **kw)
    except TypeError:   # 舊版 Streamlit 沒有 icon 參數
        return st.button(f"{emoji} {label}", key=key, **kw)


def go(view, **state):
    """切換頁面（同一個瀏覽器分頁內，購物車和登入狀態都會保留）。"""
    ss.view = view
    for k, v in state.items():
        ss[k] = v
    if "sku" in st.query_params:
        del st.query_params["sku"]
    st.rerun()


def cover_html(photos, ratio="4 / 5"):
    if photos:
        return (f"<img src='{esc(photos[0])}' loading='lazy' "
                f"style='width:100%;aspect-ratio:{ratio};object-fit:cover;display:block'>")
    return (f"<div style='width:100%;aspect-ratio:{ratio};background:{SOFT};color:{BROWN};display:flex;align-items:center;"
            f"justify-content:center;font-family:Cormorant Garamond,serif;font-size:22px;letter-spacing:.2em'>MORI</div>")


def open_product(sku):
    st.query_params["sku"] = sku   # 網址會變成 ...streamlit.app/?sku=商品代號，可直接分享
    st.rerun()


def close_product():
    if "sku" in st.query_params:
        del st.query_params["sku"]
    st.rerun()


def section_title(eyebrow, title):
    st.markdown(f"<p class='mori-eyebrow'>{esc(eyebrow)}</p><p class='mori-h2'>{esc(title)}</p>", unsafe_allow_html=True)


def gallery_html(photos) -> str:
    """商品頁的相簿：大圖 + 左右箭頭 + 縮圖列（點縮圖切換、可左右滑、鍵盤方向鍵）。"""
    urls = json.dumps(photos or [], ensure_ascii=False).replace("</", "<\\/")
    return """
<style>
  body{margin:0;font-family:sans-serif}
  .main{position:relative;width:100%;height:460px;background:#EFE6D9;overflow:hidden;
        display:flex;align-items:center;justify-content:center;user-select:none}
  .main img{max-width:100%;max-height:100%;object-fit:contain}
  .empty{font-family:Georgia,serif;font-size:28px;letter-spacing:.2em;color:#655247}
  .nav{position:absolute;top:50%;transform:translateY(-50%);border:none;background:rgba(247,243,237,.92);
       width:40px;height:40px;border-radius:50%;font-size:24px;line-height:40px;cursor:pointer;color:#655247;
       box-shadow:0 1px 5px rgba(0,0,0,.2)}
  .nav:hover{background:#fff}
  .prev{left:12px}.next{right:12px}
  .count{position:absolute;bottom:10px;right:12px;background:rgba(46,38,32,.5);color:#F7F3ED;font-size:12px;
         padding:2px 9px;border-radius:10px}
  .thumbs{display:flex;gap:10px;margin-top:12px;flex-wrap:wrap}
  .thumbs img{width:68px;height:68px;object-fit:cover;cursor:pointer;border:1px solid transparent;opacity:.6;transition:opacity .15s}
  .thumbs img:hover{opacity:1}
  .thumbs img.on{border-color:#2E2620;opacity:1}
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
  main.innerHTML = '<div class="empty">MORI</div>';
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


def show_html_frame(content, height):
    if hasattr(st, "iframe"):   # 新版 Streamlit
        st.iframe(content, height=height)
    else:                       # 舊版 Streamlit
        components.html(content, height=height, scrolling=False)


def add_to_cart(sku, qty, avail, name) -> bool:
    in_cart = ss.cart.get(sku, 0)
    if in_cart + qty > avail:
        st.warning(f"庫存只剩 {avail} 件（購物車已有 {in_cart} 件）")
        return False
    ss.cart[sku] = in_cart + qty
    st.toast(f"已加入 {name} x {qty}")
    return True


# =====================================================================
# 頁首：公告列 + LOGO + 選單 + 搜尋／會員／購物車
# =====================================================================
promo_lines = ms.promo_banner_lines()   # 有行銷活動時，公告列顯示活動（功能 2）
top_text = "　·　".join(f"🎉 {t}" for t in promo_lines) if promo_lines else site["公告文字"]
st.markdown(_CSS + f"\n<div class='mori-topbar'>{esc(top_text)}</div>", unsafe_allow_html=True)

if site["頁首LOGO"]:   # 有上傳 LOGO 圖時，把圖片放在 LOGO 按鈕上（按了一樣回首頁）
    logo = site["頁首LOGO"].replace('"', "").replace("\\", "").replace(")", "%29")
    st.markdown(f"<style>.st-key-hdr_logo button {{ background:url(\"{logo}\") left center / contain no-repeat !important;"
                f" width:190px; height:52px; }} .st-key-hdr_logo button p {{ visibility:hidden; }}</style>",
                unsafe_allow_html=True)

# 後台下架的商品，每次打開任何頁面都先從購物車移除（右上角件數才會正確）
_, _gone = ms.build_cart(ss.cart, inv_df)
if _gone:
    for _s in _gone:
        ss.cart.pop(_s, None)
    ss.flash = f"有商品已下架，已從購物車移除：{', '.join(_gone)}"
cart_count = sum(ss.cart.values())
in_product = bool(st.query_params.get("sku", ""))
with keyed_container("header"):
    h_logo, h_nav, h_icons = cols([2.2, 5.6, 2.2])
    with h_logo:
        if st.button("MORI", key="hdr_logo", help="回到首頁"):
            go("shop", cat="全部", kw="", hero=True, show_search=False)
    with h_nav, keyed_container("navrow"):
        labels = ["新品 New"] + NAV_CATS + ["品牌故事"]
        for i, (c, label) in enumerate(zip(cols(len(labels)), labels)):
            active = (not in_product) and (
                (ss.view == "story" and label == "品牌故事")
                or (ss.view == "shop" and label == ss.cat)
                or (ss.view == "shop" and label == "新品 New" and ss.cat == "全部" and not ss.hero))
            with c:
                if st.button(label, key=f"nav_{i}{'_on' if active else ''}"):
                    if label == "品牌故事":
                        go("story")
                    go("shop", cat="全部" if label == "新品 New" else label, kw="", hero=False)
    with h_icons, keyed_container("iconrow"):
        i1, i2, i3 = cols(3)
        with i1:
            if icon_button("搜尋", ":material/search:", "🔍", "hdr_search", help="搜尋商品"):
                ss.show_search = not ss.show_search
                if ss.view != "shop" or in_product:
                    go("shop", show_search=True)
                st.rerun()
        with i2:
            if icon_button(ss.member["姓名"][:4] if ss.member else "登入", ":material/person:", "👤", "hdr_member",
                           help="會員中心 / 登入"):
                go("member")
        with i3:
            if icon_button(str(cart_count), ":material/shopping_bag:", "🛒", "hdr_cart", help="購物車"):
                go("cart")
st.markdown("<div class='mori-rule'></div>", unsafe_allow_html=True)

if ss.show_search and ss.view == "shop" and not in_product:
    s1, s2, s3 = cols([6, 1.2, 1.2])
    q = s1.text_input("搜尋", value=ss.kw, placeholder="搜尋商品名稱或代號", label_visibility="collapsed", key="kw_top")
    if s2.button("搜尋", key="do_search", type="primary", **ms.WIDE):
        go("shop", kw=q.strip(), hero=not q.strip(), cat="全部")
    if s3.button("關閉", key="close_search", **ms.WIDE):
        ss.show_search = False
        st.rerun()

if ss.flash:
    st.success(ss.flash)
    ss.flash = None


# =====================================================================
# 購物車與結帳（購物車頁、首頁右側都用這一份）
# =====================================================================
def render_cart():
    items, gone = ms.build_cart(ss.cart, inv_df)
    if gone:   # 後台下架 → 自動從購物車移除
        for s in gone:
            ss.cart.pop(s, None)
        st.warning(f"有商品已下架，已從購物車移除：{', '.join(gone)}")
    if not items:
        note("購物車目前是空的，去逛逛吧！")
        return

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

    # ---- 折扣碼 ----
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
                                + ("　（可到右上角「會員中心」查詢訂單）" if member_id else ""))
                    st.rerun()
                else:
                    st.error(res)


# =====================================================================
# 頁面：單一商品頁（網址帶 ?sku=商品代號 時顯示）
# =====================================================================
def render_product_page(sku: str) -> None:
    m = inv_df[(inv_df["商品代號"] == sku) & (inv_df["上架狀態"] == "上架")]
    if st.button("← 回到商品列表"):
        close_product()
    if m.empty:
        note("這個商品目前沒有販售，看看其他商品吧！")
        return
    row = m.iloc[0]
    name, cat, price = row["商品名稱"], row["類別"], float(row["售價"])
    avail, photos = int(row[ms.FRONT_SHIP_LOC]), ms.get_photos(row)
    st.markdown(f"<p class='mori-card-meta' style='margin:4px 0 14px'>首頁　/　{esc(cat)}　/　"
                f"<span style='color:{INK}'>{esc(name)}</span></p>", unsafe_allow_html=True)

    left, right = st.columns([1.3, 1])
    with left:
        show_html_frame(gallery_html(photos), 560 if len(photos) > 1 else 475)
    with right:
        st.markdown(f"<p class='mori-eyebrow'>{esc(EN.get(cat, cat.upper()))}</p>", unsafe_allow_html=True)
        st.markdown(f"## {esc(name)}")
        st.caption(f"商品代號：{sku}")
        st.markdown(f"<p style='font-size:22px;letter-spacing:.04em;margin:4px 0 12px'>NT$ {ms.money(price)}</p>",
                    unsafe_allow_html=True)
        promos = [r for _, r in ms.active_promotions().iterrows() if r["適用類別"] in ("", "全部", cat)]
        if promos:
            st.markdown("".join(f"<span class='mori-chip'>🎉 {esc(r['方案名稱'])}｜{esc(ms.describe_promo(r))}</span>"
                                for r in promos), unsafe_allow_html=True)
        st.write("")
        st.write(f"現貨 **{avail}** 件" if avail > 0 else "🚫 目前已售完")
        in_cart = ss.cart.get(sku, 0)
        if in_cart:
            st.caption(f"購物車裡已有 {in_cart} 件")
        qty = st.number_input("數量", min_value=1, max_value=max(1, avail), value=1, key=f"pqty_{sku}")
        if st.button("加入購物車", key=f"padd_{sku}", disabled=(avail <= 0), type="primary", **ms.WIDE):
            if add_to_cart(sku, qty, avail, name):
                st.rerun()
        if st.button("直接購買", key=f"pbuy_{sku}", disabled=(avail <= 0), **ms.WIDE):
            if in_cart or add_to_cart(sku, qty, avail, name):
                go("cart")
        n_cart = sum(ss.cart.values())
        if n_cart and st.button(f"前往結帳（購物車 {n_cart} 件）", key="goto_cart", **ms.WIDE):
            go("cart")


# =====================================================================
# 頁面：首頁 / 商品列表
# =====================================================================
def render_hero():
    left, right = cols([1.25, 1])
    with left:
        if site["主視覺LOGO"]:
            st.markdown(f"<img src='{esc(site['主視覺LOGO'])}' alt='MORI' style='width:100%;max-width:560px;display:block'>",
                        unsafe_allow_html=True)
        else:
            st.markdown(
                f"<div style='font-family:Cormorant Garamond,serif;color:{LOGO_BROWN};font-size:clamp(72px,11vw,150px);"
                f"line-height:.95;letter-spacing:.08em;margin-top:28px'>MORI</div>"
                f"<div style='font-family:Cormorant Garamond,serif;color:{LOGO_BROWN};font-size:clamp(20px,2.6vw,34px);"
                f"letter-spacing:.16em;margin:6px 0 4px'>{esc(site['主標語'])}</div>", unsafe_allow_html=True)
        st.markdown(f"<p style='font-family:Noto Serif TC,serif;font-size:22px;line-height:1.7;letter-spacing:.1em;"
                    f"margin:18px 0 14px'>{esc(site['副標語'])}</p>", unsafe_allow_html=True)
        b1, b2, _ = st.columns([1, 1, 1.6])
        if b1.button("探索新品", key="hero_shop", type="primary", **ms.WIDE):
            go("shop", cat="全部", kw="", hero=False)
        if b2.button("品牌故事", key="hero_story", **ms.WIDE):
            go("story")
    with right:
        def circle(url, extra):
            if url:
                return (f"<img src='{esc(url)}' style='width:min(232px,42vw);height:min(232px,42vw);border-radius:50%;"
                        f"object-fit:cover;display:block;{extra}'>")
            return (f"<div style='width:min(232px,42vw);height:min(232px,42vw);border-radius:50%;background:{OAT};{extra}'></div>")
        st.markdown("<div style='display:flex;justify-content:center;align-items:center;padding:30px 0'>"
                    + circle(site["圓形照片1"], "position:relative;z-index:1")
                    + circle(site["圓形照片2"], f"margin-left:-30px;{'' if site['圓形照片2'] else 'background:' + SOFT}")
                    + "</div>", unsafe_allow_html=True)
    st.markdown(f"<div style='margin:36px 0 56px'><div style='height:3px;background:{LOGO_BROWN};margin-bottom:14px'></div>"
                f"<div style='height:3px;background:{LOGO_BROWN}'></div></div>", unsafe_allow_html=True)


def render_shop():
    if ss.hero and ss.cat == "全部" and not ss.kw:
        render_hero()

    if ss.kw:
        section_title("SEARCH", f"搜尋「{ss.kw}」")
    elif ss.cat == "全部":
        section_title("NEW ARRIVALS", "本季新品")
    else:
        section_title(EN.get(ss.cat, ss.cat.upper()), ss.cat)

    f_col1, f_col2, _ = st.columns([1, 1.5, 1.5])
    categories = list(dict.fromkeys(["全部"] + NAV_CATS + sorted(inv_df["類別"].unique().tolist())))
    if ss.cat not in categories:
        ss.cat = "全部"
    # 篩選欄位用自己的 key，再同步回 ss.cat / ss.kw（切換頁面時才不會遺失）
    ss["cat_sel"], ss["kw_box"] = ss.cat, ss.kw
    f_col1.selectbox("商品分類", categories, key="cat_sel",
                     on_change=lambda: ss.update(cat=ss["cat_sel"], hero=ss["cat_sel"] == "全部" and ss.hero))
    f_col2.text_input("搜尋商品名稱或代號", key="kw_box", on_change=lambda: ss.update(kw=ss["kw_box"].strip()))

    # 前台只顯示後台設定為「上架」的商品
    view_df = inv_df[inv_df["上架狀態"] == "上架"].copy()
    if ss.cat != "全部":
        view_df = view_df[view_df["類別"] == ss.cat]
    if ss.kw.strip():
        k = ss.kw.strip()
        view_df = view_df[view_df["商品名稱"].str.contains(k, case=False, regex=False)
                          | view_df["商品代號"].str.contains(k, case=False, regex=False)]

    if view_df.empty:
        note("目前此分類或搜尋條件下沒有商品。")
    rows = list(view_df.iterrows())
    per_row = 4   # 每列 4 張商品卡（購物車改放右上角，商品區放滿整個寬度）
    for start_i in range(0, len(rows), per_row):
        grid = st.columns(per_row)
        for col, (_, row) in zip(grid, rows[start_i:start_i + per_row]):
            sku, name, cat = row["商品代號"], row["商品名稱"], row["類別"]
            price, avail = float(row["售價"]), int(row[ms.FRONT_SHIP_LOC])
            with col, card_box():
                st.markdown(cover_html(ms.get_photos(row)), unsafe_allow_html=True)
                stock_txt = f"現貨 {avail} 件" if avail > 0 else "已售完"
                st.markdown(f"<p class='mori-card-name'>{esc(name)}</p>"
                            f"<span class='mori-card-meta'>{esc(cat)}｜{stock_txt}</span>"
                            f"<p class='mori-card-price'>NT$ {ms.money(price)}</p>", unsafe_allow_html=True)
                if st.button("查看商品", key=f"view_{sku}", **ms.WIDE):
                    open_product(sku)
                add_qty = st.number_input("數量", min_value=1, max_value=max(1, avail), value=1, key=f"qty_{sku}")
                if st.button("加入購物車", key=f"add_{sku}", disabled=(avail <= 0), type="primary", **ms.WIDE):
                    if add_to_cart(sku, add_qty, avail, name):
                        st.rerun()



# =====================================================================
# 頁面：會員（登入 / 註冊 / 會員中心）
# =====================================================================
def render_member():
    if not ss.member:
        section_title("MEMBER", "MORI 會員")
        _, mid, _ = st.columns([1, 2, 1])
        with mid:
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
        return

    mem = ss.member
    t1, t2 = cols([4, 1])
    with t1:
        section_title("MY ACCOUNT", f"{mem['姓名']} 的會員中心")
        st.caption(f"帳號：{mem['會員帳號']}｜等級：{mem['會員等級']}｜加入時間：{mem['註冊時間'][:10]}")
    with t2:
        if st.button("登出", **ms.WIDE):
            ss.member = None
            ss.coupon_code = ""
            go("shop")

    st.markdown("#### 我的訂單")
    orders = ms.read_table("orders")
    mine = orders[orders["會員帳號"] == mem["會員帳號"]].iloc[::-1]
    if mine.empty:
        st.caption("還沒有訂單喔，快去逛逛吧！")
    else:
        st.dataframe(mine[["訂單編號", "下單時間", "商品明細", "行銷折抵", "折扣碼折抵", "訂單金額", "物流方式", "訂單狀態"]],
                     hide_index=True, **ms.WIDE)

    a, b = st.columns(2)
    with a:
        st.markdown("#### 修改資料")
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
        st.markdown("#### 修改密碼")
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


# =====================================================================
# 頁面：購物車（右上角購物袋）
# =====================================================================
def render_cart_page():
    section_title("SHOPPING BAG", "購物車與結帳")
    _, mid, _ = st.columns([1, 3, 1])
    with mid:
        render_cart()
        if st.button("← 繼續購物", key="continue_shop"):
            go("shop")


# =====================================================================
# 頁面：品牌故事
# =====================================================================
def render_story():
    left, right = cols([1, 1.3])
    with left:
        if site["品牌故事照片"]:
            st.markdown(f"<img src='{esc(site['品牌故事照片'])}' style='width:100%;display:block'>", unsafe_allow_html=True)
        else:
            st.markdown(f"<div style='width:100%;aspect-ratio:4/5;background:{OAT}'></div>", unsafe_allow_html=True)
    with right:
        title = esc(site["品牌故事標題"]).replace("\n", "<br>")
        paras = "".join(f"<p style='font-size:16px;line-height:1.85;color:#4A3C33;text-align:justify;margin:0 0 18px'>{esc(p)}</p>"
                        for p in site["品牌故事內容"].split("\n\n") if p.strip())
        st.markdown(f"<p class='mori-eyebrow'>ABOUT MORI</p><h2 style='font-family:EB Garamond,serif !important;"
                    f"font-size:40px;line-height:1.2;color:{LOGO_BROWN};margin:6px 0 24px'>{title}</h2>{paras}",
                    unsafe_allow_html=True)
        if st.button("開始選購", key="story_shop", type="primary"):
            go("shop", cat="全部", kw="", hero=False)



# =====================================================================
# 頁面：聯絡我們 / 常見問題 / 保養說明 / 隱私權政策
# =====================================================================
def text_page(eyebrow, title, intro=""):
    _, mid, _ = st.columns([1, 3, 1])
    with mid:
        section_title(eyebrow, title)
        if intro:
            st.markdown(f"<p style='font-size:15px;line-height:1.9;color:#4A3C33'>{esc(intro)}</p>", unsafe_allow_html=True)
    return mid


def render_contact():
    with text_page("CONTACT", "聯絡我們", "有任何商品、訂單或售後問題，都歡迎與我們聯繫，我們會儘快回覆你。"):
        mail, ig, line = site["聯絡Email"], site["Instagram"], site["LINE"]
        rows = []
        if mail:
            rows.append(("Email", f"<a href='mailto:{esc(mail)}' style='color:{BROWN}'>{esc(mail)}</a>"))
        if ig.startswith("https://"):
            handle = ig.rstrip("/").split("/")[-1]
            rows.append(("Instagram", f"<a href='{esc(ig)}' target='_blank' rel='noopener' style='color:{BROWN}'>@{esc(handle)}</a>"))
        if line:
            rows.append(("LINE", f"<a href='{esc(line)}' target='_blank' rel='noopener' style='color:{BROWN}'>加入 LINE 好友</a>"
                         if line.startswith("https://") else esc(line)))
        st.markdown("".join(
            f"<div style='display:flex;gap:24px;padding:18px 0;border-bottom:1px solid rgba(101,82,71,.2)'>"
            f"<span style='width:110px;font-family:Cormorant Garamond,serif;font-size:18px;letter-spacing:.14em;color:{BROWN}'>{k}</span>"
            f"<span style='font-size:15px'>{v}</span></div>" for k, v in rows), unsafe_allow_html=True)
        st.write("")
        st.caption("詢問訂單時，請附上訂單編號，可以加快處理速度喔！")


def render_faq():
    with text_page("FAQ", "常見問題"):
        for q, a in FAQ:
            with st.expander(q):
                st.markdown(f"<p style='font-size:14px;line-height:1.9;color:#4A3C33;margin:0'>{esc(a)}</p>", unsafe_allow_html=True)
        st.caption("沒有找到你的問題嗎？歡迎到「聯絡我們」詢問。")


def render_care():
    with text_page("CARE", "保養說明", "好好照顧飾品，就能讓它陪你更久。以下是幾個簡單的日常習慣："):
        for t, body in CARE_TIPS:
            st.markdown(f"<p style='font-family:Noto Serif TC,serif;font-size:17px;margin:18px 0 4px'>{esc(t)}</p>"
                        f"<p style='font-size:14px;line-height:1.9;color:#4A3C33;margin:0'>{esc(body)}</p>", unsafe_allow_html=True)
        st.write("")
        st.markdown("<p class='mori-eyebrow' style='margin-top:28px'>BY MATERIAL</p>"
                    "<p class='mori-h2' style='font-size:22px'>依材質保養</p>", unsafe_allow_html=True)
        for t, body in CARE_BY_MATERIAL:
            with st.expander(t):
                st.markdown(f"<p style='font-size:14px;line-height:1.9;color:#4A3C33;margin:0'>{esc(body)}</p>", unsafe_allow_html=True)


def render_privacy():
    with text_page("PRIVACY", "隱私權政策",
                   "MORI 飾物所重視你的隱私。為了讓你安心使用本網站，以下說明我們如何蒐集、使用及保護你的個人資料。"):
        for t, body in PRIVACY:
            st.markdown(f"<p style='font-family:Noto Serif TC,serif;font-size:17px;margin:22px 0 6px'>{esc(t)}</p>"
                        f"<p style='font-size:14px;line-height:1.9;color:#4A3C33;margin:0'>{esc(body)}</p>", unsafe_allow_html=True)
        contact = f"若對本政策有任何疑問，請來信 {site['聯絡Email']}。" if site["聯絡Email"] else ""
        st.markdown(f"<p style='font-size:13px;color:{BROWN};margin-top:28px'>{esc(contact)}最後更新：{PRIVACY_UPDATED}</p>",
                    unsafe_allow_html=True)


# =====================================================================
# 電子報訂閱 + 頁尾
# =====================================================================
def render_newsletter():
    st.markdown("<div style='height:80px'></div>", unsafe_allow_html=True)
    st.markdown(f"<p class='mori-eyebrow' style='text-align:center'>NEWSLETTER</p>"
                f"<p class='mori-h2' style='text-align:center;font-size:26px'>第一時間收到新品消息</p>", unsafe_allow_html=True)
    _, mid, _ = st.columns([1, 2.2, 1])
    with mid:
        try:
            nl_form = st.form("newsletter_form", clear_on_submit=True, border=False)
        except TypeError:   # 舊版 Streamlit 沒有 border 參數
            nl_form = st.form("newsletter_form", clear_on_submit=True)
        with nl_form:
            n1, n2 = cols([4, 1.2])
            email = n1.text_input("Email", placeholder="your@email.com", label_visibility="collapsed")
            if n2.form_submit_button("訂閱", **ms.WIDE):
                ok, msg = ms.subscribe(email, member_id)
                (st.success if ok else st.error)(msg)


def render_footer():
    with keyed_container("footer"):
        f_logo, f_shop, f_about, f_help = st.columns([2.4, 1, 1, 1.2])   # 靠上對齊
        with f_logo:
            if site["頁尾LOGO"]:
                st.markdown(f"<img src='{esc(site['頁尾LOGO'])}' alt='MORI' style='width:220px;max-width:100%;display:block'>",
                            unsafe_allow_html=True)
            else:
                st.markdown(f"<div style='font-family:Cormorant Garamond,serif;font-size:46px;letter-spacing:.08em;"
                            f"color:{CREAM};line-height:1'>MORI</div><div style='font-family:Cormorant Garamond,serif;"
                            f"font-size:15px;letter-spacing:.16em;color:{CREAM};margin-top:6px'>{esc(site['主標語'])}</div>",
                            unsafe_allow_html=True)
            st.markdown(f"<p style='font-size:13px;color:{OAT};line-height:1.8;margin-top:14px'>以簡約細節，為日常增添恰到好處的精緻感。</p>",
                        unsafe_allow_html=True)
        links = {
            f_shop: ("SHOP", [("新品", "ft_new"), ("全部商品", "ft_all")]),
            f_about: ("ABOUT", [("品牌故事", "ft_story"), ("聯絡我們", "ft_contact")]),
            f_help: ("HELP", [("常見問題", "ft_faq"), ("保養說明", "ft_care"), ("隱私權政策", "ft_privacy")]),
        }
        clicked = None
        for col, (head, items) in links.items():
            with col:
                st.markdown(f"<p class='mori-ft-head'>{head}</p>", unsafe_allow_html=True)
                for label, key in items:
                    if st.button(label, key=key):
                        clicked = key
        st.markdown(f"<div style='border-top:1px solid rgba(232,220,203,.25);margin-top:28px;padding-top:16px;font-size:12px;"
                    f"color:{OAT};letter-spacing:.08em'>© MORI 飾物所</div>", unsafe_allow_html=True)
    if clicked in ("ft_new", "ft_all"):
        go("shop", cat="全部", kw="", hero=False)
    elif clicked:
        go({"ft_story": "story", "ft_contact": "contact", "ft_faq": "faq", "ft_care": "care", "ft_privacy": "privacy"}[clicked])


# =====================================================================
# 依目前頁面顯示內容
# =====================================================================
_qp_sku = st.query_params.get("sku", "")
if _qp_sku:
    render_product_page(str(_qp_sku))
elif ss.view == "cart":
    render_cart_page()
elif ss.view == "member":
    render_member()
elif ss.view == "story":
    render_story()
elif ss.view == "contact":
    render_contact()
elif ss.view == "faq":
    render_faq()
elif ss.view == "care":
    render_care()
elif ss.view == "privacy":
    render_privacy()
else:
    render_shop()

if ss.view not in ("cart", "member") and not _qp_sku:
    render_newsletter()
render_footer()
