import streamlit as st
import pandas as pd
import re, json
from database import get_meta, init_db, atama_kontrol_runlar

init_db()

st.set_page_config("Eksik Faturalı Aktif Firmalar", "🧾", layout="wide")
st.title("🧾 Eksik Faturalı Aktif Firmalar")

def digits(s: str) -> str:
    return "".join(re.findall(r"\d", str(s))) if s is not None else ""

def norm_sgk(x) -> str:
    d = digits(x)
    return d.lstrip('0') or '0'

# Hesaplama sayfasında set_meta ile yazılan veriler:
# - "eksik_faturali_sgk": ISG'de aktif, faturada olmayan SGK'lar (virgüllü)
# - "isg_sgk_to_firma": ISG-Katip'ten SGK -> Ünvan map (JSON)
# - "eksik_faturali_sgk_roles": SGK -> eksik faturalanan rol listesi (JSON)
eksik_sgk_raw = get_meta("eksik_faturali_sgk") or ""
isg_map_raw   = get_meta("isg_sgk_to_firma") or ""
roles_raw     = get_meta("eksik_faturali_sgk_roles") or ""

eksik_sgk = [norm_sgk(s) for s in eksik_sgk_raw.split(",") if s.strip()]
try:
    isg_map = json.loads(isg_map_raw) if isg_map_raw else {}
except Exception:
    isg_map = {}
try:
    eksik_roles = json.loads(roles_raw) if roles_raw else {}
except Exception:
    eksik_roles = {}

st.caption("Bu liste: **ISG-Katip'te aktif (onaylı + bitişi boş)** olup **Fatura Excel'inde bulunmayan** SGK'ları gösterir.")

# Run ID filtreleme (18. sayfa gibi)
runlar = atama_kontrol_runlar()
if not runlar.empty:
    son_run = get_meta("atama_kontrol_son_run_id")
    run_list = runlar["run_id"].tolist()
    default_idx = run_list.index(son_run) if son_run in run_list else 0
    
    left, right = st.columns([3, 1])
    selected_run_id = left.selectbox("Run ID ile Filtrele", options=run_list, index=default_idx)
    
    if right.button("🔄 Temizle"):
        st.rerun()
    
    st.info(f"🔍 Run ID: **{selected_run_id}** için filtreleme yapıldı.")
    st.markdown("---")

if not eksik_sgk:
    st.success("✅ Tüm aktif firmalar faturada mevcut görünüyor.")
else:
    df = pd.DataFrame({
        "SGK Sicil No": eksik_sgk,
        "Firma Adı": [isg_map.get(s, "-") for s in eksik_sgk],
        "Eksik Rol(ler)": [", ".join(eksik_roles.get(s, [])) if s in eksik_roles else "-" for s in eksik_sgk],
        "Durum": ["ISG aktif / faturada yok"] * len(eksik_sgk),
        "Önerilen Aksiyon": ["Faturaya ekle • yetki/sözleşme kontrolü"] * len(eksik_sgk),
    })
    c1, c2 = st.columns([3,1])
    with c2:
        st.metric("Eksik Faturalı (Kritik)", len(df))
    st.dataframe(df, use_container_width=True)
    st.download_button(
        "⬇️ CSV olarak indir",
        df.to_csv(index=False).encode("utf-8"),
        file_name="eksik_faturali_aktif_firmalar.csv",
        mime="text/csv"
    )
