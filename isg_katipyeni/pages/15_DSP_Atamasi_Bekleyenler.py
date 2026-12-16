import streamlit as st
from database import tum_firmalari_getir, init_db, atama_kontrol_runlar, get_meta
from textwrap import dedent
import pandas as pd

init_db()

st.set_page_config("DSP Ataması Bekleyenler", "🏥", layout="wide")
st.title("🏥 DSP Ataması Bekleyen Firmalar")

# ── Liste + expander görünümü için CSS
st.markdown("""
<style>
/* Global container aralıklarını sıkılaştır */
.stElementContainer { margin: 4px 0 !important; }

/* Liste kabı (sadece görsel çerçeve) */
.firma-list {
    border: 1px solid #1f2937;
    border-radius: 8px;
    overflow: hidden;
    background: #0b1220;
    padding: 0; margin: 6px 0 16px 0;
}

/* Expander'ı satır gibi göstermek */
div[data-testid="stExpander"]{
  border-bottom: 1px solid #1f2937 !important;
  border-radius: 0 !important;
  margin: 0 !important;
  background: transparent !important;
}
div[data-testid="stExpander"]:last-child{
  border-bottom: none !important;
}

/* Header = satır */
.streamlit-expanderHeader{
  padding: 10px 14px !important;
  font-weight: 600 !important;
  font-size: 15px !important;
  color: #e5e7eb !important;
  display: flex; align-items: center;
  line-height: 1.35;
  transition: background .12s ease;
  position: relative;
}
.streamlit-expanderHeader:hover{ background:#111827 !important; }

/* Sol renk şeridi */
.streamlit-expanderHeader::before{
  content:""; display:inline-block; width:4px; height:100%;
  background:#DC2626; margin-right:10px;
}

/* İç panel (açılan detay) */
.firma-details{
  padding: 10px 14px !important;
  background: #0f172a !important;
  border-top: 1px solid #1f2937 !important;
}
.detail-row{ display:flex; justify-content:space-between; margin:6px 0; font-size:14px; }
.detail-label{ font-weight:600; color:#d1d5db; }
.detail-value{ color:#9ca3af; }
</style>
""", unsafe_allow_html=True)

# Session state (gerekirse)
if 'selected_firma_id' not in st.session_state:
    st.session_state.selected_firma_id = None

df = tum_firmalari_getir()
if df.empty:
    st.info("📂 Henüz firma verisi bulunmamaktadır.")
    st.stop()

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
    
    # Filtreleme uygula - sadece seçili run_id'ye sahip olanları göster
    df = df[df['run_id'] == selected_run_id]
    st.info(f"🔍 Run ID: **{selected_run_id}** için filtreleme yapıldı. Toplam {len(df)} kayıt gösteriliyor.")

# Filtre
dsp_bekleyen = df[
    (df["tehlike_sinifi"].str.lower().str.contains("çok tehlikeli", na=False)) &
    (df["kisi_sayisi"] > 10)
].copy()

# Alfabetik
dsp_bekleyen = dsp_bekleyen.sort_values(by="firma_ad", ascending=True)

if dsp_bekleyen.empty:
    st.success("✅ Şu an DSP ataması bekleyen firma yok.")
    st.info("💡 DSP ataması gereken kriterler: Tehlike sınıfı 'Çok Tehlikeli' ve kişi sayısı 10'dan büyük")
    st.stop()

c1, c2, c3 = st.columns([2,1,1])
with c2:
    st.metric("DSP Ataması Bekleyen", len(dsp_bekleyen))
with c3:
    st.metric("Toplam Kişi Sayısı", f"{int(dsp_bekleyen['kisi_sayisi'].sum()):,}")

query = c1.text_input("Ara (firma adı, SGK, lokasyon)", placeholder="Örn: ABC, 12345678901, İstanbul")

if query:
    q = query.strip().lower()
    def match(row):
        return (
            (q in str(row.get('firma_ad', '')).lower()) or
            (q in str(row.get('sgK_sicil_no', '')).lower()) or
            (q in str(row.get('lokasyon', '')).lower())
        )
    dsp_bekleyen = dsp_bekleyen[dsp_bekleyen.apply(match, axis=1)]
    if dsp_bekleyen.empty:
        st.warning("Aramanıza uygun firma bulunamadı.")
        st.stop()

st.markdown("---")
col1, col2 = st.columns([3,1])
with col1:
    st.markdown("**📋 DSP Ataması Gereken Firmalar:**")
    st.markdown("- 🚨 **Tehlike Sınıfı**: Çok Tehlikeli")
    st.markdown("- 👥 **Kişi Sayısı**: 10'dan büyük")
with col2:
    if st.button("❌ Tümünü Kapat", help="Açık detayları kapat"):
        st.session_state.selected_firma_id = None
        st.query_params.clear()

st.markdown("---")

# ── LİSTE GÖRÜNÜMÜ: satır içinde expander
st.markdown('<div class="firma-list">', unsafe_allow_html=True)

for _, firma in dsp_bekleyen.iterrows():
    fid = int(firma["firma_id"])
    with st.expander(firma["firma_ad"], expanded=False):
        details_html = dedent(f"""
            <div class="firma-details">
                <div class="detail-row"><span class="detail-label">SGK Sicil No:</span><span class="detail-value">{firma['sgK_sicil_no']}</span></div>
                <div class="detail-row"><span class="detail-label">Tehlike Sınıfı:</span><span class="detail-value">{firma['tehlike_sinifi']}</span></div>
                <div class="detail-row"><span class="detail-label">Kişi Sayısı:</span><span class="detail-value">{firma['kisi_sayisi']}</span></div>
            </div>
        """)
        st.markdown(details_html, unsafe_allow_html=True)

        # Tam detay sayfasına geç
        if st.button("🔍 Tam Detay Gör", key=f"detay_{fid}"):
            st.query_params = {"firma_id": str(fid)}
            st.switch_page("pages/11_Firma_Detay.py")

st.markdown('</div>', unsafe_allow_html=True)

# İstatistikler
st.markdown("---")
col1, col2, col3, col4 = st.columns(4)
with col1:
    st.metric("Ortalama Kişi Sayısı", f"{dsp_bekleyen['kisi_sayisi'].mean():.1f}")
with col2:
    st.metric("En Yüksek Kişi Sayısı", int(dsp_bekleyen['kisi_sayisi'].max()))
with col3:
    st.metric("Farklı Lokasyon", int(dsp_bekleyen["lokasyon"].nunique()))
with col4:
    st.metric("Onay Bekleyen", int(dsp_bekleyen["sozlesme_onay_bekliyor_mu"].sum()))
