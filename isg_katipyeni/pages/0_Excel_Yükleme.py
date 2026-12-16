import streamlit as st, pandas as pd, re, unicodedata, openpyxl
import io
import sqlite3, os
from datetime import datetime
from database import atama_kontrol_kaydet_eksikler, set_meta

from database import (
    tum_uzmanlari_getir,
    tum_hekimleri_getir,
    uzman_rapor_kaydet,
    hekim_rapor_kaydet,
    uzman_rapor_tablosunu_temizle,
    hekim_rapor_tablosunu_temizle,
    tum_dspleri_getir,
    dsp_rapor_kaydet,
    dsp_rapor_tablosunu_temizle,
    firmalar_tablosunu_temizle,
    firma_kaydet,
    tum_firmalari_getir,
    get_meta,
    set_meta,
    faa_upsert_rol_set, faa_deactivate_absent, faa_mark_seen_in_katip, faa_get_active_sgk_for_role, faa_reactivate_absent, atama_kontrol_eksikleri_getir,
    aylik_firma_durum_init, aylik_firma_durum_mark_atama,
    faa_list_active
)
from database import DB_PATH
# -----------------------
# Yardımcı Fonksiyonlar
# -----------------------


def normalize_colname(s):
    txt = (unicodedata.normalize("NFKD", str(s))
        .encode("ascii", "ignore").decode()
        .strip().lower().replace('\u200b', '').replace('\xa0', ' '))
    # Birden fazla boşluğu teke indir (opsiyonel kolon eşleşmesi için)
    txt = re.sub(r"\s+", " ", txt)
    return txt

def digits(s: str) -> str:
    return "".join(re.findall(r"\d", str(s))) if pd.notna(s) else ""

def norm_sgk(x) -> str:
    """SGK sicil numarasını normalize et - baştaki sıfırları kaldır."""
    d = digits(x)
    return d.lstrip('0') or '0'

def _sanitize_for_run_id(name: str) -> str:
    """Create a short, DB-safe token from a filename (without extension)."""
    base = os.path.splitext(name)[0]
    base = re.sub(r"[^A-Za-z0-9]+", "_", base).strip("_")
    return base or "dosya"

def build_run_id(isg_file, fatura_file) -> str:
    names = []
    for f in (isg_file, fatura_file):
        fname = getattr(f, "name", None)
        if fname:
            names.append(_sanitize_for_run_id(fname))
    base = "__".join(names) if names else "upload"
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{base}__{ts}"


def money(s):
    if pd.isna(s) or str(s).strip() == "": return 0.0
    txt = str(s).replace("₺", "").replace("TL", "")
    txt = re.sub(r"[^\d,\.]", "", txt)
    if txt.count(",") == 1 and txt.count(".") == 0:
        txt = txt.replace(",", ".")
    elif txt.count(".") > 1:
        txt = txt.replace(".", "").replace(",", ".")
    try:
        return float(txt)
    except ValueError:
        return 0.0

def to_date_str(value):
    ts = pd.to_datetime(value, errors="coerce")
    if pd.isna(ts):
        return None
    return ts.date().isoformat()

def norm(s):
    return (unicodedata.normalize("NFKD", str(s))
        .encode("ascii", "ignore").decode()
        .upper().strip())

def get_single_column_series(df: pd.DataFrame, col_name: str) -> pd.Series:
    # Pandas returns a DataFrame if there are duplicate column names.
    # This function picks the first occurrence safely.
    if col_name not in df.columns:
        # Try soft match: any column that startswith the name (for minor header variations)
        candidates = [c for c in df.columns if str(c).startswith(col_name)]
        if candidates:
            col_name = candidates[0]
        else:
            raise KeyError(f"Beklenen kolon bulunamadı: {col_name}")
    col = df[col_name]
    if isinstance(col, pd.DataFrame):
        return col.iloc[:, 0]
    return col

def safe_int(value, default: int = 0) -> int:
    v = pd.to_numeric(value, errors="coerce")
    if pd.isna(v):
        return int(default)
    try:
        return int(v)
    except Exception:
        return int(default)

def is_blue(cell):
    try: return cell.fill.start_color.rgb.upper() == "FF4B85E8"
    except: return False

def is_red(cell):
    try: return cell.fill.start_color.rgb.upper() == "FFFF0000"
    except: return False

# -----------------------
# Streamlit Arayüz
# -----------------------
st.set_page_config("Excel Yükleme", "📈", layout="wide")
st.title("Excel Yükleme")

c1, c2 = st.columns(2)
isg_xls = c1.file_uploader("İSG-Katip Excel", ["xlsx", "xls"])
fatura_xls = c2.file_uploader("Fatura & Sicil Excel", ["xlsx", "xls"])
if not (isg_xls and fatura_xls): st.stop()



import io
import sqlite3, os
import pandas as pd
import streamlit as st



# -----------------------
# Excel Okuma
# -----------------------
isg = pd.read_excel(isg_xls)
isg.columns = [normalize_colname(c) for c in isg.columns]


ftr = pd.read_excel(fatura_xls)
ftr.columns = [normalize_colname(c) for c in ftr.columns]

# Kolonlar (normalize edilmiş beklentiler)
c_tc    = "gorevlendirilen kisi tc kimlik no"
c_sgk   = "hizmet alan isyeri sgk/detsis no"
c_dk    = "calsma suresi"
c_firm  = "hizmet alan isyeri unvan"
c_bit   = "sozlesme bitis tarihi"
c_sozlesme_adi = "sozlesme ad"

c_tehlike = "hizmet alan isyeri tehlike snf"
c_kisi    = "hizmet alan isyeri calsan says"
c_baslangic = "sozlesme baslangc tarihi"
c_statu   = "sozlesme statusu"
c_onay    = "sozlesme onay durumu"

f_firm  = "firma adi"
f_sgk   = "sgk sicil no"
f_isg   = "is guvenligi uzman"
f_hekim = "isyeri hekimi"
f_dsp   = "dsp"  # Excel'de "DSP" başlığı normalize edilince 'dsp' olur
f_odeme = "odeme"  # Ödeme kolonu (yıllık/aylık kontrolü için)
f_lokasyon = "lokasyon"
f_yetkili_ad = "yetkili kisi"
f_yetkili_tel = "yetkili kisi irtibat"
f_yetkili_mail = "yetkili mail adresi"
f_toplam = "toplam fiyat"



# Zorunlu kolon kontrolü
for col in [c_tc, c_sgk, c_dk, c_firm, c_bit, c_sozlesme_adi, c_tehlike, c_kisi, c_baslangic, c_statu, c_onay]:
    if col not in isg.columns:
        st.error(f"İSG dosyasında '{col}' kolonu eksik."); st.stop()

for col in [f_firm, f_sgk, f_isg, f_hekim, f_dsp]:
    if col not in ftr.columns:
        st.error(f"Fatura dosyasında '{col}' kolonu eksik."); st.stop()
optional_f_cols = [f_lokasyon, f_yetkili_ad, f_yetkili_tel, f_yetkili_mail]
missing_optional = [c for c in optional_f_cols if c not in ftr.columns]
if missing_optional:
    st.warning(f"Fatura dosyasında eksik opsiyonel kolonlar: {', '.join(missing_optional)}")

# -----------------------
# Temizlik
# -----------------------
isg[c_tc]    = isg[c_tc].apply(lambda x: digits(x)[:11])
isg[c_sgk]   = isg[c_sgk].apply(norm_sgk)
isg[c_dk]    = pd.to_numeric(isg[c_dk], errors="coerce").fillna(0)

# Sözleşme adı normalizasyonu (rol eşleştirme için)
ROL_ISG        = norm("OSGB İLE ÖZEL İŞYERİ ARASINDA İŞ GÜVENLİĞİ UZMANI HİZMET ALIMI SÖZLEŞMESİ")
ROL_ISG_KAMU   = norm("OSGB İLE KAMU İŞYERİ ARASINDA İŞ GÜVENLİĞİ UZMANI HİZMET ALIMI SÖZLEŞMESİ")
ROL_HEKIM      = norm("OSGB İLE ÖZEL İŞYERİ ARASINDA İŞYERİ HEKİMLİĞİ HİZMET ALIMI SÖZLEŞMESİ")
ROL_HEKIM_KAMU = norm("OSGB İLE KAMU İŞYERİ ARASINDA İŞYERİ HEKİMLİĞİ HİZMET ALIMI SÖZLEŞMESİ")
ROL_DSP        = norm("OSGB İLE ÖZEL İŞYERİ ARASINDA DİĞER SAĞLIK PERSONELİ HİZMETİ ALIMI SÖZLEŞMESİ")
ROL_DSP_KAMU   = norm("OSGB İLE KAMU İŞYERİ ARASINDA DİĞER SAĞLIK PERSONELİ HİZMETİ ALIMI SÖZLEŞMESİ")
ROL_TETKIK      = norm("OSGB İLE ÖZEL İŞYERİ ARASINDA SABİT TIBBİ TETKİK LABORATUVARI HİZMETİ ALIMI SÖZLEŞMESİ")
ROL_TETKIK_KAMU = norm("OSGB İLE KAMU İŞYERİ ARASINDA SABİT TIBBİ TETKİK LABORATUVARI HİZMETİ ALIMI SÖZLEŞMESİ")

# Roller: ÖZEL + KAMU
SET_ISG    = {ROL_ISG, ROL_ISG_KAMU}
SET_HEKIM  = {ROL_HEKIM, ROL_HEKIM_KAMU}
SET_DSP    = {ROL_DSP, ROL_DSP_KAMU}
SET_TETKIK = {ROL_TETKIK, ROL_TETKIK_KAMU}

isg["sozlesme_adi_norm"] = isg[c_sozlesme_adi].apply(norm)

ftr[f_sgk]   = ftr[f_sgk].apply(norm_sgk)
ftr[f_isg]   = get_single_column_series(ftr, f_isg).apply(money)
ftr[f_hekim] = get_single_column_series(ftr, f_hekim).apply(money)
ftr[f_dsp]   = get_single_column_series(ftr, f_dsp).apply(money)
ftr[f_toplam] = get_single_column_series(ftr, f_toplam).apply(money)
ftr["_sgk_norm"] = ftr[f_sgk].astype(str).map(norm_sgk)
ftr_lookup = ftr.drop_duplicates("_sgk_norm").set_index("_sgk_norm") if "_sgk_norm" in ftr.columns else pd.DataFrame()

# -----------------------
# Mavi Tespit (OpenPyXL) & Ödeme Kolonu
# -----------------------
wb = openpyxl.load_workbook(fatura_xls, data_only=True)
ws = wb.active
header = [normalize_colname(cell.value) for cell in next(ws.iter_rows(min_row=1, max_row=1))]
idx = header.index(f_firm) + 1  # firma adı hücresi

is_blue_list = []
for i, row in enumerate(ws.iter_rows(min_row=2, max_row=ws.max_row)):
    if i >= len(ftr):  # güvenlik
        break
    cell = row[idx-1]
    is_blue_list.append(is_blue(cell))

ftr['firma_mavi'] = is_blue_list

# Ödeme kolonunu kontrol et (yıllık kontrolü için)
if f_odeme in ftr.columns:
    # Değerleri normalize et
    odeme_degerleri = ftr[f_odeme].astype(str).str.lower().str.strip()
    
    # Çok esnek kontrol: "yil" veya "yıl" içeren her şey yıllık sayılır
    ftr['yillik_mi'] = odeme_degerleri.str.contains('yil', na=False, case=False, regex=False) | \
                       odeme_degerleri.str.contains('yıl', na=False, case=False, regex=False)
    
    # Debug: kaç tane yıllık var kontrol et
    yillik_sayisi = ftr['yillik_mi'].sum()
    st.info(f"✅ Ödeme kolonu bulundu: '{f_odeme}'. {yillik_sayisi} satır yıllık olarak işaretlendi.")
    
    # Debug: tüm benzersiz değerleri göster
    benzersiz_degerler = odeme_degerleri.unique()[:10]
    st.write(f"Ödeme kolonu benzersiz değerleri (ilk 10): {benzersiz_degerler.tolist()}")
    
    # Debug: yıllık olarak işaretlenen değerleri ve firmaları göster
    if yillik_sayisi > 0:
        ornek_yillik = odeme_degerleri[ftr['yillik_mi']].unique()[:5].tolist()
        st.write(f"Yıllık olarak işaretlenen değerler: {ornek_yillik}")
        
        # Yıllık olan satırların firma adlarını göster
        yillik_firmalar = ftr[ftr['yillik_mi']][f_firm].unique()[:30].tolist()
        st.write(f"🔍 Yıllık olarak işaretlenen FIRMALAR (ilk 20): {yillik_firmalar}")
        
        # Yıllık olan satırların ödeme ve firma değerlerini göster
        yillik_satirlar = ftr[ftr['yillik_mi']][[f_firm, f_odeme]].head(10)
        st.write("🔍 Yıllık olarak işaretlenen SATIRLAR (ilk 10):")
        st.dataframe(yillik_satirlar)
else:
    ftr['yillik_mi'] = False
    st.warning(f"⚠️ '{f_odeme}' kolonu bulunamadı. Mevcut kolonlar: {', '.join(ftr.columns.tolist()[:15])}... Yıllık kontrolü yapılamıyor, tüm fiyatlar olduğu gibi alınacak.")

# -----------------------
# Hesaplama Fonksiyonu
# -----------------------
def hesapla_ve_kaydet(aktif_df, tutar_kolonu, kaydet_fn, rol_etiket, getir, run_id, toplam_tutar_for_yillik):
    sgk_pay = {}
    sgk_set = set(aktif_df[c_sgk].dropna())
    odeme_ser = None
    if f_odeme in ftr.columns:
        odeme_ser = get_single_column_series(ftr, f_odeme)

    DEBUG_LIMIT = 50
    debug_count = 0

    i = 0
    while i < len(ftr):
        if ftr["firma_mavi"].iloc[i]:
            # Mavi blok: birden çok satırı tek faturada topla
            start = i
            while i < len(ftr) and ftr["firma_mavi"].iloc[i]:
                i += 1

            grup = ftr.iloc[start:i].copy()
            tutar_ser = pd.to_numeric(get_single_column_series(grup, tutar_kolonu), errors="coerce").fillna(0.0)
            yillik_mask = grup["yillik_mi"].astype(bool)

            duzeltilmis = tutar_ser.copy()
            if yillik_mask.any():
                duzeltilmis[yillik_mask] = duzeltilmis[yillik_mask] / 24.0  # Yıllık ise 24'e böl

            grup["duzeltilmis_tutar"] = duzeltilmis
            toplam = float(duzeltilmis.sum())

            aktif_sgk = [s for s in grup[f_sgk] if s in sgk_set]
            top_dk = aktif_df[aktif_df[c_sgk].isin(aktif_sgk)][c_dk].sum()
            dk_by_sgk = (
                aktif_df[aktif_df[c_sgk].isin(aktif_sgk)]
                .groupby(c_sgk)[c_dk].sum()
                .to_dict()
            )

            # ---- DEBUG (mavi blok) ----
            if debug_count < DEBUG_LIMIT and yillik_mask.any():
                try:
                    st.write("DEBUG(MAVI)", {
                        "rol": rol_etiket,
                        "blok_satir_araligi": f"{start}-{i-1}",
                        "toplam_duzeltilmis": toplam,
                        "aktif_sgk_sayisi": len(aktif_sgk),
                        "top_dk": float(top_dk),
                        "yillik_satir_sayisi": int(yillik_mask.sum()),
                        "odeme_ornek": grup[f_odeme].astype(str).head(5).tolist() if f_odeme in grup.columns else None,
                        "tutar_ornek_raw": tutar_ser.head(5).tolist(),
                        "tutar_ornek_duzeltilmis": duzeltilmis.head(5).tolist(),
                    })
                    debug_count += 1
                except Exception:
                    pass

            for sgk in aktif_sgk:
                pay = (toplam / len(aktif_sgk)) if top_dk == 0 else (toplam / top_dk) * dk_by_sgk.get(sgk, 0)
                sgk_pay[sgk] = sgk_pay.get(sgk, 0.0) + pay

        else:
    # Tek satır
            sgk = ftr[f_sgk].iloc[i]

            if sgk in sgk_set:
                raw = get_single_column_series(ftr.iloc[[i]], tutar_kolonu).iloc[0]
                t = pd.to_numeric(raw, errors="coerce")
                if pd.isna(t):
                    t = 0.0

                # ✅ yıllık mı? (mutlaka bool'a çevir)
                yillik = bool(ftr["yillik_mi"].iloc[i])

                # ✅ yıllıksa 24'e böl
                if yillik:
                    raw_total = get_single_column_series(ftr.iloc[[i]], toplam_tutar_for_yillik).iloc[0]
                    t = float(raw_total) / 24.0

                # ✅ odeme debug'u duplicate-safe seriden oku
                odeme_val = None
                if odeme_ser is not None:
                    try:
                        odeme_val = str(odeme_ser.iloc[i])
                    except Exception:
                        odeme_val = None

                # ---- DEBUG (tek satır) ----
                if debug_count < DEBUG_LIMIT and yillik:
                    try:
                        st.write("DEBUG(TEK)", {
                            "rol": rol_etiket,
                            "i": i,
                            "sgk": sgk,
                            "raw_cell": raw,
                            "raw_num": float(pd.to_numeric(raw, errors="coerce")) if pd.notna(pd.to_numeric(raw, errors="coerce")) else None,
                            "bolen": 24,
                            "t": float(t),
                            "odeme": odeme_val,
                            "firma_mavi": bool(ftr["firma_mavi"].iloc[i]) if "firma_mavi" in ftr.columns else None,
                            "yillik_mi": yillik,
                        })
                        debug_count += 1
                    except Exception:
                        pass

                sgk_pay[sgk] = sgk_pay.get(sgk, 0.0) + float(t)

            i += 1


    # Kişi bazlı kaydet
    uzman_df = getir()
    for _, u in uzman_df.iterrows():
        tc = digits(u["tc_kimlik"])
        ad = u["ad_soyad"]
        sub = aktif_df[aktif_df[c_tc] == tc]
        if sub.empty:
            continue

        for _, r in sub.iterrows():
            firma = str(r[c_firm]).title()
            sgk   = r[c_sgk]
            tehlike = r[c_tehlike] if c_tehlike in sub.columns else None
            dk    = int(r[c_dk])
            fiyat = round(sgk_pay.get(sgk, 0.0), 2)
            if rol_etiket == "ISG":
                kaydet_fn(tc, ad, firma, sgk, tehlike, dk, fiyat, run_id)
            else:
                kaydet_fn(tc, ad, firma, sgk, dk, fiyat, run_id)


# -----------------------
# Temizle + Hesapla + (Firmalar)
# -----------------------
# Önce mevcut firmaları oku (bir_onceki_kisi_sayisi vb. için) — eğer aşağıda kullanıyorsan
prev_firmalar_df = tum_firmalari_getir()
captured_at = datetime.today().isoformat()

# Rapor tablolarını temizle
uzman_rapor_tablosunu_temizle()
hekim_rapor_tablosunu_temizle()
dsp_rapor_tablosunu_temizle()

# Firmalar tablosunu temizleme işlemini firma kaydetme işleminden hemen önce yapacağız



# Aktif sözleşmeler (onaylanmış, bitmemiş ve sözleşme adına göre)
onayli_mask = isg[c_onay].str.lower().str.contains("sözleşme onaylandı", na=False)
aktif_isg   = isg[(onayli_mask) & (isg[c_bit].isna()) & (isg["sozlesme_adi_norm"].isin(SET_ISG))].copy()
aktif_hekim = isg[(onayli_mask) & (isg[c_bit].isna()) & (isg["sozlesme_adi_norm"].isin(SET_HEKIM))].copy()
aktif_dsp   = isg[(onayli_mask) & (isg[c_bit].isna()) & (isg["sozlesme_adi_norm"].isin(SET_DSP))].copy()
aktif_tetkik = isg[(onayli_mask) & (isg[c_bit].isna()) & (isg["sozlesme_adi_norm"].isin(SET_TETKIK))].copy()
aktif_tetkik_sgk = set(aktif_tetkik[c_sgk].astype(str).apply(norm_sgk))

# İSG-Katip'e göre aktif ve son 1 ayda biten sözleşmeleri yazdır (yalnızca 3 rol)
try:
    isg_bit_ts = pd.to_datetime(isg[c_bit], errors="coerce")
    relevant_titles = SET_ISG | SET_HEKIM | SET_DSP
    mask_roles = isg["sozlesme_adi_norm"].isin(relevant_titles)
    onayli_mask = isg[c_onay].str.lower().str.contains("sözleşme onaylandı", na=False)
    mask_aktif = isg_bit_ts.isna() & mask_roles & onayli_mask
    mask_son_ay = isg_bit_ts.notna() & (isg_bit_ts >= (pd.Timestamp.today().normalize() - pd.DateOffset(months=1))) & mask_roles & onayli_mask

    def build_unique(df):
        if df.empty:
            return pd.DataFrame(columns=["sgk_sicil_no", "firma_ad", "tehlike_sinifi", "kisi_sayisi", "sozlesme_adi"])
        tmp = df.assign(
            sgk_sicil_no=df[c_sgk].astype(str).apply(norm_sgk),
            firma_ad=df[c_firm].astype(str).str.title(),
            tehlike_sinifi=df[c_tehlike] if c_tehlike in df.columns else None,
            kisi_sayisi=pd.to_numeric(df[c_kisi], errors="coerce").fillna(0).astype(int),
            sozlesme_adi=df[c_sozlesme_adi].astype(str)
        )[["sgk_sicil_no", "firma_ad", "tehlike_sinifi", "kisi_sayisi", "sozlesme_adi"]]
        return tmp.drop_duplicates("sgk_sicil_no")

    aktif_list = build_unique(isg[mask_aktif].copy())
    son_ay_list = build_unique(isg[mask_son_ay].copy())

except Exception as e:
    st.warning(f"İSG aktif/son ay listeleri oluşturulurken sorun oluştu: {e}")

########################################################
# ---- Güvenli: rol kolonlarını tekilleştir + sayısallaştır ----
isg_amount   = get_single_column_series(ftr, f_isg).apply(money)
hekim_amount = get_single_column_series(ftr, f_hekim).apply(money)
dsp_amount   = get_single_column_series(ftr, f_dsp).apply(money)

role_to_amount_series = {
    "İş Güvenliği": isg_amount,
    "İşyeri Hekimi": hekim_amount,
    "DSP": dsp_amount,
}

# ---- Rol -> aktif SGK setleri ----
role_to_active_sgk = {
    "İş Güvenliği": set(aktif_isg[c_sgk].astype(str).map(norm_sgk)),
    "İşyeri Hekimi": set(aktif_hekim[c_sgk].astype(str).map(norm_sgk)),
    "DSP":           set(aktif_dsp[c_sgk].astype(str).map(norm_sgk)),
}

# ---- YALNIZ eksikleri çıkar ----
eksik_kayitlar = []
for i, row in ftr.iterrows():
    sgk = norm_sgk(row[f_sgk])
    if not sgk:
        continue
    for rol, ser in role_to_amount_series.items():
        # iloc kullan: Series/Value ambiguity yok
        tutar = float(ser.iloc[i] or 0.0)
        if tutar <= 0:
            continue
        if sgk not in role_to_active_sgk[rol]:  # faturada var, Katip'te aktif YOK
            eksik_kayitlar.append({
                "Firma": str(row[f_firm]).title() if pd.notna(row[f_firm]) else "",
                "SGK": sgk,
                "Rol": rol,
                "FaturaTutar": round(tutar, 2),
                "EslesenSozlesmeAdi": ""  # şu anlık boş, istersen lookup koyarız
            })

# ---- Tekilleştir (aynı Firma/SGK/Rol varsa büyük tutarı bırak) ----
if eksik_kayitlar:
    eksik_df = pd.DataFrame(eksik_kayitlar)
    eksik_df = (eksik_df
                .sort_values(["Firma","SGK","Rol","FaturaTutar"],
                             ascending=[True,True,True,False])
                .drop_duplicates(subset=["Firma","SGK","Rol"], keep="first")
                .reset_index(drop=True))
else:
    eksik_df = pd.DataFrame(columns=["Firma","SGK","Rol","FaturaTutar","EslesenSozlesmeAdi"])

# ---- DB'ye yaz + son run id'yi meta'ya koy ----
from datetime import datetime
run_id = build_run_id(isg_xls, fatura_xls)

adet = atama_kontrol_kaydet_eksikler(eksik_df, run_id)
set_meta("atama_kontrol_son_run_id", run_id)

# Run ID'yi meta'ya kaydet
set_meta("current_run_id", run_id)
st.info(f"🔄 Bu işlem için Run ID: **{run_id}**")

# Bu run_id'yi global olarak kullanmak için
global current_run_id
current_run_id = run_id
st.info(f"🔍 DEBUG: current_run_id tanımlandı: {current_run_id}")

if adet == 0:
    st.success("Tebrikler! Eksik atama bulunamadı ✅")
else:
    st.warning(f"{adet} adet eksik kayıt tespit edildi ve rapor sayfasına kaydedildi. Run ID: {run_id}")

########################################################
# İki tarafta da (Fatura ve İSG-Katip) aktif olan firmaları göster
# ── AKTİF İSG sözleşmesi olan firmalar faturada var mı?  (Kritik kontrol)
# ── AKTİF (onaylı + bitişi boş) TÜM ROLLER faturada listelenmiş mi? (VAR/YOK kontrol)
import json
eksik_faturalanan_sgk = []
eksik_rol_by_sgk = {}
sgk_to_firma = {}

try:
    

    # 1) İSG tarafı: aktif (onaylı + bitiş tarihi boş) ve rol {ISG, HEKİM, DSP, TETKİK}
    aktif_mask = (pd.to_datetime(isg[c_bit], errors="coerce").isna()) & \
                 (isg[c_onay].str.contains("sözleşme onaylandı", case=False, na=False))
    aktif_roles = isg["sozlesme_adi_norm"].isin(SET_ISG | SET_HEKIM | SET_DSP | SET_TETKIK)
    sgk_isg_aktif = set(
        isg.loc[aktif_mask & aktif_roles, c_sgk]
           .astype(str).map(norm_sgk)
    )
    sgk_isg_aktif.discard("")  # boşları çıkar

    # 2) Fatura tarafı: SGK sütununda görünen TÜM SGK'lar (tutar > 0 şartı YOK)
    sgk_ftr_list = set(
        ftr[f_sgk].astype(str).map(norm_sgk)
    )
    sgk_ftr_list.discard("")

    # Rol bazında fatura kontrolü (tutar > 0 ise faturada var kabul edilir)
    ftr_role_sets = {
        "ISG": set(ftr.loc[ftr[f_isg] > 0, f_sgk].astype(str).map(norm_sgk)),
        "HEKIM": set(ftr.loc[ftr[f_hekim] > 0, f_sgk].astype(str).map(norm_sgk)),
        "DSP": set(ftr.loc[ftr[f_dsp] > 0, f_sgk].astype(str).map(norm_sgk)),
    }
    # Tıbbi tetkik için faturada ayrı kolon yok; eksik listesine eklemiyoruz (ileride eklenirse kontrol eklenebilir)

    # 3) FARK: İSG'de aktif olup fatura listesinde bulunmayan SGK'lar
    eksik_faturalanan_sgk = sorted(s for s in sgk_isg_aktif if s not in sgk_ftr_list)

    # Rol bazında eksik faturalama
    eksik_rol_by_sgk = {}
    role_map = {
        "ISG": role_to_active_sgk.get("İş Güvenliği", set()),
        "HEKIM": role_to_active_sgk.get("İşyeri Hekimi", set()),
        "DSP": role_to_active_sgk.get("DSP", set()),
    }
    for rol, aktif_set in role_map.items():
        faturada_var_set = ftr_role_sets.get(rol, set())
        for sgk in aktif_set:
            if sgk not in faturada_var_set:
                eksik_rol_by_sgk.setdefault(sgk, []).append(rol)

    # 4) İsim eşlemesi (İSG-Katip’ten): SGK -> Ünvan
    sgk_to_firma = (
        isg.assign(_sgk=isg[c_sgk].astype(str).map(norm_sgk))
           .dropna(subset=[c_firm])[["_sgk", c_firm]]
           .drop_duplicates("_sgk")
           .set_index("_sgk")[c_firm]
           .to_dict()
    )

    # 5) ÖZET METRİKLER
    c1, c2, c3 = st.columns(3)
    c1.metric("İSG'de Aktif Firma", len(sgk_isg_aktif))
    c2.metric("Fatura Listesinde Bulunan", len(sgk_isg_aktif & sgk_ftr_list))
    c3.metric("Eksik Faturalı (Kritik)", len(eksik_faturalanan_sgk))

except Exception as e:
    st.warning(f"İSG aktif ↔ Fatura listesi karşılaştırmasında hata: {e}")

try:
    set_meta("eksik_faturali_sgk", ",".join(eksik_faturalanan_sgk))
    set_meta("isg_sgk_to_firma", json.dumps(sgk_to_firma, ensure_ascii=False))
    set_meta("eksik_faturali_sgk_roles", json.dumps(eksik_rol_by_sgk))
except Exception as e:
    st.warning(f"Meta yazılamadı: {e}")

# ------------------------------------------------------------------
# Fatura aday havuzu (ay bazlı) güncelle
# ------------------------------------------------------------------
yil_ay = pd.Timestamp.today().strftime("%Y-%m")
# Rol bazlı fatura SGK setleri (tutar > 0)
def role_sgk_set(col_name: str) -> set:
    try:
        ser = get_single_column_series(ftr, col_name)
        ser = pd.to_numeric(ser, errors="coerce").fillna(0)
        return set(ftr.loc[ser > 0, f_sgk].astype(str).map(norm_sgk))
    except Exception:
        return set()

ftr_role_sets = {
    "ISG": role_sgk_set(f_isg),
    "HEKIM": role_sgk_set(f_hekim),
    "DSP": role_sgk_set(f_dsp),
}
for rol, sgkset in ftr_role_sets.items():
    faa_upsert_rol_set(sgkset, rol, yil_ay, current_run_id, aciklama="Fatura listesinde")

# ── YENİ SİSTEM: Aylık firma durumunu başlat ──
# Bu ay için daha önce başlatılmamışsa başlat
from database import aylik_firma_durum_get_kesilmeyecekler
existing_records = aylik_firma_durum_get_kesilmeyecekler(yil_ay)
if existing_records.empty or len(existing_records) == 0:
    # Aylık firma durumunu başlat (firma adları otomatik çekilecek)
    aylik_firma_durum_init(yil_ay, ftr_role_sets)
    st.success(f"✅ Aylık firma durumu başlatıldı: {sum(len(s) for s in ftr_role_sets.values())} firma")
else:
    st.info(f"ℹ️ Aylık firma durumu zaten başlatılmış: {len(existing_records)} kayıt")

# Katip’te aktif SGK setlerini rol bazında işaretle ve havuzdan düş
role_map = {
    "ISG": role_to_active_sgk.get("İş Güvenliği", set()),
    "HEKIM": role_to_active_sgk.get("İşyeri Hekimi", set()),
    "DSP": role_to_active_sgk.get("DSP", set()),
}
# ── YENİ SİSTEM: Atama görülen firmaları işaretle ──
for rol, sgkset in role_map.items():
    if sgkset:
        marked = aylik_firma_durum_mark_atama(sgkset, rol, yil_ay)
        if marked > 0:
            st.info(f"✅ {rol}: {marked} firma ataması işaretlendi")

# ── ESKİ SİSTEM: Uyumluluk için ──
for rol, sgkset in role_map.items():
    # Önceki aktif set ile yeni aktif set'i karşılaştır
    # Artık aktif olmayan firmaları tekrar aktif hale getir
    prev_active = faa_get_active_sgk_for_role(rol, yil_ay)  # Önceki aktifler
    absent_from_katip = prev_active - sgkset  # Artık katipte görünmeyenler
    if absent_from_katip:
        faa_reactivate_absent(absent_from_katip, rol, yil_ay)

    # Yeni aktif olanları pasif yap
    if sgkset:
        faa_mark_seen_in_katip(sgkset, rol, yil_ay)



# Hesapla & kaydet
hesapla_ve_kaydet(aktif_isg,   f_isg,   uzman_rapor_kaydet, "ISG",   tum_uzmanlari_getir, current_run_id, f_toplam)
hesapla_ve_kaydet(aktif_hekim, f_hekim, hekim_rapor_kaydet, "HEKIM", tum_hekimleri_getir, current_run_id, f_toplam)
hesapla_ve_kaydet(aktif_dsp,   f_dsp,   dsp_rapor_kaydet,   "DSP",   tum_dspleri_getir, current_run_id, f_toplam)




# Mevcut firmalar ve meta bilgisi
mevcut_df = prev_firmalar_df
son_ay = (get_meta("aylik_max_kisi_sayisi_yil_ay") or "")
bugun_ay = pd.Timestamp.today().strftime("%Y-%m")
ay_reset = (son_ay != bugun_ay)
if ay_reset:
    set_meta("aylik_max_kisi_sayisi_yil_ay", bugun_ay)

threshold = pd.Timestamp.today().normalize() - pd.DateOffset(months=1)

# Firmalar tablosunu temizleme - önceki run_id'leri koruyoruz
# Sadece yeni run_id ile kaydedilecek

for sgk_no, grup_all in isg.groupby(c_sgk):
    # Yalnızca 3 rol başlığına sahip kayıtları değerlendir
    relevant_titles = SET_ISG | SET_HEKIM | SET_DSP
    grup = grup_all[grup_all["sozlesme_adi_norm"].isin(relevant_titles)].copy()
    if grup.empty:
        continue
    bit_ts = pd.to_datetime(grup[c_bit], errors="coerce")
    onayli_mask = grup[c_onay].str.lower().str.contains("sözleşme onaylandı", na=False)
    aktif_grup = grup[(bit_ts.isna()) & onayli_mask].copy()
    son_bir_ay = grup[bit_ts.notna() & (bit_ts >= threshold) & onayli_mask].copy()

    if not aktif_grup.empty:
        kaynak = aktif_grup
        bitis_son_bir_ay_mi = False
    elif not son_bir_ay.empty:
        kaynak = son_bir_ay
        bitis_son_bir_ay_mi = True
    else:
        continue

    sgk_no = norm_sgk(sgk_no)
    tehlike_sinifi = kaynak[c_tehlike].iloc[0] if c_tehlike in kaynak.columns else None
    kisi_sayisi = safe_int(kaynak[c_kisi].iloc[0], default=0)

    # 1) bir_onceki_kisi_sayisi: mevcut tablodaki kisi_sayisi
    mevcut = mevcut_df[mevcut_df["sgK_sicil_no"] == sgk_no]
    bir_onceki_kisi_sayisi = int(mevcut["kisi_sayisi"].iloc[0]) if not mevcut.empty and pd.notna(mevcut["kisi_sayisi"].iloc[0]) else None

    # 2) kisi_sayisi_degisti_mi: önceki ile yeni farklı mı
    kisi_sayisi_degisti_mi = 1 if (bir_onceki_kisi_sayisi is not None and bir_onceki_kisi_sayisi != kisi_sayisi) else 0

    # 2b) tehlike_sinifi_degisti_mi: mevcut tablodaki tehlike sınıfı ile yeni karşılaştır
    onceki_tehlike = mevcut["tehlike_sinifi"].iloc[0] if not mevcut.empty and pd.notna(mevcut["tehlike_sinifi"].iloc[0]) else None
    tehlike_sinifi_degisti_mi = 1 if (onceki_tehlike is not None and str(onceki_tehlike) != str(tehlike_sinifi)) else 0

    # 3) aylik_max_kisi_sayisi: ay başında reset; ay boyunca max
    if not mevcut.empty and not ay_reset and pd.notna(mevcut["aylik_max_kisi_sayisi"].iloc[0]):
        aylik_max_kisi_sayisi = int(max(mevcut["aylik_max_kisi_sayisi"].iloc[0], kisi_sayisi))
    else:
        aylik_max_kisi_sayisi = int(kisi_sayisi)
    yetkili_ad = None
    yetkili_tel = None
    yetkili_mail = None
    atali_uzman = ", ".join(kaynak[kaynak["sozlesme_adi_norm"].isin(SET_ISG)][c_tc].unique())
    atali_hekim = ", ".join(kaynak[kaynak["sozlesme_adi_norm"].isin(SET_HEKIM)][c_tc].unique())
    atali_dsp   = ", ".join(kaynak[kaynak["sozlesme_adi_norm"].isin(SET_DSP)][c_tc].unique())
    lokasyon = None
    acik_adres = None
    if not ftr_lookup.empty and sgk_no in ftr_lookup.index:
        row = ftr_lookup.loc[sgk_no]
        yetkili_ad = str(row.get(f_yetkili_ad, "")).strip() or None
        tel_val = row.get(f_yetkili_tel, "")
        yetkili_tel = digits(tel_val) if pd.notna(tel_val) else None
        mail_val = row.get(f_yetkili_mail, "")
        yetkili_mail = str(mail_val).strip() if pd.notna(mail_val) and str(mail_val).strip() else None
        lokasyon = str(row.get(f_lokasyon, "")).strip() or None
    hizmet_baslama = to_date_str(kaynak[c_baslangic].iloc[0]) if c_baslangic in kaynak.columns else None
    hizmet_bitis = None if not bitis_son_bir_ay_mi else (to_date_str(kaynak[c_bit].iloc[0]) if c_bit in kaynak.columns else None)

    # Rol bazlı hizmet başlangıç/bitiş tarihleri
    def role_dates(grp, role_title_norm):
        rr = grp[grp["sozlesme_adi_norm"] == role_title_norm] if "sozlesme_adi_norm" in grp.columns else pd.DataFrame()
        if rr.empty:
            return None, None
        bas = to_date_str(rr[c_baslangic].iloc[0]) if c_baslangic in rr.columns else None
        bt = to_date_str(rr[c_bit].iloc[0]) if (c_bit in rr.columns and pd.notna(pd.to_datetime(rr[c_bit].iloc[0], errors='coerce'))) else None
        return bas, bt

    isg_bas, isg_bit = role_dates(grup, ROL_ISG)
    hekim_bas, hekim_bit = role_dates(grup, ROL_HEKIM)
    dsp_bas, dsp_bit = role_dates(grup, ROL_DSP)
    sozlesme_onay_bekliyor_mu = 1 if "onay bekliyor" in str(kaynak[c_onay].iloc[0]).lower() else 0

    # Atama bekliyor mu?: aynı rol için bitişi son 1 ay içinde olup aktif olmayanlar var mı?
    relevant_titles = SET_ISG | SET_HEKIM | SET_DSP
    titles_series = grup["sozlesme_adi_norm"].astype(str)
    mask_relevant = titles_series.isin(relevant_titles)

    aktif_titles = set(titles_series[bit_ts.isna() & mask_relevant].dropna().unique())
    son_ay_titles = set(titles_series[bit_ts.notna() & (bit_ts >= threshold) & mask_relevant].dropna().unique())

    pending_titles = son_ay_titles - aktif_titles
    atama_bekliyor_mu = 1 if pending_titles else 0
    sabit_tibbi_tetkik_var_mi = 1 if sgk_no in aktif_tetkik_sgk else 0
    fatura_tutari_isg = 0
    fatura_tutari_hekim = 0
    fatura_tutari_dsp = 0

    # bu_ay_atama_hic_oldu_mu için MANTIK:
    # 1. Önceki günlerde bu firma için kaydedilmiş değeri kontrol et
    # 2. Eğer önceden 1 olarak işaretlenmişse, o değeri koru
    # 3. Eğer önceden 0 ise ve bugün atama varsa, 1 yap
    # 4. Bugün atama yoksa, 0 kalır (ilk kayıtta 0'dan başlar)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    onceki_firma = pd.read_sql_query(
        "SELECT bu_ay_atama_hic_oldu_mu FROM firmalar WHERE sgK_sicil_no = ? ORDER BY firma_id DESC LIMIT 1",
        conn,
        params=(sgk_no,)
    )
    conn.close()
    
    # Mantık: Bir kez 1 olursa, ay sonuna kadar 1 kalır
    # AMA yeni ay başladıysa (ay_reset), sıfırla
    if ay_reset:
        # Yeni ay başladı, 0'dan başla
        bu_ay_atama_hic_oldu_mu = 1 if not aktif_grup.empty else 0
    elif not onceki_firma.empty and onceki_firma.iloc[0]["bu_ay_atama_hic_oldu_mu"] == 1:
        bu_ay_atama_hic_oldu_mu = 1  # Önceden 1 olmuş, koru
    elif not aktif_grup.empty:
        bu_ay_atama_hic_oldu_mu = 1  # Bugün atama var, 1 yap
    else:
        bu_ay_atama_hic_oldu_mu = 0  # Bugün atama yok, 0

    firma_adi_val = str(kaynak[c_firm].iloc[0]) if pd.notna(kaynak[c_firm].iloc[0]) else ""
 
    firma_kaydet(
        firma_adi_val.title(), sgk_no, tehlike_sinifi, kisi_sayisi,
        bir_onceki_kisi_sayisi, kisi_sayisi_degisti_mi, tehlike_sinifi_degisti_mi,
        aylik_max_kisi_sayisi, yetkili_ad, yetkili_tel, yetkili_mail,
        atali_uzman, atali_hekim, atali_dsp, lokasyon, acik_adres,
        hizmet_baslama, hizmet_bitis,
        isg_bas, isg_bit,
        hekim_bas, hekim_bit,
        dsp_bas, dsp_bit,
        sozlesme_onay_bekliyor_mu,
        atama_bekliyor_mu,
        fatura_tutari_isg, fatura_tutari_hekim, fatura_tutari_dsp,
        sabit_tibbi_tetkik_var_mi, bu_ay_atama_hic_oldu_mu, current_run_id
    )
    # Debug: İlk firma için run_id kontrolü
    if sgk_no == list(isg.groupby(c_sgk).groups.keys())[0]:  # İlk SGK için
        st.info(f"🔍 DEBUG: İlk firma kaydedildi. Run ID: {current_run_id}")

# FATURA EXCEL'İNDE OLUP İSG-KATİP'TE OLMAYAN FIRMALARI DA KAYDET
isg_sgk_set = set(isg[c_sgk].astype(str).apply(norm_sgk))
fatura_sgk_set = set(ftr[f_sgk].astype(str).apply(norm_sgk))
fatura_only_sgk = fatura_sgk_set - isg_sgk_set

for sgk in fatura_only_sgk:
    if not sgk or sgk == "00000000000":
        continue
    
    fatura_row = ftr_lookup.loc[sgk] if (not ftr_lookup.empty and sgk in ftr_lookup.index) else ftr[ftr[f_sgk] == sgk].iloc[0]
    firma_ad = str(fatura_row[f_firm]).title() if pd.notna(fatura_row[f_firm]) else f"Bilinmeyen Firma - {sgk}"
    yetkili_ad = str(fatura_row.get(f_yetkili_ad, "")).strip() or None
    tel_val = fatura_row.get(f_yetkili_tel, "")
    yetkili_tel = digits(tel_val) if pd.notna(tel_val) else None
    mail_val = fatura_row.get(f_yetkili_mail, "")
    yetkili_mail = str(mail_val).strip() if pd.notna(mail_val) and str(mail_val).strip() else None
    lokasyon = str(fatura_row.get(f_lokasyon, "")).strip() or None
    
    # Önceki değeri kontrol et
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    onceki_firma = pd.read_sql_query(
        "SELECT bu_ay_atama_hic_oldu_mu FROM firmalar WHERE sgK_sicil_no = ? ORDER BY firma_id DESC LIMIT 1",
        conn,
        params=(sgk,)
    )
    conn.close()
    
    # İSG-Katip'te yok = atama yok
    # Yeni ay başladıysa sıfırla, değilse önceki değeri koru
    if ay_reset:
        # Yeni ay başladı, 0'dan başla
        bu_ay_atama_hic_oldu_mu = 0
    elif not onceki_firma.empty and onceki_firma.iloc[0]["bu_ay_atama_hic_oldu_mu"] == 1:
        bu_ay_atama_hic_oldu_mu = 1  # Önceden 1 olmuş, koru
    else:
        bu_ay_atama_hic_oldu_mu = 0
    
    firma_kaydet(
        firma_ad, sgk, None, 0, None, 0, 0, 0, yetkili_ad, yetkili_tel, yetkili_mail,
        None, None, None, lokasyon, None, None, None, None, None, None, None, None,
        0, 0, 0, 0, 0, bu_ay_atama_hic_oldu_mu, current_run_id
    )

if fatura_only_sgk:
    st.info(f"📊 {len(fatura_only_sgk)} firma sadece Fatura Excel'inde bulundu (İSG-Katip'te yok).")

st.markdown("---")
st.subheader("📊 Fatura Exceline Aylık Max Kişi Sayısı Ekle")

if st.button("🧩 Aylık Max Kişi Sayısı Ekle ve İndir"):
    # --- Veritabanına bağlan ---
   
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)

    # --- firmalar tablosundan gerekli veriler (bu run_id için) ---
    q = """
        SELECT sgK_sicil_no, firma_ad, aylik_max_kisi_sayisi
        FROM firmalar
        WHERE run_id = ?
    """
    df_kisi = pd.read_sql_query(q, conn, params=(current_run_id,))
    conn.close()

     # >>> Atama Var Mı? için EKSİK kayıtları çek
    eksik = atama_kontrol_eksikleri_getir(current_run_id)

    # SGK -> "ISG, HEKIM, DSP" map
    eksik_role_map = {}
    if not eksik.empty:
        eksik["SGK"] = eksik["SGK"].astype(str).apply(norm_sgk)
        eksik_role_map = (
            eksik.groupby("SGK")["Rol"]
            .apply(lambda s: ", ".join(sorted(set(map(str, s)))))
            .to_dict()
        )

    if df_kisi.empty:
        st.warning("⚠️ Bu run_id için firmalar tablosunda veri bulunamadı.")
    else:
        # --- SGK formatlarını normalize et ---
        df_kisi["sgK_sicil_no"] = df_kisi["sgK_sicil_no"].astype(str).apply(norm_sgk)
        ftr[f_sgk] = ftr[f_sgk].astype(str).apply(norm_sgk)

        # --- Merge işlemi ---
        merged = pd.merge(
            ftr,
            df_kisi,
            how="left",
            left_on= f_sgk,
            right_on="sgK_sicil_no"
        )
                # >>> Atama Var Mı? kolonu
        merged[f_sgk] = merged[f_sgk].astype(str).apply(norm_sgk)

        def atama_var_mi(sgk):
            sgk = norm_sgk(sgk)
            if sgk in eksik_role_map:
                return f"YOK (Eksik: {eksik_role_map[sgk]})"
            return "VAR"

        merged["Atama Var Mı?"] = merged[f_sgk].apply(atama_var_mi)

        # >>> Fatura Kesilecek Mi? kolonu (19. sayfa FİNAL verisini kullanarak)
        from datetime import datetime
        import sqlite3

        yil_ay = datetime.now().strftime("%Y-%m")

        # 19. sayfadaki final SGK'leri al (aktif adayları firmalarla eşleştirip duplicate çıkardıktan sonrası)
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        cursor = conn.cursor()

        # Aktif adayları al
        cursor.execute('SELECT sgk FROM fatura_aylik_aday WHERE aktif_mi = 1 AND yil_ay = ? AND run_id = ?', (yil_ay, current_run_id))
        aktif_sgks = [row[0] for row in cursor.fetchall()]

        # Her SGK için firma_id al ve benzersiz firma_id'lere göre ilk SGK'yi seç (19. sayfa mantığı)
        firma_sgk_map = {}
        for sgk in aktif_sgks:
            sgk_norm = norm_sgk(sgk)
            cursor.execute('SELECT firma_id FROM firmalar WHERE sgK_sicil_no = ?', (sgk_norm,))
            result = cursor.fetchone()
            if result and result[0]:
                firma_id = result[0]
                if firma_id not in firma_sgk_map:
                    firma_sgk_map[firma_id] = sgk_norm

        conn.close()

        # 19. sayfada görünen SGK'ler
        aktif_sgk_set = set(firma_sgk_map.values())

        def fatura_kesilecek_mi(sgk):
            sgk = norm_sgk(sgk)
            return "Hayır" if sgk in aktif_sgk_set else "Evet"

        merged["Fatura Kesilecek Mi?"] = merged[f_sgk].apply(fatura_kesilecek_mi)

        # --- Sütun adlarını düzenle ---
        merged.rename(columns={
            "aylik_max_kisi_sayisi": "Aylık Max Kişi Sayısı (DB)",
            "firma_ad": "Firma Adı (DB)"
        }, inplace=True)

        merged.drop(columns=["firma_mavi", "yillik_mi"], errors="ignore", inplace=True)

        # --- Excel olarak çıktı oluştur ---
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            merged.drop(columns=["sgK_sicil_no"], errors="ignore") \
                  .to_excel(writer, index=False, sheet_name="Fatura+Kişi")

        st.success("✅ Fatura dosyasına kişi sayısı bilgileri eklendi.")
        st.download_button(
            label="💾 Excel'i İndir",
            data=output.getvalue(),
            file_name=f"fatura_aylik_kisi_{current_run_id}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
