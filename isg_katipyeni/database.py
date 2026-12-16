import sqlite3
import os
import pandas as pd
from datetime import datetime


DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db"))

def init_db():
    # Proje klasöründen tam yol al

    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    c = conn.cursor()
    
    # Uzmanlar tablosu
    c.execute('''
        CREATE TABLE IF NOT EXISTS uzmanlar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ad_soyad TEXT NOT NULL,
            tc_kimlik TEXT UNIQUE,
            isg_sinifi TEXT,
            maas REAL,
            sigorta REAL,
            benzin_maliyeti REAL,
            aylik_maksimum_dakika INTEGER,
            run_id TEXT,
            kayit_tarihi TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # İşyeri Hekimleri tablosu
    c.execute('''
        CREATE TABLE IF NOT EXISTS isyeri_hekimleri (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ad_soyad TEXT NOT NULL,
            tc_kimlik TEXT UNIQUE,
            maas REAL,
            sigorta REAL,
            benzin_maliyeti REAL,
            aylik_maksimum_dakika INTEGER,
            run_id TEXT,
            kayit_tarihi TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS diger_saglik_personelleri (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ad_soyad TEXT NOT NULL,
            tc_kimlik TEXT UNIQUE,
            maas REAL,
            sigorta REAL,
            benzin_maliyeti REAL,
            aylik_maksimum_dakika INTEGER,
            run_id TEXT,
            kayit_tarihi TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS uzman_kar_zarar_raporu (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        uzman_tc TEXT,
        uzman_ad TEXT,
        sirket TEXT,
        sgk TEXT,
        tehlike_sinifi TEXT,
        dakika INTEGER,
        fiyat REAL,
        run_id TEXT,
        rapor_tarihi TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS hekim_kar_zarar_raporu (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        hekim_tc TEXT,
        hekim_ad TEXT,
        sirket TEXT,
        sgk TEXT,
        dakika INTEGER,
        fiyat REAL,
        run_id TEXT,
        rapor_tarihi TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS dsp_kar_zarar_raporu (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        dsp_tc TEXT,
        dsp_ad TEXT,
        sirket TEXT,
        sgk TEXT,
        dakika INTEGER,
        fiyat REAL,
        run_id TEXT,
        rapor_tarihi TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')


    c.execute('''
        CREATE TABLE IF NOT EXISTS firmalar (
        firma_id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_ad TEXT,
        sgK_sicil_no TEXT,
        tehlike_sinifi TEXT,
        kisi_sayisi INTEGER,
        bir_onceki_kisi_sayisi INTEGER,
        kisi_sayisi_degisti_mi BOOLEAN,
        tehlike_sinifi_degisti_mi BOOLEAN,
        aylik_max_kisi_sayisi INTEGER,
        yetkili_ad TEXT,
        yetkili_tel TEXT,
        yetkili_mail TEXT,
        atali_uzman_tc TEXT,
        atali_hekim_tc TEXT,
        atali_dsp_tc TEXT,
        lokasyon TEXT,
        acik_adres TEXT,
        hizmet_baslama TEXT,
        hizmet_bitis TEXT,
        isg_hizmet_baslama TEXT,
        isg_hizmet_bitis TEXT,
        hekim_hizmet_baslama TEXT,
        hekim_hizmet_bitis TEXT,
        dsp_hizmet_baslama TEXT,
        dsp_hizmet_bitis TEXT,
        sozlesme_onay_bekliyor_mu BOOLEAN,
        atama_bekliyor_mu BOOLEAN,
        fatura_tutari_isg REAL,
        fatura_tutari_hekim REAL,
        fatura_tutari_dsp REAL,
        bu_ay_atama_hic_oldu_mu INTEGER DEFAULT 0,
        run_id TEXT
    )
    ''')

    
    c.execute('''
        CREATE TABLE IF NOT EXISTS invoice_katip_atama_kontrol (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT,
            firma TEXT,
            sgk TEXT,
            rol TEXT,
            fatura_tutar REAL,
            eslesen_sozlesme_adi TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    # Mevcut tabloda kolon yoksa ekle
    try:
        cols = [r[1] for r in c.execute("PRAGMA table_info('firmalar')").fetchall()]
        if 'tehlike_sinifi_degisti_mi' not in cols:
            c.execute("ALTER TABLE firmalar ADD COLUMN tehlike_sinifi_degisti_mi BOOLEAN DEFAULT 0")
        for col in [
            'isg_hizmet_baslama','isg_hizmet_bitis',
            'hekim_hizmet_baslama','hekim_hizmet_bitis',
            'dsp_hizmet_baslama','dsp_hizmet_bitis']:
            if col not in cols:
                c.execute(f"ALTER TABLE firmalar ADD COLUMN {col} TEXT")
        if 'yetkili_mail' not in cols:
            c.execute("ALTER TABLE firmalar ADD COLUMN yetkili_mail TEXT")
        # run_id kolonu ekle
        if 'run_id' not in cols:
            c.execute("ALTER TABLE firmalar ADD COLUMN run_id TEXT")
    except Exception:
        pass
        # Sabit Tıbbi Tetkik kolonu yoksa ekle
    try:
        if 'sabit_tibbi_tetkik_var_mi' not in cols:
            c.execute("ALTER TABLE firmalar ADD COLUMN sabit_tibbi_tetkik_var_mi INTEGER DEFAULT 0")
    except Exception as e:
        print("⚠️ sabit_tibbi_tetkik_var_mi eklenemedi:", e)
    
    # bu_ay_atama_hic_oldu_mu kolonu yoksa ekle
    try:
        cols = [r[1] for r in c.execute("PRAGMA table_info('firmalar')").fetchall()]
        if 'bu_ay_atama_hic_oldu_mu' not in cols:
            c.execute("ALTER TABLE firmalar ADD COLUMN bu_ay_atama_hic_oldu_mu INTEGER DEFAULT 0")
    except Exception as e:
        print("⚠️ bu_ay_atama_hic_oldu_mu eklenemedi:", e)
  
    
    # Diğer tablolara run_id kolonu ekle
    tables_to_update = [
        'uzmanlar', 'isyeri_hekimleri', 'diger_saglik_personelleri',
        'uzman_kar_zarar_raporu', 'hekim_kar_zarar_raporu', 'dsp_kar_zarar_raporu'
    ]
    
    for table in tables_to_update:
        try:
            cols = [r[1] for r in c.execute(f"PRAGMA table_info('{table}')").fetchall()]
            if 'run_id' not in cols:
                c.execute(f"ALTER TABLE {table} ADD COLUMN run_id TEXT")
        except Exception as e:
            print(f"⚠️ {table} tablosuna run_id eklenemedi:", e)

    # uzman_kar_zarar_raporu tablosuna tehlike_sinifi kolonu ekle
    try:
        cols = [r[1] for r in c.execute("PRAGMA table_info('uzman_kar_zarar_raporu')").fetchall()]
        if 'tehlike_sinifi' not in cols:
            c.execute("ALTER TABLE uzman_kar_zarar_raporu ADD COLUMN tehlike_sinifi TEXT")
    except Exception as e:
        print("⚠️ uzman_kar_zarar_raporu tablosuna tehlike_sinifi eklenemedi:", e)

    # Uygulama durum/metaveri tablosu (anahtar-deger)
    c.execute('''
        CREATE TABLE IF NOT EXISTS uygulama_durum (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    ''')

    # Aylık firma durum tablosu (yeni sistem)
    c.execute('''
        CREATE TABLE IF NOT EXISTS aylik_firma_durum (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            yil_ay TEXT,
            sgk TEXT,
            rol TEXT,
            firma_ad TEXT,
            bu_ay_atama_var_mi INTEGER DEFAULT 0,
            first_seen_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            last_updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    c.execute('CREATE INDEX IF NOT EXISTS idx_afd_yilay_sgk_rol ON aylik_firma_durum (yil_ay, sgk, rol)')
    c.execute('CREATE UNIQUE INDEX IF NOT EXISTS uq_afd_yilay_sgk_rol ON aylik_firma_durum (yil_ay, sgk, rol)')

    # Fatura aday havuzu (eski sistem - uyumluluk için)
    c.execute('''
        CREATE TABLE IF NOT EXISTS fatura_aylik_aday (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sgk TEXT,
            rol TEXT,
            yil_ay TEXT,
            run_id TEXT,
            first_seen_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            last_seen_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            aktif_mi INTEGER DEFAULT 1,
            aciklama TEXT
        )
    ''')
    c.execute('CREATE INDEX IF NOT EXISTS idx_faa_sgk_rol_yilay ON fatura_aylik_aday (sgk, rol, yil_ay)')
    c.execute('CREATE UNIQUE INDEX IF NOT EXISTS uq_faa_sgk_rol_yilay ON fatura_aylik_aday (sgk, rol, yil_ay)')

def faa_upsert_rol_set(sgk_set: set, rol: str, yil_ay: str, run_id: str, aciklama: str = None):
    db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db"))
    conn = sqlite3.connect(db_path, check_same_thread=False)
    cur = conn.cursor()
    # güvence: unique index yoksa ekle
    cur.execute('CREATE UNIQUE INDEX IF NOT EXISTS uq_faa_sgk_rol_yilay ON fatura_aylik_aday (sgk, rol, yil_ay)')
    now = datetime.now().isoformat(sep=' ', timespec='seconds')
    for sgk in sgk_set:
        cur.execute("""
            INSERT INTO fatura_aylik_aday (sgk, rol, yil_ay, run_id, first_seen_at, last_seen_at, aktif_mi, aciklama)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            ON CONFLICT(sgk, rol, yil_ay) DO UPDATE SET
                last_seen_at = excluded.last_seen_at,
                run_id = excluded.run_id,
                aktif_mi = 1,
                aciklama = COALESCE(excluded.aciklama, aciklama)
        """, (sgk, rol, yil_ay, run_id, now, now, aciklama))
    conn.commit()
    conn.close()

def faa_deactivate_absent(prev_set: set, current_set: set, rol: str, yil_ay: str):
    missing = prev_set - current_set
    if not missing:
        return 0
    db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db"))
    conn = sqlite3.connect(db_path, check_same_thread=False)
    cur = conn.cursor()
    cur.execute(f"""
        UPDATE fatura_aylik_aday
           SET aktif_mi = 0, last_seen_at = ?
         WHERE rol = ? AND yil_ay = ? AND sgk IN ({','.join(['?']*len(missing))})
    """, (datetime.now().isoformat(sep=' ', timespec='seconds'), rol, yil_ay, *missing))
    conn.commit()
    conn.close()
    return len(missing)

def faa_mark_seen_in_katip(sgk_set: set, rol: str, yil_ay: str):
    if not sgk_set:
        return 0
    db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db"))
    conn = sqlite3.connect(db_path, check_same_thread=False)
    cur = conn.cursor()
    cur.execute(f"""
        UPDATE fatura_aylik_aday
           SET aktif_mi = 0, aciklama = 'Katipte en az 1 kez görüldü', last_seen_at = ?
         WHERE rol = ? AND yil_ay = ? AND sgk IN ({','.join(['?']*len(sgk_set))})
    """, (datetime.now().isoformat(sep=' ', timespec='seconds'), rol, yil_ay, *sgk_set))
    conn.commit()
    conn.close()
    return cur.rowcount

def faa_get_active_sgk_for_role(rol: str, yil_ay: str) -> set:
    """Bu rol için bu ayda katipte aktif görünen SGK'ları döndür"""
    db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db"))
    conn = sqlite3.connect(db_path, check_same_thread=False)
    q = "SELECT sgk FROM fatura_aylik_aday WHERE aktif_mi = 0 AND rol = ? AND yil_ay = ? AND aciklama = 'Katipte en az 1 kez görüldü'"
    df = pd.read_sql_query(q, conn, params=[rol, yil_ay])
    conn.close()
    return set(df['sgk'].tolist()) if not df.empty else set()

def faa_reactivate_absent(sgk_set: set, rol: str, yil_ay: str):
    """Katipte artık görünmeyen firmaları tekrar aktif hale getir"""
    if not sgk_set:
        return 0
    db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db"))
    conn = sqlite3.connect(db_path, check_same_thread=False)
    cur = conn.cursor()
    cur.execute(f"""
        UPDATE fatura_aylik_aday
           SET aktif_mi = 1, aciklama = 'Katipte artık görünmüyor', last_seen_at = ?
         WHERE rol = ? AND yil_ay = ? AND sgk IN ({','.join(['?']*len(sgk_set))})
    """, (datetime.now().isoformat(sep=' ', timespec='seconds'), rol, yil_ay, *sgk_set))
    conn.commit()
    conn.close()
    return cur.rowcount

# ── YENİ SİSTEM: Aylık Firma Durum Fonksiyonları ──

def aylik_firma_durum_init(yil_ay: str, rol_sgk_map: dict[str, set], firma_ad_map: dict[str, str] = None):
    """
    Ay başında aylık firma durum tablosunu başlat
    rol_sgk_map: {"ISG": {sgk1, sgk2}, "HEKIM": {sgk3, sgk4}}
    firma_ad_map: {sgk: firma_ad} - opsiyonel
    """
    db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db"))
    conn = sqlite3.connect(db_path, check_same_thread=False)
    cur = conn.cursor()

    # Önce bu ay için eski kayıtları temizle
    cur.execute("DELETE FROM aylik_firma_durum WHERE yil_ay = ?", (yil_ay,))

    # Firma adlarını almak için firmalar tablosundan sorgula
    all_sgks = set()
    for sgk_set in rol_sgk_map.values():
        all_sgks.update(sgk_set)

    if all_sgks:
        placeholders = ','.join(['?'] * len(all_sgks))
        cur.execute(f"SELECT sgK_sicil_no, firma_ad FROM firmalar WHERE sgK_sicil_no IN ({placeholders})", list(all_sgks))
        firma_lookup = {row[0]: row[1] for row in cur.fetchall()}
    else:
        firma_lookup = {}

    # Yeni kayıtları ekle
    now = datetime.now().isoformat(sep=' ', timespec='seconds')
    for rol, sgk_set in rol_sgk_map.items():
        for sgk in sgk_set:
            # Önce firma_ad_map'ten dene, sonra firmalar tablosundan
            firma_ad = firma_ad_map.get(sgk, "") if firma_ad_map else ""
            if not firma_ad:
                firma_ad = firma_lookup.get(sgk, f"SGK: {sgk}")

            cur.execute("""
                INSERT INTO aylik_firma_durum (yil_ay, sgk, rol, firma_ad, bu_ay_atama_var_mi, first_seen_at, last_updated_at)
                VALUES (?, ?, ?, ?, 0, ?, ?)
            """, (yil_ay, sgk, rol, firma_ad, now, now))

    conn.commit()
    conn.close()
    return sum(len(sgk_set) for sgk_set in rol_sgk_map.values())

def aylik_firma_durum_mark_atama(sgk_set: set, rol: str, yil_ay: str):
    """Katip yüklemesinde atama görülen SGK'ları işaretle"""
    if not sgk_set:
        return 0
    db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db"))
    conn = sqlite3.connect(db_path, check_same_thread=False)
    cur = conn.cursor()
    cur.execute(f"""
        UPDATE aylik_firma_durum
           SET bu_ay_atama_var_mi = 1, last_updated_at = ?
         WHERE yil_ay = ? AND rol = ? AND sgk IN ({','.join(['?']*len(sgk_set))})
    """, (datetime.now().isoformat(sep=' ', timespec='seconds'), yil_ay, rol, *sgk_set))
    conn.commit()
    conn.close()
    return cur.rowcount

def aylik_firma_durum_get_kesilmeyecekler(yil_ay: str) -> pd.DataFrame:
    """Bu ay fatura kesilmeyecek firmaları getir (atama hiç olmamış olanlar)"""
    db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db"))
    conn = sqlite3.connect(db_path, check_same_thread=False)
    query = """
        SELECT yil_ay, sgk, rol, firma_ad, bu_ay_atama_var_mi, first_seen_at, last_updated_at
        FROM aylik_firma_durum
        WHERE yil_ay = ? AND bu_ay_atama_var_mi = 0
        ORDER BY firma_ad, sgk
    """
    df = pd.read_sql_query(query, conn, params=[yil_ay])
    conn.close()
    return df

def faa_list_active(yil_ay: str, run_id: str | None = None) -> pd.DataFrame:
    db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db"))
    conn = sqlite3.connect(db_path, check_same_thread=False)
    q = "SELECT * FROM fatura_aylik_aday WHERE aktif_mi = 1 AND yil_ay = ?"
    params = [yil_ay]
    if run_id:
        q += " AND run_id = ?"
        params.append(run_id)
    df = pd.read_sql_query(q, conn, params=params)
    conn.close()
    return df
    conn.commit()
    conn.close()

# Uzmanlar için fonksiyonlar

def uzman_ekle(ad_soyad, tc_kimlik, isg_sinifi, maas, sigorta, benzin_maliyeti, aylik_maksimum_dakika, run_id=None):

    # Proje klasöründen tam yol al
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    try:
        c.execute('''
            INSERT INTO uzmanlar (ad_soyad, tc_kimlik, isg_sinifi, maas, sigorta, benzin_maliyeti, aylik_maksimum_dakika, run_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (ad_soyad, tc_kimlik, isg_sinifi, maas, sigorta, benzin_maliyeti, aylik_maksimum_dakika, run_id))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def uzman_guncelle(uzman_id, ad_soyad, tc_kimlik, isg_sinifi, maas, sigorta, benzin_maliyeti, aylik_maksimum_dakika):
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    try:
        c.execute('''
            UPDATE uzmanlar SET
                ad_soyad = ?,
                tc_kimlik = ?,
                isg_sinifi = ?,
                maas = ?,
                sigorta = ?,
                benzin_maliyeti = ?,
                aylik_maksimum_dakika = ?
            WHERE id = ?
        ''', (ad_soyad, tc_kimlik, isg_sinifi, maas, sigorta, benzin_maliyeti, aylik_maksimum_dakika, uzman_id))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def uzman_sil(uzman_id):
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    c.execute('DELETE FROM uzmanlar WHERE id = ?', (uzman_id,))
    conn.commit()
    conn.close()

def tum_uzmanlari_getir():
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    df = pd.read_sql_query("SELECT * FROM uzmanlar", conn)
    conn.close()
    return df


def uzman_rapor_kaydet(uzman_tc, uzman_ad, sirket, sgk, tehlike_sinifi, dakika, fiyat, run_id=None):
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    c.execute('''
        INSERT INTO uzman_kar_zarar_raporu (
            uzman_tc, uzman_ad, sirket, sgk, tehlike_sinifi, dakika, fiyat, run_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        uzman_tc, uzman_ad, sirket, sgk, tehlike_sinifi, dakika, fiyat, run_id
    ))
    conn.commit()
    conn.close()


def uzman_raporlarini_getir(tc_kimlik):
    conn = sqlite3.connect(_db_path(), check_same_thread=False)
    df = pd.read_sql_query("""
        SELECT sirket, sgk, tehlike_sinifi, dakika, fiyat, run_id, rapor_tarihi
        FROM uzman_kar_zarar_raporu
        WHERE uzman_tc = ?
        ORDER BY rapor_tarihi DESC
    """, conn, params=(tc_kimlik,))
    conn.close()
    return df



def uzman_rapor_tablosunu_temizle():
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    c.execute("DELETE FROM uzman_kar_zarar_raporu")
    conn.commit()
    conn.close()


# Hekimler için fonksiyonlar

def hekim_ekle(ad_soyad, tc_kimlik, maas, sigorta, benzin_maliyeti, aylik_maksimum_dakika, run_id=None):
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    try:
        c.execute('''
            INSERT INTO isyeri_hekimleri (ad_soyad, tc_kimlik, maas, sigorta, benzin_maliyeti, aylik_maksimum_dakika, run_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (ad_soyad, tc_kimlik, maas, sigorta, benzin_maliyeti, aylik_maksimum_dakika, run_id))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def hekim_guncelle(hekim_id, ad_soyad, tc_kimlik, maas, sigorta, benzin_maliyeti, aylik_maksimum_dakika):
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    try:
        c.execute('''
            UPDATE isyeri_hekimleri SET
                ad_soyad = ?,
                tc_kimlik = ?,
                maas = ?,
                sigorta = ?,
                benzin_maliyeti = ?,
                aylik_maksimum_dakika = ?
            WHERE id = ?
        ''', (ad_soyad, tc_kimlik, maas, sigorta, benzin_maliyeti, aylik_maksimum_dakika, hekim_id))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def hekim_sil(hekim_id):
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    c.execute('DELETE FROM isyeri_hekimleri WHERE id = ?', (hekim_id,))
    conn.commit()
    conn.close()

def tum_hekimleri_getir():
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    df = pd.read_sql_query("SELECT * FROM isyeri_hekimleri", conn)
    conn.close()
    return df   


def hekim_rapor_kaydet(hekim_tc, hekim_ad, sirket, sgk, dakika, fiyat, run_id=None):
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    c.execute('''
        INSERT INTO hekim_kar_zarar_raporu (
            hekim_tc, hekim_ad, sirket, sgk, dakika, fiyat, run_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (
        hekim_tc, hekim_ad, sirket, sgk, dakika, fiyat, run_id
    ))
    conn.commit()
    conn.close()


def hekim_raporlarini_getir(tc_kimlik):
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    df = pd.read_sql_query("""
        SELECT sirket, sgk, dakika, fiyat, run_id FROM hekim_kar_zarar_raporu
        WHERE hekim_tc = ?
        ORDER BY sirket
    """, conn, params=(tc_kimlik,))
    conn.close()
    return df


def hekim_rapor_tablosunu_temizle():
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    c.execute("DELETE FROM hekim_kar_zarar_raporu")
    conn.commit()
    conn.close()


#DSP için fonksiyonlar

def dsp_ekle(ad_soyad, tc_kimlik, maas, sigorta, benzin_maliyeti, aylik_maksimum_dakika, run_id=None):
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    try:
        c.execute('''
            INSERT INTO diger_saglik_personelleri (ad_soyad, tc_kimlik, maas, sigorta, benzin_maliyeti, aylik_maksimum_dakika, run_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (ad_soyad, tc_kimlik, maas, sigorta, benzin_maliyeti, aylik_maksimum_dakika, run_id))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def dsp_guncelle(dsp_id, ad_soyad, tc_kimlik, maas, sigorta, benzin_maliyeti, aylik_maksimum_dakika):
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    try:
        c.execute('''
            UPDATE isyeri_hekimleri SET
                ad_soyad = ?,
                tc_kimlik = ?,
                maas = ?,
                sigorta = ?,
                benzin_maliyeti = ?,
                aylik_maksimum_dakika = ?
            WHERE id = ?
        ''', (ad_soyad, tc_kimlik, maas, sigorta, benzin_maliyeti, aylik_maksimum_dakika, dsp_id))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def dsp_sil(dsp_id):
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    c.execute('DELETE FROM diger_saglik_personelleri WHERE id = ?', (dsp_id,))
    conn.commit()
    conn.close()

def tum_dspleri_getir():
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    df = pd.read_sql_query("SELECT * FROM diger_saglik_personelleri", conn)
    conn.close()
    return df   

def dsp_rapor_kaydet(dsp_tc, dsp_ad, sirket, sgk, dakika, fiyat, run_id=None):
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    c.execute('''
        INSERT INTO dsp_kar_zarar_raporu (
            dsp_tc, dsp_ad, sirket, sgk, dakika, fiyat, run_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (
        dsp_tc, dsp_ad, sirket, sgk, dakika, fiyat, run_id
    ))
    conn.commit()
    conn.close()


def dsp_raporlarini_getir(tc_kimlik):
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    df = pd.read_sql_query("""
        SELECT sirket, sgk, dakika, fiyat, run_id FROM dsp_kar_zarar_raporu
        WHERE dsp_tc = ?
        ORDER BY sirket
    """, conn, params=(tc_kimlik,))
    conn.close()
    return df


def dsp_rapor_tablosunu_temizle():
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    c.execute("DELETE FROM dsp_kar_zarar_raporu")
    conn.commit()
    conn.close()


#Firmalar için fonksiyonlar

def firmalar_tablosunu_temizle():
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.execute("DELETE FROM firmalar")
    conn.commit()
    conn.close()

def firma_kaydet(
    firma_ad, sgk_sicil_no, tehlike_sinifi, kisi_sayisi,
    bir_onceki_kisi_sayisi, kisi_sayisi_degisti_mi, tehlike_sinifi_degisti_mi,
    aylik_max_kisi_sayisi, yetkili_ad, yetkili_tel, yetkili_mail,
    atali_uzman_tc, atali_hekim_tc, atali_dsp_tc,
    lokasyon, acik_adres, hizmet_baslama, hizmet_bitis,
    isg_hizmet_baslama, isg_hizmet_bitis,
    hekim_hizmet_baslama, hekim_hizmet_bitis,
    dsp_hizmet_baslama, dsp_hizmet_bitis,
    sozlesme_onay_bekliyor_mu, atama_bekliyor_mu,
    fatura_tutari_isg, fatura_tutari_hekim, fatura_tutari_dsp,
    sabit_tibbi_tetkik_var_mi, bu_ay_atama_hic_oldu_mu=0, run_id=None
):
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.execute("""
        INSERT INTO firmalar (
            firma_ad, sgK_sicil_no, tehlike_sinifi, kisi_sayisi,
            bir_onceki_kisi_sayisi, kisi_sayisi_degisti_mi, tehlike_sinifi_degisti_mi,
            aylik_max_kisi_sayisi, yetkili_ad, yetkili_tel, yetkili_mail,
            atali_uzman_tc, atali_hekim_tc, atali_dsp_tc,
            lokasyon, acik_adres, hizmet_baslama, hizmet_bitis,
            isg_hizmet_baslama, isg_hizmet_bitis,
            hekim_hizmet_baslama, hekim_hizmet_bitis,
            dsp_hizmet_baslama, dsp_hizmet_bitis,
            sozlesme_onay_bekliyor_mu, atama_bekliyor_mu,
            fatura_tutari_isg, fatura_tutari_hekim, fatura_tutari_dsp,
            sabit_tibbi_tetkik_var_mi, bu_ay_atama_hic_oldu_mu, run_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        firma_ad, sgk_sicil_no, tehlike_sinifi, kisi_sayisi,
        bir_onceki_kisi_sayisi, kisi_sayisi_degisti_mi, tehlike_sinifi_degisti_mi,
        aylik_max_kisi_sayisi, yetkili_ad, yetkili_tel, yetkili_mail,
        atali_uzman_tc, atali_hekim_tc, atali_dsp_tc,
        lokasyon, acik_adres, hizmet_baslama, hizmet_bitis,
        isg_hizmet_baslama, isg_hizmet_bitis,
        hekim_hizmet_baslama, hekim_hizmet_bitis,
        dsp_hizmet_baslama, dsp_hizmet_bitis,
        sozlesme_onay_bekliyor_mu, atama_bekliyor_mu,
        fatura_tutari_isg, fatura_tutari_hekim, fatura_tutari_dsp,
        sabit_tibbi_tetkik_var_mi, bu_ay_atama_hic_oldu_mu, run_id
    ))
    conn.commit()
    conn.close()


def tum_firmalari_getir():
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    df = pd.read_sql_query("SELECT * FROM firmalar", conn)
    conn.close()
    return df


# ---- Firma bazlı fatura toplamları ----
def toplam_fatura_isg_by_sgk(sgk_sicil_no: str) -> float:
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    try:
        cur = conn.cursor()
        cur.execute("SELECT COALESCE(SUM(fiyat), 0) FROM uzman_kar_zarar_raporu WHERE sgk = ?", (sgk_sicil_no,))
        row = cur.fetchone()
        return float(row[0] if row and row[0] is not None else 0.0)
    finally:
        conn.close()


def toplam_fatura_hekim_by_sgk(sgk_sicil_no: str) -> float:
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COALESCE(SUM(fiyat), 0) FROM hekim_kar_zarar_raporu WHERE sgk = ?", (sgk_sicil_no,))
        row = cur.fetchone()
        return float(row[0] if row and row[0] is not None else 0.0)
    finally:
        conn.close()


# ---- Basit metaveri erişimi ----
def toplam_fatura_dsp_by_sgk(sgk_sicil_no: str) -> float:
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COALESCE(SUM(fiyat), 0) FROM dsp_kar_zarar_raporu WHERE sgk = ?", (sgk_sicil_no,))
        row = cur.fetchone()
        return float(row[0] if row and row[0] is not None else 0.0)
    finally:
        conn.close()

def get_meta(key: str):
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    c.execute("SELECT value FROM uygulama_durum WHERE key = ?", (key,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else None


def set_meta(key: str, value: str):
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)  # güvenlik için tam path
    conn = sqlite3.connect(db_path, check_same_thread=False)
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO uygulama_durum (key, value) VALUES (?, ?)", (key, value))
    conn.commit()
    conn.close()

def firmalar_fatura_toplamlarini_guncelle():
    """
    uzman/hekim/dsp rapor tablolarındaki fiyatları SGK bazında toplayıp
    firmalar.fatura_tutari_* kolonlarını GÜVENLİ şekilde (firma_id ile) günceller.
    """
    import re, pandas as pd, sqlite3, os

    def digits(s: str) -> str:
        return "".join(re.findall(r"\d", str(s))) if s is not None else ""

    def norm_sgk(x) -> str:
        d = digits(x)
        return d.lstrip('0') or '0'

    # -- DB yolunu netleştir (her sayfa aynı dosyayı kullansın)
    db_path = os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db")
    db_path = os.path.abspath(db_path)
    conn = sqlite3.connect(db_path, check_same_thread=False)

    # -- tabloları oku
    def read_df(sql):
        try:
            return pd.read_sql_query(sql, conn)
        except Exception:
            return pd.DataFrame()

    df_u = read_df("SELECT sgk, fiyat FROM uzman_kar_zarar_raporu")
    df_h = read_df("SELECT sgk, fiyat FROM hekim_kar_zarar_raporu")
    df_d = read_df("SELECT sgk, fiyat FROM dsp_kar_zarar_raporu")
    df_f = read_df("SELECT firma_id, sgK_sicil_no FROM firmalar")

    # -- SGK normalize et
    if not df_u.empty:
        df_u["_sgk"] = df_u["sgk"].astype(str).map(norm_sgk)
    if not df_h.empty:
        df_h["_sgk"] = df_h["sgk"].astype(str).map(norm_sgk)
    if not df_d.empty:
        df_d["_sgk"] = df_d["sgk"].astype(str).map(norm_sgk)
    if not df_f.empty:
        df_f["_sgk"] = df_f["sgK_sicil_no"].astype(str).map(norm_sgk)

    # -- SGK bazında toplamlar
    sums_isg   = {} if df_u.empty else df_u.groupby("_sgk")["fiyat"].sum().to_dict()
    sums_hekim = {} if df_h.empty else df_h.groupby("_sgk")["fiyat"].sum().to_dict()
    sums_dsp   = {} if df_d.empty else df_d.groupby("_sgk")["fiyat"].sum().to_dict()

    # -- firmalar için norm_sgk -> firma_id map
    sgk_to_firma_id = {} if df_f.empty else (
        df_f.dropna(subset=["_sgk"])
           .drop_duplicates("_sgk")
           .set_index("_sgk")["firma_id"]
           .to_dict()
    )

    # -- ortak SGK’lar (raporlarda geçen ve firmalarda bulunan)
    all_sgk = set(sums_isg) | set(sums_hekim) | set(sums_dsp)
    intersect = [s for s in all_sgk if s in sgk_to_firma_id]

    cur = conn.cursor()
    updated = 0
    for s in intersect:
        v_isg   = float(sums_isg.get(s, 0.0) or 0.0)
        v_hekim = float(sums_hekim.get(s, 0.0) or 0.0)
        v_dsp   = float(sums_dsp.get(s, 0.0) or 0.0)
        fid     = int(sgk_to_firma_id[s])
        cur.execute("""
            UPDATE firmalar
               SET fatura_tutari_isg = ?,
                   fatura_tutari_hekim = ?,
                   fatura_tutari_dsp = ?
             WHERE firma_id = ?
        """, (v_isg, v_hekim, v_dsp, fid))
        updated += cur.rowcount

    conn.commit()
    conn.close()

    # basit log: kaç firma güncellendiğini dön
    return {
        "rapor_sgk_sayisi": len(all_sgk),
        "firmalarda_eslesen_sgk": len(intersect),
        "guncellenen_kayit": updated
    }

def _db_path():
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db"))

def atama_kontrol_kaydet_eksikler(eksik_df: pd.DataFrame, run_id: str) -> int:
    """
    eksik_df kolonları: Firma, SGK, Rol, FaturaTutar, (opsiyonel) EslesenSozlesmeAdi
    Yalnız eksikler gönderildiği varsayılır; filtreleme yapmaz.
    """
    if eksik_df is None or eksik_df.empty:
        return 0

    df = eksik_df.copy()
    if "EslesenSozlesmeAdi" not in df.columns:
        df["EslesenSozlesmeAdi"] = ""

    df = df.rename(columns={
        "Firma": "firma",
        "SGK": "sgk",
        "Rol": "rol",
        "FaturaTutar": "fatura_tutar",
        "EslesenSozlesmeAdi": "eslesen_sozlesme_adi",
    })
    df["run_id"] = run_id

    conn = sqlite3.connect(_db_path(), check_same_thread=False)
    df.to_sql("invoice_katip_atama_kontrol", conn, if_exists="append", index=False)
    conn.close()
    return len(df)


def atama_kontrol_runlar():
    conn = sqlite3.connect(_db_path(), check_same_thread=False)
    df = pd.read_sql_query("""
        SELECT DISTINCT run_id, MIN(created_at) AS ts
        FROM invoice_katip_atama_kontrol
        GROUP BY run_id
        ORDER BY ts DESC
    """, conn)
    conn.close()
    return df

def atama_kontrol_eksikleri_getir(run_id: str):
    conn = sqlite3.connect(_db_path(), check_same_thread=False)
    df = pd.read_sql_query("""
        SELECT firma AS Firma, sgk AS SGK, rol AS Rol, fatura_tutar AS FaturaTutar,
               eslesen_sozlesme_adi AS EslesenSozlesmeAdi
        FROM invoice_katip_atama_kontrol
        WHERE run_id = ?
        ORDER BY Rol, Firma
    """, conn, params=(run_id,))
    conn.close()
    return df

def atama_kontrol_sil(run_id: str | None = None):
    conn = sqlite3.connect(_db_path(), check_same_thread=False)
    cur = conn.cursor()
    if run_id:
        cur.execute("DELETE FROM invoice_katip_atama_kontrol WHERE run_id = ?", (run_id,))
    else:
        cur.execute("DELETE FROM invoice_katip_atama_kontrol")
    conn.commit()
    conn.close()

# Kişi sayısı geçmişi fonksiyonları kaldırıldı - firmalar tablosundaki mevcut veriler kullanılıyor

def reset_tables():
    """
    Tüm tabloları temizler (verileri siler ama tablo yapısını korur)
    """
    db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db"))
    conn = sqlite3.connect(db_path, check_same_thread=False)
    cur = conn.cursor()
    
    tables = [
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
    
    try:
        for table in tables:
            cur.execute(f"DELETE FROM {table}")
        conn.commit()
        return {
            "success": True,
            "message": f"✅ Tümü tablolar temizlendi ({len(tables)} tablo)"
        }
    except Exception as e:
        conn.rollback()
        return {
            "success": False,
            "message": f"❌ Hata: {str(e)}"
        }
    finally:
        conn.close()

def reset_all_except_personnel():
    """
    Uzmanlar, İşyeri Hekimleri ve Diğer Sağlık Personeli dışındaki
    tüm tabloları temizler
    """
    db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db"))
    conn = sqlite3.connect(db_path, check_same_thread=False)
    cur = conn.cursor()
    
    # Silinecek tablolar
    tables_to_delete = [
        'uzman_kar_zarar_raporu',
        'hekim_kar_zarar_raporu',
        'dsp_kar_zarar_raporu',
        'firmalar',
        'invoice_katip_atama_kontrol',
        'uygulama_durum',
        'aylik_firma_durum',
        'fatura_aylik_aday'
    ]
    
    # Korunacak tablolar
    protected_tables = [
        'uzmanlar',
        'isyeri_hekimleri',
        'diger_saglik_personelleri'
    ]
    
    try:
        for table in tables_to_delete:
            cur.execute(f"DELETE FROM {table}")
        conn.commit()
        return {
            "success": True,
            "message": f"✅ {len(tables_to_delete)} tablo temizlendi. {len(protected_tables)} tablo korundu: {', '.join(protected_tables)}"
        }
    except Exception as e:
        conn.rollback()
        return {
            "success": False,
            "message": f"❌ Hata: {str(e)}"
        }
    finally:
        conn.close()

def reset_single_table(table_name: str):
    """
    Spesifik bir tabloyu temizler
    """
    db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "isg_uzmanlari.db"))
    conn = sqlite3.connect(db_path, check_same_thread=False)
    cur = conn.cursor()
    
    valid_tables = [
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
    
    if table_name not in valid_tables:
        return {
            "success": False,
            "message": f"❌ Tablo '{table_name}' bulunamadı. Geçerli tablolar: {valid_tables}"
        }
    
    try:
        cur.execute(f"DELETE FROM {table_name}")
        conn.commit()
        return {
            "success": True,
            "message": f"✅ '{table_name}' tablosu temizlendi"
        }
    except Exception as e:
        conn.rollback()
        return {
            "success": False,
            "message": f"❌ Hata: {str(e)}"
        }
    finally:
        conn.close()

