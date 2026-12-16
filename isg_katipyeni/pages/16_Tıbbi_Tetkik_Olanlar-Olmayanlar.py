import streamlit as st
from textwrap import dedent
from database import tum_firmalari_getir, init_db, atama_kontrol_runlar, get_meta
import pandas as pd
import io

init_db()

st.set_page_config("Sabit Tıbbi Tetkik", "🧪", layout="wide")
st.title("🧪 Sabit Tıbbi Tetkik Ataması")

# —— Ortak CSS (liste + expander görünümü)
st.markdown("""
<style>
.stElementContainer { margin:4px 0 !important; }
.firma-list {
    border:1px solid #1f2937; border-radius:8px; overflow:hidden;
    background:#0b1220; margin:6px 0 16px 0;
}
div[data-testid="stExpander"]{
  border-bottom:1px solid #1f2937 !important; border-radius:0 !important; margin:0 !important; background:transparent !important;
}
div[data-testid="stExpander"]:last-child{ border-bottom:none !important; }
.streamlit-expanderHeader{
  padding:10px 14px !important; font-weight:600 !important; font-size:15px !important; color:#e5e7eb !important;
  display:flex; align-items:center; line-height:1.35; transition:background .12s ease;
}
.streamlit-expanderHeader:hover{ background:#111827 !important; }
.streamlit-expanderHeader::before{
  content:""; display:inline-block; width:4px; height:100%; background:#DC2626; margin-right:10px;
}
.firma-details{
  padding:10px 14px !important; background:#0f172a !important; border-top:1px solid #1f2937 !important;
}
.detail-row{ display:flex; justify-content:space-between; margin:6px 0; font-size:14px; }
.detail-label{ font-weight:600; color:#d1d5db; }
.detail-value{ color:#9ca3af; }
.badge { display:inline-block; font-size:12px; padding:2px 8px; border-radius:999px; margin-right:6px; }
.badge.onay { background:#FEF3C7; color:#92400E; }
.badge.var { background:#E0F2FE; color:#075985; }
.badge.yok { background:#FEE2E2; color:#991B1B; }
</style>
""", unsafe_allow_html=True)

df_all = tum_firmalari_getir()
if df_all.empty:
    st.info("📂 Henüz firma verisi bulunmamaktadır.")
    st.stop()

# Run ID filtreleme (18. sayfa gibi)
runlar = atama_kontrol_runlar()
if not runlar.empty:
    son_run = get_meta("atama_kontrol_son_run_id")
    run_list = runlar["run_id"].tolist()
    default_idx = run_list.index(son_run) if son_run in run_list else 0
    
    left, right = st.columns([3, 1])
    selected_run_id = left.selectbox("Run ID ile Filtrele", options=run_list, index=default_idx)
    
    if right.button("🔄 Temizle"):
        st.rerun()
    
    # Filtreleme uygula - sadece seçili run_id'ye sahip olanları göster
    df_all = df_all[df_all['run_id'] == selected_run_id]
    st.info(f"🔍 Run ID: **{selected_run_id}** için filtreleme yapıldı. Toplam {len(df_all)} kayıt gösteriliyor.")

def render_tab(df, title_badge_html):
    df = df.sort_values("firma_ad").copy()

    c1, c2 = st.columns([2,1])
    with c2:
        st.metric("Toplam Firma", len(df))
    query = c1.text_input("Ara (firma adı, SGK, tehlike)", key=f"q_{title_badge_html}",
                          placeholder="Örn: ABC, 12345678901, Çok tehlikeli")
    if query:
        q = query.strip().lower()
        def match(r):
            return (
                q in str(r.get("firma_ad","")).lower() or
                q in str(r.get("sgK_sicil_no","")).lower() or
                q in str(r.get("tehlike_sinifi","")).lower()
            )
        df = df[df.apply(match, axis=1)]
        if df.empty:
            st.warning("Aramanıza uygun firma bulunamadı.")
            return

    st.markdown("---")
    st.markdown('<div class="firma-list">', unsafe_allow_html=True)

    for _, firma in df.iterrows():
        fid = int(firma["firma_id"])
        with st.expander(firma["firma_ad"], expanded=False):
            onay_html = '<span class="badge onay">Onay Bekliyor</span>' if int(firma.get("sozlesme_onay_bekliyor_mu",0)) else ""
            details_html = dedent(f"""
                <div class="firma-details">
                    <div class="detail-row"><span class="detail-label">SGK Sicil No:</span><span class="detail-value">{firma['sgK_sicil_no']}</span></div>
                    <div class="detail-row"><span class="detail-label">Tehlike Sınıfı:</span><span class="detail-value">{firma.get('tehlike_sinifi','-')}</span></div>
                    <div class="detail-row"><span class="detail-label">Kişi Sayısı:</span><span class="detail-value">{firma.get('kisi_sayisi','-')}</span></div>
                    <div class="detail-row"><span class="detail-label">Sabit Tıbbi Tetkik:</span>
                        <span class="detail-value">{title_badge_html} {onay_html}</span>
                    </div>
                </div>
            """)
            st.markdown(details_html, unsafe_allow_html=True)
            if st.button("🔍 Tam Detay Gör", key=f"detay_{fid}"):
                st.query_params = {"firma_id": str(fid)}
                st.switch_page("pages/11_Firma_Detay.py")

    st.markdown("</div>", unsafe_allow_html=True)

tab1, tab2 = st.tabs(["✅ Olanlar", "🚫 Olmayanlar"])

with tab1:
    df_var = df_all[df_all["sabit_tibbi_tetkik_var_mi"] == 1]
    if df_var.empty:
        st.success("✅ Şu an sabit tıbbi tetkik ataması olan firma yok.")
    else:
        # Excel indirme
        export_columns = [
            'firma_ad', 'sgK_sicil_no', 'tehlike_sinifi',
            'kisi_sayisi', 'lokasyon', 'sabit_tibbi_tetkik_var_mi',
            'sozlesme_onay_bekliyor_mu'
        ]
        available_columns = [c for c in export_columns if c in df_var.columns]
        df_export = df_var[available_columns].copy()
        column_mapping = {
            'firma_ad': 'Firma Adı',
            'sgK_sicil_no': 'SGK Sicil No',
            'tehlike_sinifi': 'Tehlike Sınıfı',
            'kisi_sayisi': 'Kişi Sayısı',
            'lokasyon': 'Lokasyon',
            'sabit_tibbi_tetkik_var_mi': 'Sabit Tıbbi Tetkik',
            'sozlesme_onay_bekliyor_mu': 'Sözleşme Onay Bekliyor'
        }
        df_export = df_export.rename(columns=column_mapping)
        if 'Sabit Tıbbi Tetkik' in df_export.columns:
            df_export['Sabit Tıbbi Tetkik'] = df_export['Sabit Tıbbi Tetkik'].apply(lambda x: 'Var' if int(x) == 1 else 'Yok')
        if 'Sözleşme Onay Bekliyor' in df_export.columns:
            df_export['Sözleşme Onay Bekliyor'] = df_export['Sözleşme Onay Bekliyor'].apply(lambda x: 'Evet' if int(x) == 1 else 'Hayır')
        output_var = io.BytesIO()
        with pd.ExcelWriter(output_var, engine='openpyxl') as writer:
            df_export.to_excel(writer, index=False, sheet_name='Ataması Olanlar')
        st.download_button(
            label="📥 Excel'i İndir (Ataması Olanlar)",
            data=output_var.getvalue(),
            file_name=f"sabit_tibbi_tetkik_atamasi_olanlar_{selected_run_id if 'selected_run_id' in locals() else 'liste'}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        render_tab(df_var, '<span class="badge var">Sabit Tıbbi Tetkik Var</span>')

with tab2:
    df_yok = df_all[df_all["sabit_tibbi_tetkik_var_mi"] == 0]
    if df_yok.empty:
        st.success("✅ Tüm firmalarda sabit tıbbi tetkik ataması var.")
    else:
        # Excel indirme
        export_columns = [
            'firma_ad', 'sgK_sicil_no', 'tehlike_sinifi',
            'kisi_sayisi', 'lokasyon', 'sabit_tibbi_tetkik_var_mi',
            'sozlesme_onay_bekliyor_mu'
        ]
        available_columns = [c for c in export_columns if c in df_yok.columns]
        df_export = df_yok[available_columns].copy()
        column_mapping = {
            'firma_ad': 'Firma Adı',
            'sgK_sicil_no': 'SGK Sicil No',
            'tehlike_sinifi': 'Tehlike Sınıfı',
            'kisi_sayisi': 'Kişi Sayısı',
            'lokasyon': 'Lokasyon',
            'sabit_tibbi_tetkik_var_mi': 'Sabit Tıbbi Tetkik',
            'sozlesme_onay_bekliyor_mu': 'Sözleşme Onay Bekliyor'
        }
        df_export = df_export.rename(columns=column_mapping)
        if 'Sabit Tıbbi Tetkik' in df_export.columns:
            df_export['Sabit Tıbbi Tetkik'] = df_export['Sabit Tıbbi Tetkik'].apply(lambda x: 'Var' if int(x) == 1 else 'Yok')
        if 'Sözleşme Onay Bekliyor' in df_export.columns:
            df_export['Sözleşme Onay Bekliyor'] = df_export['Sözleşme Onay Bekliyor'].apply(lambda x: 'Evet' if int(x) == 1 else 'Hayır')
        output_yok = io.BytesIO()
        with pd.ExcelWriter(output_yok, engine='openpyxl') as writer:
            df_export.to_excel(writer, index=False, sheet_name='Ataması Olmayanlar')
        st.download_button(
            label="📥 Excel'i İndir (Ataması Olmayanlar)",
            data=output_yok.getvalue(),
            file_name=f"sabit_tibbi_tetkik_atamasi_olmayanlar_{selected_run_id if 'selected_run_id' in locals() else 'liste'}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        render_tab(df_yok, '<span class="badge yok">Tıbbi Tetkik Yok</span>')
