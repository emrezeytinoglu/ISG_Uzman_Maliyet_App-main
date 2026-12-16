import streamlit as st
from database import *

st.set_page_config(
    page_title="Diğer Sağlık Personeli Ekle",
    page_icon="🩺",
    layout="wide"
)

st.title("👨‍⚕️ Diğer Sağlık Personeli Ekle")

with st.form("dsp_ekle_form"):
    ad_soyad = st.text_input("Ad Soyad")
    tc_kimlik = st.text_input("TC Kimlik No", max_chars=11)
    maas = st.number_input("Maaş (TL)", min_value=0.0, step=1000.0)
    sigorta = st.number_input("Sigorta Maliyeti (TL)", min_value=0.0, step=100.0)
    benzin_maliyeti = st.number_input("Benzin Maliyeti (TL)", min_value=0.0, step=100.0)
    aylik_maksimum_dakika = st.number_input("Aylık Maksimum Dakika", min_value=0, step=1)
    
    submitted = st.form_submit_button("DSP Ekle")
    
    if submitted:
        if len(tc_kimlik) != 11:
            st.error("❌ TC Kimlik No 11 haneli olmalıdır!")
        elif not tc_kimlik.isdigit():
            st.error("❌ TC Kimlik No sadece rakamlardan oluşmalıdır!")
        elif dsp_ekle(ad_soyad, tc_kimlik, maas, sigorta, benzin_maliyeti, aylik_maksimum_dakika):
            st.success("✅ Hekim başarıyla eklendi!")
        else:
            st.error("❌ Bu TC Kimlik No zaten kayıtlı!")
