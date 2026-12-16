import streamlit as st
from database import reset_all_except_personnel, reset_tables, reset_single_table, init_db

st.set_page_config(page_title="Veritabanı Yönetimi", layout="wide")
st.title("🗄️ Veritabanı Yönetimi")

st.warning("⚠️ Bu sayfadaki işlemler kalıcıdır ve geri alınamaz. Lütfen dikkatli kullanın!")

# Tab'lar oluştur
tab1, tab2, tab3 = st.tabs(["Seçici Temizleme", "Belirli Tablo Temizle", "Tüm Veri Sil"])

# TAB 1: Seçici Temizleme (Personel Korunacak)
with tab1:
    st.header("📋 Seçici Temizleme")
    st.info("""
    🔒 **Korunan Tablolar:**
    - uzmanlar
    - isyeri_hekimleri
    - diger_saglik_personelleri
    
    🗑️ **Temizlenecek Tablolar:**
    - uzman_kar_zarar_raporu
    - hekim_kar_zarar_raporu
    - dsp_kar_zarar_raporu
    - firmalar
    - invoice_katip_atama_kontrol
    - uygulama_durum
    - aylik_firma_durum
    - fatura_aylik_aday
    """)
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🔄 Seçici Temizleme Yap", key="selective", use_container_width=True):
            with st.spinner("Temizleniyor..."):
                result = reset_all_except_personnel()
                if result["success"]:
                    st.success(result["message"])
                else:
                    st.error(result["message"])

# TAB 2: Belirli Tablo Temizle
with tab2:
    st.header("🎯 Belirli Tablo Temizle")
    
    tables = [
        'uzmanlar',
        'isyeri_hekimleri',
        'diger_saglik_personelleri',
        'uzman_kar_zarar_raporu',
        'hekim_kar_zarar_raporu',
        'dsp_kar_zarar_raporu',
        'firmalar',
        'invoice_katip_atama_kontrol',
        'uygulama_durum',
        'aylik_firma_durum',
        'fatura_aylik_aday'
    ]
    
    selected_table = st.selectbox("Temizlenecek tabloyu seçin:", tables)
    
    if st.button("🗑️ Seçili Tabloyu Temizle", use_container_width=True):
        with st.spinner(f"'{selected_table}' tablosu temizleniyor..."):
            result = reset_single_table(selected_table)
            if result["success"]:
                st.success(result["message"])
            else:
                st.error(result["message"])

# TAB 3: Tüm Veri Sil (Çok Riskli!)
with tab3:
    st.header("🚨 TÜDM VERİLERİ SİL")
    st.error("⛔ **ÇOK RİSKLİ!** Bu işlem TÜM tabloları temizleyecektir!")
    
    col1, col2 = st.columns([1, 2])
    with col1:
        confirm = st.checkbox("Evet, tüm verileri silmek istiyorum")
    
    if confirm:
        confirm_text = st.text_input("Emin olduğunuzu göstermek için 'SİL' yazın:")
        if st.button("💥 Tüm Verileri Sil", use_container_width=True):
            if confirm_text.upper() == "SİL":
                with st.spinner("Tümü tablolar siliniyor..."):
                    result = reset_tables()
                    if result["success"]:
                        st.success(result["message"])
                    else:
                        st.error(result["message"])
            else:
                st.error("Doğrulama başarısız. Lütfen 'SİL' yazın.")
    else:
        st.info("Devam etmek için onay checkbox'ını işaretleyin.")

# Bilgi Paneli
st.divider()
st.subheader("ℹ️ Bilgi")
st.markdown("""
- **Seçici Temizleme**: Personel listelerini koruyarak diğer tüm verileri temizler
- **Belirli Tablo**: Tek bir tabloyu seçerek temizler
- **Tüm Veri Sil**: Veritabanının TÜN yapısını korur ama tüm verileri siler

Herhangi bir tabloda veri varsa, Veritabanı Yönetimi sayfasından kontrol edebilirsiniz.
""")
