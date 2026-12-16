import streamlit as st
import pandas as pd
from database import tum_firmalari_getir, reset_tables, reset_single_table, reset_all_except_personnel

st.set_page_config("Ana Sayfa", "🏠", layout="wide")
st.title("🏠 Ana Sayfa")

# Sidebar - Yönetim
with st.sidebar:
    st.markdown("### 🔧 Yönetim")
    
    tab1, tab2, tab3 = st.tabs(["Hızlı Sil", "Seçerek Sil", "Özel İşlem"])
    
    with tab1:
        st.markdown("#### TÜM TABLOLARI SİL")
        
        # Session state initialization
        if "confirm_reset_all" not in st.session_state:
            st.session_state.confirm_reset_all = False
        
        if not st.session_state.confirm_reset_all:
            if st.button("🗑️ TÜM TABLOLARI SINIFLA", use_container_width=True, type="secondary", key="btn_reset_all"):
                st.session_state.confirm_reset_all = True
                st.rerun()
        else:
            st.warning("⚠️ UYARI: TÜM VERİLER SİLİNECEK!")
            col1, col2 = st.columns(2)
            with col1:
                if st.button("✅ EVET, SİL", use_container_width=True, type="primary", key="confirm_all"):
                    result = reset_tables()
                    st.session_state.confirm_reset_all = False
                    if result['success']:
                        st.success(result['message'])
                        st.rerun()
                    else:
                        st.error(result['message'])
            with col2:
                if st.button("❌ İPTAL", use_container_width=True, key="cancel_all"):
                    st.session_state.confirm_reset_all = False
                    st.rerun()
    
    with tab2:
        st.markdown("#### TABLO SEÇEREK SİL")
        table_name = st.selectbox(
            "Hangi tabloyu temizlemek istiyorsunuz?",
            [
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
        )
        
        # Session state for single table deletion
        if f"confirm_table_{table_name}" not in st.session_state:
            st.session_state[f"confirm_table_{table_name}"] = False
        
        if not st.session_state[f"confirm_table_{table_name}"]:
            if st.button(f"🗑️ '{table_name}' Tablosunu Sil", use_container_width=True, key=f"btn_{table_name}"):
                st.session_state[f"confirm_table_{table_name}"] = True
                st.rerun()
        else:
            st.warning(f"⚠️ '{table_name}' tablosu silinecek!")
            col1, col2 = st.columns(2)
            with col1:
                if st.button("✅ EVET, SİL", use_container_width=True, type="primary", key=f"confirm_{table_name}"):
                    result = reset_single_table(table_name)
                    st.session_state[f"confirm_table_{table_name}"] = False
                    if result['success']:
                        st.success(result['message'])
                        st.rerun()
                    else:
                        st.error(result['message'])
            with col2:
                if st.button("❌ İPTAL", use_container_width=True, key=f"cancel_{table_name}"):
                    st.session_state[f"confirm_table_{table_name}"] = False
                    st.rerun()
    
    with tab3:
        st.markdown("#### UZMANLAR KORUYARAK SİL")
        st.info("""
        Aşağıdaki tablolar **KORUNACAK**:
        - 👤 uzmanlar
        - 🏥 isyeri_hekimleri  
        - 👨‍⚕️ diger_saglik_personelleri
        
        Silinecek tablolar: 8 tablo
        """)
        
        # Session state for except personnel deletion
        if "confirm_except_personnel" not in st.session_state:
            st.session_state.confirm_except_personnel = False
        
        if not st.session_state.confirm_except_personnel:
            if st.button("🗑️ UZMANLAR DIŞI TÜM TABLOLARI SİL", use_container_width=True, type="secondary", key="btn_except"):
                st.session_state.confirm_except_personnel = True
                st.rerun()
        else:
            st.warning("⚠️ UYARI: 8 TABLO SİLİNECEK (Uzmanlar Korunacak)")
            col1, col2 = st.columns(2)
            with col1:
                if st.button("✅ EVET, SİL", use_container_width=True, type="primary", key="confirm_except"):
                    result = reset_all_except_personnel()
                    st.session_state.confirm_except_personnel = False
                    if result['success']:
                        st.success(result['message'])
                        st.rerun()
                    else:
                        st.error(result['message'])
            with col2:
                if st.button("❌ İPTAL", use_container_width=True, key="cancel_except"):
                    st.session_state.confirm_except_personnel = False
                    st.rerun()

# Firmalar tablosunu çek
df = tum_firmalari_getir()

if df.empty:
    st.warning("📂 Henüz firma kaydı bulunmuyor.")
    st.stop()

# Kolonları güvenli şekilde sayıya çevir
df["fatura_tutari_isg"]   = pd.to_numeric(df.get("fatura_tutari_isg", 0), errors="coerce").fillna(0)
df["fatura_tutari_hekim"] = pd.to_numeric(df.get("fatura_tutari_hekim", 0), errors="coerce").fillna(0)
df["fatura_tutari_dsp"]   = pd.to_numeric(df.get("fatura_tutari_dsp", 0), errors="coerce").fillna(0)

# Toplamları hesapla
total_isg   = df["fatura_tutari_isg"].sum()
total_hekim = df["fatura_tutari_hekim"].sum()
total_dsp   = df["fatura_tutari_dsp"].sum()
grand_total = total_isg + total_hekim + total_dsp

# Görsel metrik kartları
st.markdown("### 💰 Toplam Faturalar (Firmalar Tablosundan)")
c1, c2, c3, c4 = st.columns(4)
c1.metric("İSG Faturaları", f"{total_isg:,.2f} ₺")
c2.metric("Hekim Faturaları", f"{total_hekim:,.2f} ₺")
c3.metric("DSP Faturaları", f"{total_dsp:,.2f} ₺")
c4.metric("Toplam Tutar", f"{grand_total:,.2f} ₺")

# Detay tablosu (isteğe bağlı)
with st.expander("📋 Firma Bazında Detay"):
    st.dataframe(
        df[["firma_ad", "sgK_sicil_no", "fatura_tutari_isg", "fatura_tutari_hekim", "fatura_tutari_dsp"]],
        use_container_width=True
    )
