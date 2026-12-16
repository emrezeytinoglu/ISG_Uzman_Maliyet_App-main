import streamlit as st
import pandas as pd
import re
from database import tum_hekimleri_getir, hekim_guncelle, hekim_sil, hekim_raporlarini_getir

st.set_page_config(
    page_title="İşyeri Hekimleri Listesi",
    page_icon="🩺",
    layout="wide"
)

st.title("🩺 İşyeri Hekimleri Listesi")

if "edit_mode" not in st.session_state:
    st.session_state.edit_mode = False
    st.session_state.edit_hekim_id = None

def digits(s: str) -> str:
    return "".join(re.findall(r"\d", str(s))) if pd.notna(s) else ""

def enter_edit_mode(hekim_id):
    st.session_state.edit_mode = True
    st.session_state.edit_hekim_id = hekim_id

def exit_edit_mode():
    st.session_state.edit_mode = False
    st.session_state.edit_hekim_id = None

# Hekimleri getir
df = tum_hekimleri_getir()

# -----------------------
# Edit mode
# -----------------------
if st.session_state.edit_mode:
    hekim_id = st.session_state.edit_hekim_id
    hekim = df[df["id"] == hekim_id].iloc[0]

    st.subheader(f"Hekim Düzenle: {hekim['ad_soyad']}")

    with st.form(key=f"edit_form_{hekim_id}"):
        ad_soyad = st.text_input("Ad Soyad", value=hekim["ad_soyad"])
        tc_kimlik = st.text_input("TC Kimlik No", value=hekim["tc_kimlik"], max_chars=11)
        maas = st.number_input("Maaş (TL)", value=float(hekim["maas"]), min_value=0.0, step=100.0)
        sigorta = st.number_input("Sigorta Maliyeti (TL)", value=float(hekim["sigorta"]), min_value=0.0, step=100.0)
        benzin_maliyeti = st.number_input("Benzin Maliyeti (TL)", value=float(hekim["benzin_maliyeti"]), min_value=0.0, step=100.0)

        maks_dakika = hekim["aylik_maksimum_dakika"] or 0
        aylik_maksimum_dakika = st.number_input("Aylık Maksimum Dakika", value=int(maks_dakika), min_value=0, step=1)

        if st.form_submit_button("Değişiklikleri Kaydet", use_container_width=True):
            if len(tc_kimlik) != 11 or not tc_kimlik.isdigit():
                st.error("Geçerli bir TC Kimlik No girin (11 hane, sadece rakam).")
            else:
                hekim_guncelle(hekim_id, ad_soyad, tc_kimlik, maas, sigorta, benzin_maliyeti, aylik_maksimum_dakika)
                st.success("Hekim bilgileri kaydedildi!")
                exit_edit_mode()
                st.rerun()

# -----------------------
# List mode
# -----------------------
else:
    st.metric("Toplam Hekim Sayısı", len(df))

    col1, col2 = st.columns(2)
    with col1:
        arama = st.text_input("Hekim Ara (Ad Soyad veya TC Kimlik No)")

    filtered_df = df.copy()
    if arama:
        filtered_df = filtered_df[
            filtered_df["ad_soyad"].astype(str).str.contains(arama, case=False, na=False)
            | filtered_df["tc_kimlik"].astype(str).str.contains(arama, na=False)
        ]

    if filtered_df.empty:
        st.info("Gösterilecek hekim bulunamadı.")
    else:
        for _, row in filtered_df.iterrows():
            st.markdown("---")

            c1, c2, c3 = st.columns([4, 1, 1])
            with c1:
                st.markdown(f"**{row['ad_soyad']}**")
                st.caption(f"TC: {row['tc_kimlik']} | Maks. Dakika: {row.get('aylik_maksimum_dakika') or 'N/A'}")
                st.caption(
                    f"Maaş: {row['maas']:,.2f} TL | Sigorta: {row['sigorta']:,.2f} TL | Benzin: {row['benzin_maliyeti']:,.2f} TL"
                )

            with c2:
                if st.button("Düzenle", key=f"edit_{row['id']}", use_container_width=True):
                    enter_edit_mode(row["id"])
                    st.rerun()

            with c3:
                if st.button("Sil", key=f"delete_{row['id']}", use_container_width=True):
                    hekim_sil(row["id"])
                    st.success(f"{row['ad_soyad']} başarıyla silindi.")
                    st.rerun()

            tc = digits(row["tc_kimlik"]).zfill(11)
            rapor_df = hekim_raporlarini_getir(tc)

            st.markdown("📋 **Kaydedilen Fatura Raporu**")

            # ✅ rapor yoksa güvenli çık
            if rapor_df is None or rapor_df.empty:
                st.info("Bu hekim için henüz fatura raporu bulunmuyor.")
                continue

            # ✅ Run ID filtreleme
            if "run_id" in rapor_df.columns:
                run_ids = rapor_df["run_id"].dropna().unique().tolist()
                run_ids = sorted(run_ids, reverse=True)

                if len(run_ids) > 0:
                    c_run1, c_run2 = st.columns([3, 1])
                    with c_run1:
                        selected_run_id = st.selectbox(
                            "Fatura Raporu Run ID Filtrele",
                            options=run_ids,
                            index=0,
                            key=f"run_filter_{row['id']}_{tc}"
                        )
                    with c_run2:
                        if st.button("🔄 Temizle", key=f"clear_{row['id']}_{tc}"):
                            st.rerun()

                    rapor_df = rapor_df[rapor_df["run_id"] == selected_run_id].copy()
                    st.info(f"🔍 Run ID: **{selected_run_id}** | Toplam {len(rapor_df)} kayıt")
            else:
                st.info("ℹ️ Bu raporda run_id kolonu yok, tüm kayıtlar gösteriliyor.")

            # ✅ numeric kolonlar
            rapor_df["dakika"] = pd.to_numeric(rapor_df.get("dakika"), errors="coerce").fillna(0)
            rapor_df["fiyat"]  = pd.to_numeric(rapor_df.get("fiyat"), errors="coerce").fillna(0)

            # ✅ özetler
            toplam_dk = int(rapor_df["dakika"].sum())
            maks_dk = int(row.get("aylik_maksimum_dakika") or 0)
            acik_dk = maks_dk - toplam_dk

            toplam_fiyat = float(rapor_df["fiyat"].sum())
            toplam_maliyet = float(row["maas"] + row["sigorta"] + row["benzin_maliyeti"])
            net_kar = toplam_fiyat - toplam_maliyet

            # ✅ dakika başı maliyet
            dakika_basi_maliyet = (toplam_maliyet / maks_dk) if maks_dk > 0 else None

            # ✅ satır bazlı kolonlar (Hekim DK Maliyeti + % Kar-Zarar)
            if dakika_basi_maliyet is not None:
                rapor_df["Hekim DK Maliyeti"] = rapor_df["dakika"] * float(dakika_basi_maliyet)
                rapor_df["% Kar-Zarar"] = rapor_df.apply(
                    lambda r: round(
                        ((r["fiyat"] - r["Hekim DK Maliyeti"]) / r["Hekim DK Maliyeti"]) * 100,
                        1
                    ) if r["Hekim DK Maliyeti"] > 0 else None,
                    axis=1
                )
            else:
                rapor_df["Hekim DK Maliyeti"] = None
                rapor_df["% Kar-Zarar"] = None

            # ✅ tablo
            display_cols = ["sirket", "sgk", "dakika", "fiyat", "Hekim DK Maliyeti", "% Kar-Zarar"]
            display_cols = [c for c in display_cols if c in rapor_df.columns]
            st.dataframe(rapor_df[display_cols], use_container_width=True, hide_index=True)

            # ✅ summary alanı
            st.markdown(f"**Toplam Dakika:** {toplam_dk:,} dk")
            st.markdown(f"**Açıkta Kalan Dakika:** {acik_dk:,} dk")
            st.markdown(f"**Toplam Fatura:** {toplam_fiyat:,.2f} TL")
            st.markdown(f"**Toplam Maliyet:** {toplam_maliyet:,.2f} TL")

            if dakika_basi_maliyet is not None:
                st.markdown(f"⏱️ **Dakika Başı Maliyet:** {dakika_basi_maliyet:,.2f} TL / dk")
            else:
                st.markdown("⏱️ **Dakika Başı Maliyet:** Maksimum dakika tanımlı değil")

            if net_kar >= 0:
                st.success(f"**Net Kar :** {net_kar:,.2f} TL")
            else:
                st.error(f"**Net Zarar :** {net_kar:,.2f} TL")
