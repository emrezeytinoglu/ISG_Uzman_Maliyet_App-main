import streamlit as st
import pandas as pd
from database import (
    tum_firmalari_getir,
    tum_uzmanlari_getir,
    tum_hekimleri_getir,
    toplam_fatura_isg_by_sgk,
    toplam_fatura_hekim_by_sgk,
    toplam_fatura_dsp_by_sgk,
)

st.set_page_config("Firma Detay", "📄", layout="wide")

firma_id = st.query_params.get("firma_id", None)

if not firma_id:
    st.error("❌ Firma ID belirtilmedi.")
    st.stop()

df = tum_firmalari_getir()
firma = df[df["firma_id"] == int(firma_id)]

if firma.empty:
    st.error("❌ Firma bulunamadı.")
    st.stop()

f = firma.iloc[0]

st.title(f"🏢 {f['firma_ad']}")

# Basit kart stili
st.markdown(
    """
    <style>
    .card { border:1px solid #e5e7eb; border-radius:12px; padding:16px; background:#fff; box-shadow:0 1px 2px rgba(0,0,0,0.04); margin-bottom:16px; }
    .card-title { font-weight:700; font-size:16px; margin:0 0 8px; color:#111827; }
    .kv { display:flex; justify-content:space-between; font-size:13px; margin:4px 0; color:#374151; }
    .badge { display:inline-block; font-size:12px; padding:2px 8px; border-radius:999px; margin-right:6px; }
    .badge.onay { background:#FEF3C7; color:#92400E; }
    .badge.atama { background:#E0F2FE; color:#075985; }
    .badge.ok { background:#DCFCE7; color:#166534; }
    .badge.no { background:#FEE2E2; color:#991B1B; }
    </style>
    """,
    unsafe_allow_html=True,
)
prev = f['bir_onceki_kisi_sayisi']
prev_disp = "-" if pd.isna(prev) else int(prev)
maxk = f['aylik_max_kisi_sayisi']
maxk_disp = "-" if pd.isna(maxk) else int(maxk)

col1, col2 = st.columns(2)

with col1:
    st.markdown(f"""
        <div class=\"card\">
            <div class=\"card-title\">Firma Bilgileri</div>
            <div class=\"kv\"><span>SGK Sicil No</span><strong>{f['sgK_sicil_no']}</strong></div>
            <div class=\"kv\"><span>Tehlike Sınıfı</span><strong>{f['tehlike_sinifi']}</strong></div>
            <div class=\"kv\"><span>Tehlike Sınıfı Değişti mi</span><strong>{'Evet' if f.get('tehlike_sinifi_degisti_mi', 0) else 'Hayır'}</strong></div>
            <div class=\"kv\"><span>Kişi Sayısı</span><strong>{int(f['kisi_sayisi'])}</strong></div>
            <div class=\"kv\"><span>Bir Önceki Kişi Sayısı</span><strong>{prev_disp}</strong></div>
            <div class=\"kv\"><span>Aylık Max Kişi Sayısı</span><strong>{maxk_disp}</strong></div>
            <div class=\"kv\"><span>Kişi Sayısı Değişti mi</span><strong>{'Evet' if f['kisi_sayisi_degisti_mi'] else 'Hayır'}</strong></div>
        </div>
    """, unsafe_allow_html=True)

with col1:
    st.markdown(f"""
        <div class=\"card\">
            <div class=\"card-title\">İletişim & Lokasyon</div>
            <div class=\"kv\"><span>Lokasyon</span><strong>{f.get('lokasyon','-') or '-'}</strong></div>
            <div class=\"kv\"><span>Yetkili Kişi</span><strong>{f.get('yetkili_ad','-') or '-'}</strong></div>
            <div class=\"kv\"><span>Yetkili Telefon</span><strong>{f.get('yetkili_tel','-') or '-'}</strong></div>
            <div class=\"kv\"><span>Yetkili Mail</span><strong>{f.get('yetkili_mail','-') or '-'}</strong></div>
            <div class=\"kv\"><span>Açık Adres</span><strong>{f.get('acik_adres','-') or '-'}</strong></div>
        </div>
    """, unsafe_allow_html=True)


# TC'den isim çözümleme haritaları (uzmanlar + hekimler)
uzman_df = tum_uzmanlari_getir()
hekim_df = tum_hekimleri_getir()
tc_to_name = {}
if not uzman_df.empty:
    for _, row in uzman_df.iterrows():
        if pd.notna(row.get('tc_kimlik')) and pd.notna(row.get('ad_soyad')):
            tc_to_name[str(row['tc_kimlik']).strip()] = str(row['ad_soyad']).strip()
if not hekim_df.empty:
    for _, row in hekim_df.iterrows():
        if pd.notna(row.get('tc_kimlik')) and pd.notna(row.get('ad_soyad')):
            tc_to_name[str(row['tc_kimlik']).strip()] = str(row['ad_soyad']).strip()

def resolve_tc_list(value):
    if pd.isna(value) or str(value).strip() == '':
        return "-"
    parts = [p.strip() for p in str(value).split(',') if p.strip()]
    names = []
    for tc in parts:
        name = tc_to_name.get(tc)
        if name:
            names.append(name)
        else:
            names.append(f"{tc} ⚠️ (kayıt yok)")
    return ", ".join(names) if names else "-"

with col1:
    onay_badge = '<span class="badge onay">Onay Bekliyor</span>' if f['sozlesme_onay_bekliyor_mu'] else '<span class="badge ok">Onaylı</span>'
    atama_badge = '<span class="badge atama">Atama Bekliyor</span>' if f['atama_bekliyor_mu'] else '<span class="badge ok">Atama Tamam</span>'
    st.markdown(f"""
        <div class=\"card\">
            <div class=\"card-title\">Sözleşme & Atama</div>
            <div class=\"kv\"><span>İGU Başlama</span><strong>{f.get('isg_hizmet_baslama','-')}</strong></div>
            <div class=\"kv\"><span>İGU Bitiş</span><strong>{f.get('isg_hizmet_bitis','-')}</strong></div>
            <div class=\"kv\"><span>İYH Başlama</span><strong>{f.get('hekim_hizmet_baslama','-')}</strong></div>
            <div class=\"kv\"><span>İYH Bitiş</span><strong>{f.get('hekim_hizmet_bitis','-')}</strong></div>
            <div class=\"kv\"><span>DSP Başlama</span><strong>{f.get('dsp_hizmet_baslama','-')}</strong></div>
            <div class=\"kv\"><span>DSP Bitiş</span><strong>{f.get('dsp_hizmet_bitis','-')}</strong></div>
            <div style=\"margin-top:8px;\">{onay_badge} {atama_badge}</div>
        </div>
    """, unsafe_allow_html=True)

# Fatura toplamlarını rapor tablolarından çek
sgk_no = str(f['sgK_sicil_no'])
try:
    toplam_isg = toplam_fatura_isg_by_sgk(sgk_no)
except Exception:
    toplam_isg = 0.0
try:
    toplam_hekim = toplam_fatura_hekim_by_sgk(sgk_no)
except Exception:
    toplam_hekim = 0.0
try:
    toplam_dsp = toplam_fatura_dsp_by_sgk(sgk_no)
except Exception:
    toplam_dsp = 0.0
try: 
    toplam_fatura = toplam_isg + toplam_hekim + toplam_dsp
except Exception:
    toplam_fatura = 0.0

with col2:
    st.markdown(f"""
        <div class=\"card\">
            <div class=\"card-title\">Atalı Personeller</div>
            <div class=\"kv\"><span>IGU(lar)</span><strong>{resolve_tc_list(f['atali_uzman_tc'])}</strong></div>
            <div class=\"kv\"><span>İYH(ler)</span><strong>{resolve_tc_list(f['atali_hekim_tc'])}</strong></div>
            <div class=\"kv\"><span>DSP(ler)</span><strong>{resolve_tc_list(f['atali_dsp_tc'])}</strong></div>
        </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown(f"""
        <div class=\"card\">
            <div class=\"card-title\">Fatura</div>
            <div class=\"kv\"><span>İGU</span><strong>{toplam_isg:.2f}</strong></div>
            <div class=\"kv\"><span>İYH</span><strong>{toplam_hekim:.2f}</strong></div>
            <div class=\"kv\"><span>DSP</span><strong>-</strong></div>
            <div class=\"kv\"><span>Toplam</span><strong>{toplam_fatura:.2f}</strong></div>

        </div>
    """, unsafe_allow_html=True)

# Kişi sayısı geçmişi kaldırıldı - firmalar tablosundaki mevcut veriler kullanılıyor

st.divider()