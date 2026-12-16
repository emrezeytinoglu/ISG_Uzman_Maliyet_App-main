import streamlit as st
from database import tum_firmalari_getir, init_db, atama_kontrol_runlar, get_meta
from textwrap import dedent

init_db()

st.set_page_config("Kişi Sayısı Değişen Firmalar", "🔄", layout="wide")
st.title("🔄 Kişi Sayısı Değişen Firmalar")

# ── Liste + expander görünümü CSS
st.markdown("""
<style>
.stElementContainer { margin:4px 0 !important; }
.firma-list {
    border:1px solid #1f2937;
    border-radius:8px;
    overflow:hidden;
    background:#0b1220;
    margin:6px 0 16px 0;
}
div[data-testid="stExpander"]{
  border-bottom:1px solid #1f2937 !important;
  border-radius:0 !important;
  margin:0 !important;
  background:transparent !important;
}
div[data-testid="stExpander"]:last-child{
  border-bottom:none !important;
}
.streamlit-expanderHeader{
  padding:10px 14px !important;
  font-weight:600 !important;
  font-size:15px !important;
  color:#e5e7eb !important;
  display:flex; align-items:center;
  line-height:1.35;
  transition:background .12s ease;
}
.streamlit-expanderHeader:hover{ background:#111827 !important; }
.streamlit-expanderHeader::before{
  content:""; display:inline-block; width:4px; height:100%;
  background:#DC2626; margin-right:10px;
}
.firma-details{
  padding:10px 14px !important;
  background:#0f172a !important;
  border-top:1px solid #1f2937 !important;
}
.detail-row{ display:flex; justify-content:space-between; margin:6px 0; font-size:14px; }
.detail-label{ font-weight:600; color:#d1d5db; }
.detail-value{ color:#9ca3af; }
.badge { display:inline-block; font-size:12px; padding:2px 8px; border-radius:999px; margin-right:6px; }
.badge.onay { background:#FEF3C7; color:#92400E; }
.badge.degisim { background:#E9D5FF; color:#6B21A8; }
.badge.atama { background:#E0F2FE; color:#075985; }
</style>
""", unsafe_allow_html=True)

# ── Veri çek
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

# Filtre: kişi sayısı değişenler
df = df[df.get("kisi_sayisi_degisti_mi") == 1]
if df.empty:
    st.success("✅ Şu an kişi sayısı değişen firma yok.")
    st.stop()

# Alfabetik sırala
df = df.sort_values("firma_ad")

# Üst bilgiler
c1, c2 = st.columns([2,1])
with c2:
    st.metric("Değişen Firma", len(df))
query = c1.text_input("Ara (firma adı, SGK, tehlike)", placeholder="Örn: ABC, 12345678901, Çok tehlikeli")

if query:
    q = query.strip().lower()
    def match(row):
        return (
            (q in str(row.get("firma_ad","")).lower()) or
            (q in str(row.get("sgK_sicil_no","")).lower()) or
            (q in str(row.get("tehlike_sinifi","")).lower())
        )
    df = df[df.apply(match, axis=1)]
    if df.empty:
        st.warning("Aramanıza uygun firma bulunamadı.")
        st.stop()

st.markdown("---")
col1, col2 = st.columns([3,1])
with col1:
    st.markdown("**📋 Kişi Sayısı Değişen Firmalar Listesi**")
with col2:
    if st.button("❌ Tümünü Kapat"):
        st.session_state.clear()

st.markdown("---")

# ── Liste görünümü – expander yapısı
st.markdown('<div class="firma-list">', unsafe_allow_html=True)

for _, firma in df.iterrows():
    fid = int(firma["firma_id"])

    # kişi değişimi hesapla
    simdiki_kisi = firma.get("kisi_sayisi")
    onceki_raw = firma.get("bir_onceki_kisi_sayisi")
    try:
        onceki = int(onceki_raw) if onceki_raw is not None and str(onceki_raw).lower() != "nan" else None
    except Exception:
        onceki = None
    try:
        simdiki = int(simdiki_kisi)
    except Exception:
        simdiki = None
    degisim = None
    if simdiki is not None and onceki is not None:
        degisim = simdiki - onceki
    degisim_str = ("+" if degisim is not None and degisim > 0 else "") + (str(degisim) if degisim is not None else "-")
    onceki_str = str(onceki) if onceki is not None else "-"

    with st.expander(firma["firma_ad"], expanded=False):
        onay_html = '<span class="badge onay">Onay Bekliyor</span>' if firma.get("sozlesme_onay_bekliyor_mu") else ""
        atama_html = '<span class="badge atama">Atama Bekliyor</span>' if firma.get("atama_bekliyor_mu") else ""

        details_html = dedent(f"""
            <div class="firma-details">
                <div class="detail-row"><span class="detail-label">SGK Sicil No:</span><span class="detail-value">{firma['sgK_sicil_no']}</span></div>
                <div class="detail-row"><span class="detail-label">Tehlike Sınıfı:</span><span class="detail-value">{firma['tehlike_sinifi']}</span></div>
                <div class="detail-row"><span class="detail-label">Kişi Sayısı:</span>
                    <span class="detail-value">{simdiki if simdiki is not None else simdiki_kisi} (Önce: {onceki_str}, Δ {degisim_str})</span>
                </div>
                <div class="detail-row"><span class="detail-label">Durum:</span>
                    <span class="detail-value">{onay_html}<span class="badge degisim">Kişi Sayısı Değişti</span>{atama_html}</span>
                </div>
            </div>
        """)
        st.markdown(details_html, unsafe_allow_html=True)

        if st.button("🔍 Tam Detay Gör", key=f"detay_{fid}"):
            st.query_params = {"firma_id": str(fid)}
            st.switch_page("pages/11_Firma_Detay.py")

st.markdown("</div>", unsafe_allow_html=True)
