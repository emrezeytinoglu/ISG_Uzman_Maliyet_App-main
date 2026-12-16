import streamlit as st
import pandas as pd
import re
from database import *

st.set_page_config(
    page_title="İSG Uzmanları Listesi",
    page_icon="👥",
    layout="wide"
)

st.title("İSG Uzmanları Listesi")

# -----------------------
# Session state
# -----------------------
if "edit_mode" not in st.session_state:
    st.session_state.edit_mode = False
    st.session_state.edit_uzman_id = None

def enter_edit_mode(uzman_id):
    st.session_state.edit_mode = True
    st.session_state.edit_uzman_id = uzman_id

def exit_edit_mode():
    st.session_state.edit_mode = False
    st.session_state.edit_uzman_id = None

def digits(s: str) -> str:
    return "".join(re.findall(r"\d", str(s))) if pd.notna(s) else ""

# -----------------------
# Data
# -----------------------
df = tum_uzmanlari_getir()

# -----------------------
# Edit mode
# -----------------------
if st.session_state.edit_mode:
    uzman_id = st.session_state.edit_uzman_id
    uzman = df[df["id"] == uzman_id].iloc[0]

    st.subheader(f"Uzman Düzenle: {uzman['ad_soyad']}")

    with st.form(key=f"edit_form_{uzman_id}"):
        ad_soyad = st.text_input("Ad Soyad", value=uzman["ad_soyad"])
        tc_kimlik = st.text_input("TC Kimlik No", value=uzman["tc_kimlik"], max_chars=11)
        isg_sinifi = st.selectbox(
            "İSG Sınıfı",
            ["A Sınıfı", "B Sınıfı", "C Sınıfı"],
            index=["A Sınıfı", "B Sınıfı", "C Sınıfı"].index(uzman["isg_sinifi"])
        )
        maas = st.number_input("Maaş (TL)", value=float(uzman["maas"]), min_value=0.0, step=100.0)
        sigorta = st.number_input("Sigorta Maliyeti (TL)", value=float(uzman["sigorta"]), min_value=0.0, step=100.0)
        benzin_maliyeti = st.number_input("Benzin Maliyeti (TL)", value=float(uzman["benzin_maliyeti"]), min_value=0.0, step=100.0)

        maks_dakika = uzman["aylik_maksimum_dakika"]
        if pd.isna(maks_dakika):
            maks_dakika = 0
        aylik_maksimum_dakika = st.number_input(
            "Aylık Maksimum Dakika",
            value=int(maks_dakika),
            min_value=0,
            step=1
        )

        if st.form_submit_button("Değişiklikleri Kaydet", use_container_width=True):
            if len(tc_kimlik) != 11 or not tc_kimlik.isdigit():
                st.error("Geçerli bir TC Kimlik No girin (11 hane, sadece rakam).")
            else:
                uzman_guncelle(
                    uzman_id, ad_soyad, tc_kimlik, isg_sinifi,
                    maas, sigorta, benzin_maliyeti, aylik_maksimum_dakika
                )
                st.success("Uzman bilgileri kaydedildi!")
                exit_edit_mode()
                st.rerun()

# -----------------------
# List mode
# -----------------------
else:
    st.metric("Toplam Uzman Sayısı", len(df))

    col1, col2 = st.columns(2)
    with col1:
        isg_sinifi_filter = st.multiselect(
            "İş Güvenliği Sınıfına Göre Filtrele",
            options=df["isg_sinifi"].dropna().unique(),
            default=[]
        )
    with col2:
        arama = st.text_input("Uzman Ara (Ad Soyad veya TC Kimlik No)")

    filtered_df = df.copy()
    if isg_sinifi_filter:
        filtered_df = filtered_df[filtered_df["isg_sinifi"].isin(isg_sinifi_filter)]
    if arama:
        filtered_df = filtered_df[
            filtered_df["ad_soyad"].astype(str).str.contains(arama, case=False, na=False)
            | filtered_df["tc_kimlik"].astype(str).str.contains(arama, na=False)
        ]

    if filtered_df.empty:
        st.info("Gösterilecek uzman bulunamadı.")
    else:
        current_run_from_meta = get_meta("current_run_id")

        for _, row in filtered_df.iterrows():
            st.markdown("---")
            c1, c2, c3 = st.columns([4, 1, 1])

            with c1:
                st.markdown(f"**{row['ad_soyad']}** ({row['isg_sinifi']})")
                st.caption(f"TC: {row['tc_kimlik']} | Maks. Dakika: {row['aylik_maksimum_dakika'] or 'N/A'}")
                st.caption(f"Maaş: {row['maas']:,.2f} TL | Sigorta: {row['sigorta']:,.2f} TL | Benzin: {row['benzin_maliyeti']:,.2f} TL")

            with c2:
                if st.button("Düzenle", key=f"edit_{row['id']}", use_container_width=True):
                    enter_edit_mode(row["id"])
                    st.rerun()

            with c3:
                if st.button("Sil", key=f"delete_{row['id']}", use_container_width=True):
                    uzman_sil(row["id"])
                    st.success(f"{row['ad_soyad']} başarıyla silindi.")
                    st.rerun()

            # --- raporlar ---
            tc = digits(row["tc_kimlik"]).zfill(11)
            rapor_df = uzman_raporlarini_getir(tc)

            st.markdown("📋 **Kaydedilen Fatura Raporu**")

            if rapor_df is None or rapor_df.empty:
                st.info("Bu uzman için henüz fatura raporu bulunmuyor.")
                continue

            # run_id listesi
            run_ids = rapor_df["run_id"].dropna().unique().tolist()

            # varsa rapor_tarihi ile sırala, yoksa string sort fallback
            if "rapor_tarihi" in rapor_df.columns:
                run_order = (
                    rapor_df.groupby("run_id")["rapor_tarihi"]
                    .max()
                    .sort_values(ascending=False)
                )
                run_ids = run_order.index.tolist()
            else:
                run_ids = sorted(run_ids, reverse=True)

            # default index: meta'daki current_run_id varsa onu seç
            if current_run_from_meta and current_run_from_meta in run_ids:
                default_index = run_ids.index(current_run_from_meta)
            else:
                default_index = 0

            selected_run_id = st.selectbox(
                label="Fatura Raporu Run ID Filtrele",
                options=run_ids,
                index=default_index,
                key=f"run_filter_{row['id']}_{tc}"
            )

            # filtre
            rapor_df = rapor_df[rapor_df["run_id"] == selected_run_id].copy()
            st.info(f"🔍 Run ID: **{selected_run_id}** | Toplam {len(rapor_df)} kayıt")

                        # özet metrikler
            toplam_dk = int(rapor_df["dakika"].sum()) if "dakika" in rapor_df.columns else 0
            maks_dk = int(row.get("aylik_maksimum_dakika") or 0)
            acik_dk = maks_dk - toplam_dk

            toplam_fiyat = float(rapor_df["fiyat"].sum()) if "fiyat" in rapor_df.columns else 0.0
            toplam_maliyet = float(row["maas"] + row["sigorta"] + row["benzin_maliyeti"])
            net_kar = toplam_fiyat - toplam_maliyet

            # dakika başı maliyet
            dakika_basi_maliyet = (toplam_maliyet / maks_dk) if maks_dk > 0 else None

            # dakika/fiyat kolonları güvenli olsun
            rapor_df["dakika"] = pd.to_numeric(rapor_df.get("dakika"), errors="coerce").fillna(0)
            rapor_df["fiyat"]  = pd.to_numeric(rapor_df.get("fiyat"), errors="coerce").fillna(0)

            # ✅ satır bazlı kolonlar tabloya ekle
            if dakika_basi_maliyet is not None:
                rapor_df["Uzman DK Maliyeti"] = rapor_df["dakika"] * float(dakika_basi_maliyet)

                rapor_df["% Kar-Zarar"] = rapor_df.apply(
                    lambda r: round(
                        ((r["fiyat"] - r["Uzman DK Maliyeti"]) / r["Uzman DK Maliyeti"]) * 100,
                        1
                    ) if r["Uzman DK Maliyeti"] > 0 else None,
                    axis=1)
            else:
                rapor_df["Uzman DK Maliyeti"] = None
                rapor_df["% Kar-Zarar"] = None

            # ✅ tablo göster (kolonlar artık var)
            display_cols = [c for c in ["sirket", "sgk", "dakika", "fiyat", "tehlike_sinifi", "Uzman DK Maliyeti", "% Kar-Zarar"] if c in rapor_df.columns]
            st.dataframe(rapor_df[display_cols], use_container_width=True, hide_index=True)

            # aşağıdaki özetleri yazdır
            st.markdown(f"**Toplam Dakika:** {toplam_dk:,} dk")
            st.markdown(f"**Açıkta Kalan Dakika:** {acik_dk:,} dk")
            st.markdown(f"**Toplam Fatura:** {toplam_fiyat:,.2f} TL")
            st.markdown(f"**Toplam Maliyet:** {toplam_maliyet:,.2f} TL")

            if dakika_basi_maliyet is not None:
                st.markdown(f"⏱️ **Dakika Başı Maliyet:** {dakika_basi_maliyet:,.2f} TL / dk")
            else:
                st.markdown("⏱️ **Dakika Başı Maliyet:** Maksimum dakika tanımlı değil")
