import streamlit as st
from database import *

st.set_page_config(
    page_title="İşyeri Hekimi Ekle",
    page_icon="🩺",
    layout="wide"
)

st.title("👨‍⚕️ İşyeri Hekimi Ekle")

with st.form("isyeri_hekimi_ekle_form"):
    ad_soyad = st.text_input("Ad Soyad")
    tc_kimlik = st.text_input("TC Kimlik No", max_chars=11)
    maas = st.number_input("Ortalama Net Maaş (TL)", min_value=0.0, step=1000.0)
    sigorta = st.number_input("Maaş Maliyeti (TL)", min_value=0.0, step=100.0)
    benzin_maliyeti = st.number_input("Benzin Maliyeti (TL)", min_value=0.0, step=100.0)
    #kira_maliyeti = st.number_input("Araç Kirası (TL)", min_value=0.0, step=100.0)
    #yol_yemek_maliyeti = st.number_input("Yol Yemek Maliyeti (TL)", min_value=0.0, step=100.0)
    aylik_maksimum_dakika = st.number_input("Aylık Maksimum Dakika", min_value=0, step=1)
    
    submitted = st.form_submit_button("Hekim Ekle")
    
    if submitted:
        if len(tc_kimlik) != 11:
            st.error("❌ TC Kimlik No 11 haneli olmalıdır!")
        elif not tc_kimlik.isdigit():
            st.error("❌ TC Kimlik No sadece rakamlardan oluşmalıdır!")
        elif hekim_ekle(ad_soyad, tc_kimlik, maas, sigorta, benzin_maliyeti, aylik_maksimum_dakika):
            st.success("✅ Hekim başarıyla eklendi!")
        else:
            st.error("❌ Bu TC Kimlik No zaten kayıtlı!")
