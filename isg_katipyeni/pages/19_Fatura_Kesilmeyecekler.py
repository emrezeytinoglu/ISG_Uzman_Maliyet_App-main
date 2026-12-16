import streamlit as st
import pandas as pd
import re
import io
from database import tum_firmalari_getir, init_db, atama_kontrol_runlar, get_meta, faa_list_active, aylik_firma_durum_get_kesilmeyecekler
from textwrap import dedent
from datetime import datetime, timedelta


def digits(s: str) -> str:
    return "".join(re.findall(r"\d", str(s))) if pd.notna(s) else ""

def norm_sgk(x) -> str:
    d = digits(x)
    return d.lstrip('0') or '0'

init_db()

st.set_page_config("Fatura Kesilmeyecekler", "🚫", layout="wide")
st.title("🚫 Fatura Kesilmeyecekler")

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
  background:#EF4444; margin-right:10px;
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
.badge.no-assignment { background:#FEF2F2; color:#991B1B; }
.badge.no-active { background:#FEF3C7; color:#92400E; }
</style>
""", unsafe_allow_html=True)

# veri çek
df = tum_firmalari_getir()
if df.empty:
    st.info("📂 Henüz firma verisi bulunmamaktadır.")
    st.stop()

# ── YENİ SİSTEM: Run ID filtresi kaldırıldı ──
yil_ay = pd.Timestamp.today().strftime("%Y-%m")

# ── YENİ SİSTEM: Aylık firma durumundan kesilmeyecekleri al ──
kesilmeyecekler = aylik_firma_durum_get_kesilmeyecekler(yil_ay)

if kesilmeyecekler.empty:
    st.success("✅ Bu ay fatura kesilmeyecek firma bulunamadı.")
    st.stop()

# Yeni sistemde firma adı zaten aylik_firma_durum tablosunda var
# Sadece eksik bilgileri tamamlamak için firmalar tablosuyla merge yap
df_firma = df.copy()
df_firma["sgk_norm"] = df_firma["sgK_sicil_no"].astype(str).apply(norm_sgk)
kesilmeyecekler["sgk_norm"] = kesilmeyecekler["sgk"].astype(str).apply(norm_sgk)

# Left join yap - aylik_firma_durum solda kalsın
merged = kesilmeyecekler.merge(df_firma, on="sgk_norm", how="left", suffixes=("", "_firmalar"))

# Firma adı zaten var, diğer bilgileri doldur
merged["firma_ad"] = merged["firma_ad"].fillna("Firma Adı Bulunamadı")
merged["tehlike_sinifi"] = merged["tehlike_sinifi"].fillna(merged.get("tehlike_sinifi_firmalar", ""))
merged["kisi_sayisi"] = merged["kisi_sayisi"].fillna(merged.get("kisi_sayisi_firmalar", 0))

# Gereksiz kolonları temizle
drop_cols = [col for col in merged.columns if col.endswith("_firmalar") or col == "sgk_norm"]
merged = merged.drop(columns=drop_cols, errors="ignore")

st.info(f"🔍 **{yil_ay}** ayında atama hiç olmamış firmalar: {len(merged)} adet")

df = merged

# Debug bilgileri
st.write("### 🔍 Debug Bilgileri")
st.write(f"Toplam kayıt: {len(df)}")
st.write("Rol dağılımı:", df["rol"].value_counts())
st.write("Kolonlar:", df.columns.tolist())
st.write("İlk 5 kayıt:", df.head())



# ── YENİ SİSTEM: Duplicate temizleme kaldırıldı ──
if df.empty:
    st.success("✅ Bu ay fatura kesilmeyecek firma bulunamadı.")
    st.stop()

# alfabetik sırala
df = df.sort_values("firma_ad")

# üst bilgiler
c1, c2 = st.columns([2,1])
with c2:
    st.metric("Fatura Kesilmeyecek", len(df), delta_color="inverse")
    
query = c1.text_input("Ara (firma adı, SGK, tehlike)", placeholder="Örn: ABC, 12345678901, Çok tehlikeli")

if query:
    q = query.strip().lower()
    def match(row):
        return (
            (q in str(row.get('firma_ad','')).lower()) or
            (q in str(row.get('sgk','')).lower()) or
            (q in str(row.get('tehlike_sinifi','')).lower())
        )
    df = df[df.apply(match, axis=1)]
    if df.empty:
        st.warning("Aramanıza uygun firma bulunamadı.")
        st.stop()

# Excel indirme butonu
st.markdown("---")
col1, col2 = st.columns([1, 4])
with col1:
    if st.button("📥 Excel'e Aktar", use_container_width=True, type="primary"):
        # Excel dosyası oluştur
        output = io.BytesIO()
        
        # Sadece önemli kolonları seç
        export_columns = [
            'firma_ad', 'sgk', 'rol', 'tehlike_sinifi',
            'kisi_sayisi', 'lokasyon', 'bu_ay_atama_var_mi'
        ]

        # Mevcut kolonları kontrol et
        available_columns = [col for col in export_columns if col in df.columns]
        df_export = df[available_columns].copy()

        # Kolon isimlerini Türkçeleştir
        column_mapping = {
            'firma_ad': 'Firma Adı',
            'sgk': 'SGK Sicil No',
            'rol': 'Rol',
            'tehlike_sinifi': 'Tehlike Sınıfı',
            'kisi_sayisi': 'Kişi Sayısı',
            'lokasyon': 'Lokasyon',
            'bu_ay_atama_var_mi': 'Bu Ay Atama Var mı'
        }
        df_export = df_export.rename(columns=column_mapping)

        # Değerleri düzenle
        if 'Bu Ay Atama Var mı' in df_export.columns:
            df_export['Bu Ay Atama Var mı'] = df_export['Bu Ay Atama Var mı'].apply(lambda x: 'Hayır' if x == 0 else 'Evet')
        
        # Excel'e yaz
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df_export.to_excel(writer, index=False, sheet_name='Fatura Kesilmeyecekler')
        
        # Dosyayı indir
        st.download_button(
            label="💾 Excel Dosyasını İndir",
            data=output.getvalue(),
            file_name=f"fatura_kesilmeyecekler_{selected_run_id if 'selected_run_id' in locals() else 'liste'}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        st.success(f"✅ {len(df)} firma Excel'e aktarıldı!")


# Açıklama
st.info("""
⚠️ **YENİ SİSTEM: Bu sayfada listelenen firmalar:**

**Fatura Excel'inde var** ve **bu ay boyunca hiçbir İSG-Katip yüklemesinde aktif görünmemiş** firmalar.

**Nasıl Çalışır:**
- Ay başında fatura listesindeki tüm firmalar sisteme kaydedilir
- Her İSG-Katip yüklemesinde aktif görünen firmalar işaretlenir
- Bu ay hiç işaretlenmemiş firmalar burada görünür

**ÖNEMLİ:**
- Bir kere işaretlenen firma (atama görülen) artık burada görünmez
- Sadece ay boyunca hiç atama görülmemiş firmalar listelenir

**Sonuç:** Bu firmalara fatura kesilmemelidir çünkü ay boyunca hiçbir hizmet verilmemiştir.
""")

# ── LİSTE GÖRÜNÜMÜ – satır içinde açılan detay
st.markdown('<div class="firma-list">', unsafe_allow_html=True)

for idx, firma in df.iterrows():
    # Debug: firma_ad'ın durumunu kontrol et
    firma_adi = firma.get('firma_ad', 'BİLİNMİYOR')
    rol = firma.get('rol', 'BİLİNMİYOR')
    sgk = firma.get('sgk', 'BİLİNMİYOR')

    expander_title = f"{firma_adi} ({rol}) - {sgk}"
    firma_id = firma.get("firma_id")
    if pd.isna(firma_id):
        firma_id = f"{firma['sgk']}_{firma['rol']}"  # Geçici ID

    with st.expander(expander_title, expanded=False):
        details_html = dedent(f"""
            <div class="firma-details">
                <div class="detail-row"><span class="detail-label">SGK Sicil No:</span><span class="detail-value">{firma['sgk']}</span></div>
                <div class="detail-row"><span class="detail-label">Rol:</span><span class="detail-value">{firma['rol']}</span></div>
                <div class="detail-row"><span class="detail-label">Tehlike Sınıfı:</span><span class="detail-value">{firma.get('tehlike_sinifi','Belirtilmemiş')}</span></div>
                <div class="detail-row"><span class="detail-label">Kişi Sayısı:</span><span class="detail-value">{firma.get('kisi_sayisi','Belirtilmemiş')}</span></div>
                <div class="detail-row"><span class="detail-label">Lokasyon:</span><span class="detail-value">{firma.get('lokasyon','Belirtilmemiş')}</span></div>
                <div class="detail-row"><span class="detail-label">Durum:</span>
                    <span class="detail-value">
                        <span class="badge no-assignment">Bu Ay Atama Yok</span>
                        <span class="badge no-active">Fatura Kesilmeyecek</span>
                    </span>
                </div>
            </div>
        """)
        st.markdown(details_html, unsafe_allow_html=True)

        if st.button("🔍 Tam Detay Gör", key=f"detay_{idx}_{firma_id}"):
            if isinstance(firma_id, int):
                st.query_params = {"firma_id": str(firma_id)}
            else:
                st.query_params = {"sgk": firma['sgk']}
            st.switch_page("pages/11_Firma_Detay.py")

st.markdown("</div>", unsafe_allow_html=True)
