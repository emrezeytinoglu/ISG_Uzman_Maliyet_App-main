import streamlit as st
from database import tum_firmalari_getir

st.set_page_config("Firmalar", "🏢", layout="wide")
st.title("🏢 Firma Listesi")

firmalar_df = tum_firmalari_getir()

if firmalar_df.empty:
    st.info("📂 Henüz firma verisi bulunmamaktadır.")
    st.stop()

# Firma adına göre A-Z sırala
firmalar_df = firmalar_df.sort_values('firma_ad')

c1, c2 = st.columns([2, 1])
with c2:
    st.metric("Toplam Firma", len(firmalar_df))
query = c1.text_input("Ara (firma adı, SGK, tehlike)", placeholder="Örn: ABC, 12345678901, Çok tehlikeli")

if query:
    q = query.strip().lower()
    def match(row):
        return (
            (q in str(row.get('firma_ad', '')).lower()) or
            (q in str(row.get('sgK_sicil_no', '')).lower()) or
            (q in str(row.get('tehlike_sinifi', '')).lower())
        )
    firmalar_df = firmalar_df[firmalar_df.apply(match, axis=1)]
    if firmalar_df.empty:
        st.warning("Aramanıza uygun firma bulunamadı.")
        st.stop()

# Sabit kart yüksekliği için basit CSS
st.markdown(
    """
    <style>
    .firma-card { 
        border: 1px solid #ddd; 
        border-radius: 12px; 
        padding: 16px; 
        margin-bottom: 16px;
        box-shadow: 2px 2px 6px rgba(0,0,0,0.05);
        background: #fff;
        display: flex;
        flex-direction: column;
        height: 170px; /* sabit yükseklik */
    }
    .firma-title { 
        font-weight: 700; font-size: 16px; margin: 0 0 8px; 
        display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
    }
    .firma-meta { color: #6b7280; font-size: 13px; margin: 2px 0; }
    </style>
    """,
    unsafe_allow_html=True,
)

cols = st.columns(3)  # 3 sütunlu kart düzeni
for i, (_, firma) in enumerate(firmalar_df.iterrows()):
    with cols[i % 3]:
        with st.container():
            st.markdown(f"""
                <div class=\"firma-card\">
                    <div class=\"firma-title\">{firma['firma_ad']}</div>
                    <div class=\"firma-meta\">SGK: {firma['sgK_sicil_no']}</div>
                    <div class=\"firma-meta\">Tehlike: {firma['tehlike_sinifi']}</div>
                    <div class=\"firma-meta\">Kişi Sayısı: {firma['kisi_sayisi']}</div>
                </div>
            """, unsafe_allow_html=True)
            if st.button("Detay Gör", key=f"detay_{int(firma['firma_id'])}"):
                st.query_params = {"firma_id": str(int(firma['firma_id']))}
                st.switch_page("pages/11_Firma_Detay.py")
