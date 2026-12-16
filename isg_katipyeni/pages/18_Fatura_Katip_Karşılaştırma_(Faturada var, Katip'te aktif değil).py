import streamlit as st
import pandas as pd
from io import BytesIO
from database import (
    get_meta,
    atama_kontrol_runlar,
    atama_kontrol_eksikleri_getir,
    atama_kontrol_sil,init_db
)
init_db()

st.set_page_config("Fatura × İSG-Katip Atama Kontrolü", "🧪", layout="wide")
st.title("🧪 Faturada Var → İSG-Katip’te Aktif Yok (EKSİK)")

# 1) Geçmiş çalıştırmalar (run_id) listesi
runlar = atama_kontrol_runlar()
if runlar.empty:
    st.info("Henüz kayıtlı bir EKSİK yok. Önce yükleme sayfasında kontrolü çalıştırıp DB’ye kaydedin.")
    st.stop()

son_run = get_meta("atama_kontrol_son_run_id")
run_list = runlar["run_id"].tolist()
default_idx = run_list.index(son_run) if son_run in run_list else 0

left, right = st.columns([3, 1])
secilen_run = left.selectbox("Çalıştırma (run_id)", options=run_list, index=default_idx)

# Run silme (isteğe bağlı)
if right.button("Bu run'ı sil"):
    atama_kontrol_sil(secilen_run)
    st.success(f"{secilen_run} silindi.")
    st.rerun()

# 2) Eksikleri DB'den çek
df = atama_kontrol_eksikleri_getir(secilen_run)

# 3) Metrik
st.metric("EKSİK kayıt sayısı", len(df))

# 4) Filtreler
st.subheader("Detay")
c1, c2 = st.columns(2)
rol_filt = c1.multiselect("Rol filtresi", sorted(df["Rol"].unique().tolist()),
                          default=sorted(df["Rol"].unique().tolist()))
arama = c2.text_input("Firma / SGK ara")

goster = df[df["Rol"].isin(rol_filt)].copy()
if arama:
    q = arama.lower()
    goster = goster[
        goster.apply(lambda r: q in str(r["Firma"]).lower() or q in str(r["SGK"]), axis=1)
    ]

st.dataframe(goster, use_container_width=True)

# 5) (Opsiyonel) Rol bazlı eksik özet
if not df.empty:
    ozet = (df.groupby("Rol").size().reset_index(name="Adet").sort_values("Rol"))
    st.write("**Rol Bazlı Eksik Sayısı**")
    st.dataframe(ozet, use_container_width=True)

