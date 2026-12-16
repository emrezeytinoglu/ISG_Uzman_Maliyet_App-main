import os
import time
import sqlite3
from typing import Optional, List, Dict, Any
import re

from fastapi import FastAPI, Depends, HTTPException, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from datetime import datetime
import pandas as pd

# ==== DB Fonksiyonlarını içe aktar ====
try:
    from database import (
        init_db,
        tum_firmalari_getir,
        firmalar_tablosunu_temizle,
        firma_kaydet,
        tum_uzmanlari_getir,
        tum_hekimleri_getir,
        uzman_raporlarini_getir,
        hekim_raporlarini_getir,
    )
except Exception as e:
    raise RuntimeError("database.py içe aktarılamadı. Lütfen dosya ismini ve konumunu kontrol et.") from e

# ==== Uygulama ====
app = FastAPI(title="ISG Tool API", version="1.1.0")

# CORS (dev için açık)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==== Auth ====
API_TOKEN = os.getenv("API_TOKEN")
if not API_TOKEN:
    print("[WARN] API_TOKEN set edilmemiş. Geliştirme modunda token kontrolü devre dışı.")

def require_token(authorization: Optional[str] = Header(None)):
    if not API_TOKEN:
        return True  # dev
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer token gerekli")
    token = authorization.split(" ", 1)[1]
    if token != API_TOKEN:
        raise HTTPException(status_code=403, detail="Geçersiz token")
    return True

# ==== Rate Limit (çok basit, in-memory) ====
_BUCKET: Dict[str, List[float]] = {}
MAX_CALLS = 60  # dk başına
WINDOW = 60.0

def rate_limit(request: Request):
    ip = request.client.host if request.client else "local"
    key = f"{ip}:{request.url.path}"
    now = time.time()
    bucket = _BUCKET.setdefault(key, [])
    while bucket and now - bucket[0] > WINDOW:
        bucket.pop(0)
    if len(bucket) >= MAX_CALLS:
        raise HTTPException(status_code=429, detail="Çok fazla istek. Birazdan tekrar deneyin.")
    bucket.append(now)

# app.py üstlerine ekle
TR_MAP = str.maketrans({"ı":"i","İ":"i","ş":"s","Ş":"s","ğ":"g","Ğ":"g","ç":"c","Ç":"c","ö":"o","Ö":"o","ü":"u","Ü":"u"})
def _norm(s: Optional[str]) -> str:
    return (s or "").translate(TR_MAP).lower().strip()

# ==== Yardımcılar ====
def mask_tc(tc: Optional[str]) -> Optional[str]:
    if not tc:
        return tc
    tc_str = str(tc)
    if len(tc_str) <= 4:
        return "*" * len(tc_str)
    return ("*" * (len(tc_str) - 4)) + tc_str[-4:]

def mask_tel(t: Optional[str]) -> Optional[str]:
    if not t:
        return t
    t_str = str(t)
    if len(t_str) < 2:
        return "*"
    return "*** *** **" + t_str[-2:]

def paginate(records: List[Dict[str, Any]], limit: int, offset: int):
    total = len(records)
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "rows": records[offset : offset + limit],
    }

# ==== Pydantic Modeller ====
class FirmaFilters(BaseModel):
    lokasyon: Optional[str] = None
    tehlike_sinifi: Optional[str] = None
    atali_uzman_tc: Optional[str] = None
    q: Optional[str] = Field(None, description="firma_ad üzerinde arama")

class Pagination(BaseModel):
    limit: int = Field(50, ge=1, le=200)
    offset: int = Field(0, ge=0)

class FirmaCreate(BaseModel):
    firma_ad: str
    sgk_sicil_no: str = Field(..., description="Not: DB'de şu an sgK_sicil_no kolonu var")
    tehlike_sinifi: Optional[str] = None
    kisi_sayisi: Optional[int] = 0
    bir_onceki_kisi_sayisi: Optional[int] = 0
    kisi_sayisi_degisti_mi: Optional[bool] = False
    tehlike_sinifi_degisti_mi: Optional[bool] = False
    aylik_max_kisi_sayisi: Optional[int] = 0
    yetkili_ad: Optional[str] = None
    yetkili_tel: Optional[str] = None
    yetkili_mail: Optional[str] = None
    atali_uzman_tc: Optional[str] = None
    atali_hekim_tc: Optional[str] = None
    atali_dsp_tc: Optional[str] = None
    lokasyon: Optional[str] = None
    acik_adres: Optional[str] = None
    hizmet_baslama: Optional[str] = None
    hizmet_bitis: Optional[str] = None
    isg_hizmet_baslama: Optional[str] = None
    isg_hizmet_bitis: Optional[str] = None
    hekim_hizmet_baslama: Optional[str] = None
    hekim_hizmet_bitis: Optional[str] = None
    dsp_hizmet_baslama: Optional[str] = None
    dsp_hizmet_bitis: Optional[str] = None
    sozlesme_onay_bekliyor_mu: Optional[bool] = False
    atama_bekliyor_mu: Optional[bool] = False
    fatura_tutari_isg: Optional[float] = 0.0
    fatura_tutari_hekim: Optional[float] = 0.0
    fatura_tutari_dsp: Optional[float] = 0.0

# --- gelişmiş filtreler ---
class FirmaFiltersAdvanced(BaseModel):
    lokasyon: Optional[str] = None
    tehlike_sinifi_in: Optional[List[str]] = None
    atama_bekliyor_mu: Optional[bool] = None
    sozlesme_onay_bekliyor_mu: Optional[bool] = None
    min_kisi: Optional[int] = None
    max_kisi: Optional[int] = None
    q: Optional[str] = None

class SearchQuery(BaseModel):
    q: str
    limit: int = 50
    offset: int = 0

class RecommendBody(BaseModel):
    firma_id: int
    top_n: int = 5

class ScenarioBody(BaseModel):
    firma_id: int
    uzman_id: int
    tahmini_dakika: int = 60

# ---- Read-only SQL (sadece SELECT) + Şema ----


ALLOWED_TABLES = {
    "firmalar",
    "uzmanlar",
    "isyeri_hekimleri",
    "uzman_kar_zarar_raporu",
    "hekim_kar_zarar_raporu",
}

@app.get("/tools/sql_schema")
def sql_schema(_: bool = Depends(require_token), request: Request = None):
    if request: rate_limit(request)
    import sqlite3
    conn = sqlite3.connect("isg_uzmanlari.db")
    cur = conn.cursor()
    # tablolar
    tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    schema = {}
    for t in tables:
        cols = cur.execute(f"PRAGMA table_info('{t}')").fetchall()
        schema[t] = [{"name": c[1], "type": c[2]} for c in cols]
    conn.close()
    return {"tables": schema}

@app.post("/tools/sql_select")
def sql_select(body: dict, _: bool = Depends(require_token), request: Request = None):
    """
    Güvenli read-only SELECT çalıştırır.
    - Sadece SELECT'e izin var
    - ; yasak
    - UPDATE/INSERT/DELETE/DROP/ALTER/ATTACH/PRAGMA yasak
    - FROM'daki tablolar beyaz listeyle sınırlandırılmış
    - Otomatik LIMIT 200 (yoksa)
    """
    if request: rate_limit(request)

    query = (body.get("query") or "").strip()
    params = body.get("params") or []

    qlow = query.lower()
    if not qlow.startswith("select"):
        raise HTTPException(400, "Sadece SELECT sorgularına izin var.")
    if ";" in query:
        raise HTTPException(400, "Noktalı virgül kullanılamaz.")
    if re.search(r"\b(update|insert|delete|drop|alter|attach|pragma)\b", qlow):
        raise HTTPException(400, "Yasaklı anahtar kelime.")

    # FROM/JOIN kullanılan tabloları yakala ve beyaz liste kontrolü
    tables = re.findall(r"\bfrom\s+([a-zA-Z_][\w]*)", qlow) + re.findall(r"\bjoin\s+([a-zA-Z_][\w]*)", qlow)
    for t in tables:
        if t not in ALLOWED_TABLES:
            raise HTTPException(400, f"Tabloya izin yok: {t}")

    # LIMIT zorunluluğu (yoksa ekle)
    if " limit " not in qlow:
        query += " LIMIT 200"

    conn = sqlite3.connect("isg_uzmanlari.db", check_same_thread=False)
    try:
        conn.execute("PRAGMA query_only = ON")
        rows = pd.read_sql_query(query, conn, params=params).to_dict(orient="records")
        return {"rows": rows}
    finally:
        conn.close()


# ==== Endpoints ====
@app.on_event("startup")
def _startup():
    try:
        init_db()
    except Exception as e:
        print("[ERROR] init_db başarısız:", e)

@app.get("/health")
def health():
    return {"ok": True, "version": app.version}

@app.get("/tools/get_counts")
def get_counts(_: bool = Depends(require_token), request: Request = None):
    if request: rate_limit(request)
    conn = sqlite3.connect("isg_uzmanlari.db")
    cur = conn.cursor()
    firmalar = cur.execute("SELECT COUNT(*) FROM firmalar").fetchone()[0]
    uzmanlar = cur.execute("SELECT COUNT(*) FROM uzmanlar").fetchone()[0]
    hekimler = cur.execute("SELECT COUNT(*) FROM isyeri_hekimleri").fetchone()[0]
    conn.close()
    return {"firma_sayisi": firmalar, "uzman_sayisi": uzmanlar, "hekim_sayisi": hekimler}

# ---- Özet / istatistik ----
@app.get("/tools/summary")
def summary(_: bool = Depends(require_token), request: Request = None):
    if request: rate_limit(request)
    df = tum_firmalari_getir()
    total = len(df)
    by_risk = df["tehlike_sinifi"].fillna("Bilinmiyor").value_counts().to_dict()
    atama_bekleyen = int(df.get("atama_bekliyor_mu", []).fillna(0).astype(int).sum()) if "atama_bekliyor_mu" in df.columns else 0
    sozlesme_onay = int(df.get("sozlesme_onay_bekliyor_mu", []).fillna(0).astype(int).sum()) if "sozlesme_onay_bekliyor_mu" in df.columns else 0
    kisi = df.get("kisi_sayisi")
    kisi_avg = float(kisi.mean()) if kisi is not None else 0.0
    kisi_med = float(kisi.median()) if kisi is not None else 0.0
    return {
        "firma_sayisi": total,
        "risk_dagilimi": by_risk,
        "atama_bekleyen_firma": atama_bekleyen,
        "sozlesme_onay_bekleyen_firma": sozlesme_onay,
        "kisi_sayisi_ortalama": round(kisi_avg, 2),
        "kisi_sayisi_medyan": round(kisi_med, 2),
    }

# ---- Basit listeleme ----
@app.post("/tools/list_firmalar")
def list_firmalar(filters: FirmaFilters, page: Pagination = Depends(), _: bool = Depends(require_token), request: Request = None):
    if request: rate_limit(request)
    df = tum_firmalari_getir()
    if filters.lokasyon:
        df = df[df["lokasyon"].fillna("").str.contains(filters.lokasyon, case=False)]
    if filters.tehlike_sinifi:
        df = df[df["tehlike_sinifi"] == filters.tehlike_sinifi]
    if filters.atali_uzman_tc:
        df = df[df["atali_uzman_tc"] == filters.atali_uzman_tc]
    if filters.q:
        q = filters.q.lower()
        df = df[df["firma_ad"].fillna("").str.lower().str.contains(q)]
    cols_keep = [c for c in df.columns if c not in ("acik_adres",)]
    df = df[cols_keep].copy()
    if "atali_uzman_tc" in df.columns:
        df["atali_uzman_tc"] = df["atali_uzman_tc"].apply(mask_tc)
    if "yetkili_tel" in df.columns:
        df["yetkili_tel"] = df["yetkili_tel"].apply(mask_tel)
    records = df.to_dict(orient="records")
    return paginate(records, page.limit, page.offset)

# ---- Gelişmiş listeleme ----
@app.post("/tools/list_firmalar_v2")
def list_firmalar_v2(filters: FirmaFiltersAdvanced, page: Pagination = Depends(),
                     _: bool = Depends(require_token), request: Request = None):
    if request: rate_limit(request)
    df = tum_firmalari_getir()

    if filters.lokasyon:
        df = df[df["lokasyon"].fillna("").str.contains(filters.lokasyon, case=False)]
    if filters.tehlike_sinifi_in:
        df = df[df["tehlike_sinifi"].isin(filters.tehlike_sinifi_in)]
    if filters.atama_bekliyor_mu is not None and "atama_bekliyor_mu" in df.columns:
        df = df[df["atama_bekliyor_mu"].fillna(0).astype(int) == int(filters.atama_bekliyor_mu)]
    if filters.sozlesme_onay_bekliyor_mu is not None and "sozlesme_onay_bekliyor_mu" in df.columns:
        df = df[df["sozlesme_onay_bekliyor_mu"].fillna(0).astype(int) == int(filters.sozlesme_onay_bekliyor_mu)]
    if filters.min_kisi is not None and "kisi_sayisi" in df.columns:
        df = df[df["kisi_sayisi"].fillna(0).astype(int) >= filters.min_kisi]
    if filters.max_kisi is not None and "kisi_sayisi" in df.columns:
        df = df[df["kisi_sayisi"].fillna(10**9).astype(int) <= filters.max_kisi]
    if filters.q:
        q = filters.q.lower()
        masks = []
        if "firma_ad" in df.columns: masks.append(df["firma_ad"].fillna("").str.lower().str.contains(q))
        if "sgK_sicil_no" in df.columns: masks.append(df["sgK_sicil_no"].fillna("").str.lower().str.contains(q))
        if masks:
            m = masks[0]
            for mm in masks[1:]:
                m = m | mm
            df = df[m]

    if "atali_uzman_tc" in df.columns:
        df["atali_uzman_tc"] = df["atali_uzman_tc"].apply(mask_tc)
    if "yetkili_tel" in df.columns:
        df["yetkili_tel"] = df["yetkili_tel"].apply(mask_tel)
    cols_keep = [c for c in df.columns if c not in ("acik_adres",)]
    df = df[cols_keep]

    records = df.to_dict(orient="records")
    return paginate(records, page.limit, page.offset)

# ---- Firma detay ----
@app.get("/tools/get_firma/{firma_id}")
def get_firma(firma_id: int, _: bool = Depends(require_token), request: Request = None):
    if request: rate_limit(request)
    df = tum_firmalari_getir()
    row = df[df["firma_id"] == firma_id]
    if row.empty:
        raise HTTPException(status_code=404, detail="Firma bulunamadı")
    rec = row.iloc[0].to_dict()
    rec["atali_uzman_tc"] = mask_tc(rec.get("atali_uzman_tc"))
    rec["yetkili_tel"] = mask_tel(rec.get("yetkili_tel"))
    return rec

# ---- Firma KPI özeti ----
@app.get("/tools/firma_summary/{firma_id}")
def firma_summary(firma_id: int, _: bool = Depends(require_token), request: Request = None):
    if request: rate_limit(request)
    df = tum_firmalari_getir()
    row = df[df["firma_id"] == firma_id]
    if row.empty: raise HTTPException(404, "Firma bulunamadı")
    rec = row.iloc[0].to_dict()
    toplam_fatura = sum(float(rec.get(k, 0) or 0) for k in ["fatura_tutari_isg", "fatura_tutari_hekim", "fatura_tutari_dsp"])
    kisi = int(rec.get("kisi_sayisi") or 0)
    risk = rec.get("tehlike_sinifi") or "Bilinmiyor"
    return {
        "firma": {"id": rec["firma_id"], "ad": rec["firma_ad"], "sgk": rec.get("sgK_sicil_no"), "lokasyon": rec.get("lokasyon"), "risk": risk, "kisi": kisi},
        "durum": {
            "atama_bekliyor_mu": int(rec.get("atama_bekliyor_mu") or 0),
            "sozlesme_onay_bekliyor_mu": int(rec.get("sozlesme_onay_bekliyor_mu") or 0)
        },
        "fatura": {"toplam": toplam_fatura,
                   "isg": float(rec.get("fatura_tutari_isg") or 0),
                   "hekim": float(rec.get("fatura_tutari_hekim") or 0),
                   "dsp": float(rec.get("fatura_tutari_dsp") or 0)}
    }

# ---- Arama ----
@app.post("/tools/search")
def search(q: SearchQuery, _: bool = Depends(require_token), request: Request = None):
    if request: rate_limit(request)
    df = tum_firmalari_getir()
    ql = q.q.lower().strip()
    if not ql:
        return paginate([], q.limit, q.offset)
    mask = False
    for col in ["firma_ad", "sgK_sicil_no", "lokasyon", "yetkili_ad"]:
        if col in df.columns:
            mask = mask | df[col].fillna("").str.lower().str.contains(ql)
    out = df[mask].copy()
    if "atali_uzman_tc" in out.columns: out["atali_uzman_tc"] = out["atali_uzman_tc"].apply(mask_tc)
    if "yetkili_tel" in out.columns: out["yetkili_tel"] = out["yetkili_tel"].apply(mask_tel)
    cols_keep = [c for c in out.columns if c not in ("acik_adres",)]
    records = out[cols_keep].to_dict(orient="records")
    return paginate(records, q.limit, q.offset)

# ---- Create Firma ----
@app.post("/tools/create_firma")
def create_firma(payload: FirmaCreate, _: bool = Depends(require_token), request: Request = None):
    if request: rate_limit(request)
    try:
        firma_kaydet(
            payload.firma_ad, payload.sgk_sicil_no, payload.tehlike_sinifi, payload.kisi_sayisi,
            payload.bir_onceki_kisi_sayisi, int(bool(payload.kisi_sayisi_degisti_mi)),
            int(bool(payload.tehlike_sinifi_degisti_mi)), payload.aylik_max_kisi_sayisi,
            payload.yetkili_ad, payload.yetkili_tel, payload.yetkili_mail,
            payload.atali_uzman_tc, payload.atali_hekim_tc,
            payload.atali_dsp_tc, payload.lokasyon, payload.acik_adres, payload.hizmet_baslama,
            payload.hizmet_bitis, payload.isg_hizmet_baslama, payload.isg_hizmet_bitis,
            payload.hekim_hizmet_baslama, payload.hekim_hizmet_bitis,
            payload.dsp_hizmet_baslama, payload.dsp_hizmet_bitis,
            int(bool(payload.sozlesme_onay_bekliyor_mu)), int(bool(payload.atama_bekliyor_mu)),
            payload.fatura_tutari_isg, payload.fatura_tutari_hekim, payload.fatura_tutari_dsp,
        )
        return {"ok": True}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Firma oluşturulamadı: {e}")

# ---- Uzman / Hekim listeleri ----
@app.get("/tools/list_uzmanlar")
def list_uzmanlar(page: Pagination = Depends(), _: bool = Depends(require_token), request: Request = None):
    if request: rate_limit(request)
    df = tum_uzmanlari_getir()
    if "tc_kimlik" in df.columns:
        df["tc_kimlik"] = df["tc_kimlik"].apply(mask_tc)
    records = df.to_dict(orient="records")
    return paginate(records, page.limit, page.offset)

@app.get("/tools/list_hekimler")
def list_hekimler(page: Pagination = Depends(), _: bool = Depends(require_token), request: Request = None):
    if request: rate_limit(request)
    df = tum_hekimleri_getir()
    if "tc_kimlik" in df.columns:
        df["tc_kimlik"] = df["tc_kimlik"].apply(mask_tc)
    records = df.to_dict(orient="records")
    return paginate(records, page.limit, page.offset)

# ---- Raporlar ----
@app.get("/tools/uzman_raporu/{tc_kimlik}")
def get_uzman_raporu(tc_kimlik: str, page: Pagination = Depends(), _: bool = Depends(require_token), request: Request = None):
    if request: rate_limit(request)
    df = uzman_raporlarini_getir(tc_kimlik)
    records = df.to_dict(orient="records")
    return paginate(records, page.limit, page.offset)

# --- Smart: Uzman raporu (ad veya TC) ---
@app.get("/tools/uzman_raporu_smart")
def uzman_raporu_smart(
    tc_kimlik: Optional[str] = None,
    ad: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    _: bool = Depends(require_token),
    request: Request = None
):
    if request: rate_limit(request)
    # 1) TC verilmişse direkt
    if tc_kimlik:
        df = uzman_raporlarini_getir(tc_kimlik)
        return paginate(df.to_dict(orient="records"), limit, offset)

    # 2) İsimle çöz
    if ad:
        u = tum_uzmanlari_getir().copy()
        u["__name_n"] = u["ad_soyad"].fillna("").apply(_norm)
        matches = u[u["__name_n"].str.contains(_norm(ad))]
        if matches.empty:
            return {"not_found": True, "query": ad}
        if len(matches) > 1:
            cand = matches[["id","ad_soyad","tc_kimlik","isg_sinifi"]].copy()
            cand["tc_mask"] = cand["tc_kimlik"].apply(mask_tc)
            return {
                "need_disambiguation": True,
                "candidates": cand[["id","ad_soyad","tc_mask","isg_sinifi"]].to_dict(orient="records")
            }
        tc = matches.iloc[0]["tc_kimlik"]
        df = uzman_raporlarini_getir(tc)
        return paginate(df.to_dict(orient="records"), limit, offset)

    raise HTTPException(400, "tc_kimlik veya ad parametresi zorunlu.")


@app.get("/tools/hekim_raporu/{tc_kimlik}")
def get_hekim_raporu(tc_kimlik: str, page: Pagination = Depends(), _: bool = Depends(require_token), request: Request = None):
    if request: rate_limit(request)
    df = hekim_raporlarini_getir(tc_kimlik)
    records = df.to_dict(orient="records")
    return paginate(records, page.limit, page.offset)

# --- Smart: Hekim raporu (ad veya TC) ---
@app.get("/tools/hekim_raporu_smart")
def hekim_raporu_smart(
    tc_kimlik: Optional[str] = None,
    ad: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    _: bool = Depends(require_token),
    request: Request = None
):
    if request: rate_limit(request)
    if tc_kimlik:
        df = hekim_raporlarini_getir(tc_kimlik)
        return paginate(df.to_dict(orient="records"), limit, offset)

    if ad:
        h = tum_hekimleri_getir().copy()
        h["__name_n"] = h["ad_soyad"].fillna("").apply(_norm)
        matches = h[h["__name_n"].str.contains(_norm(ad))]
        if matches.empty:
            return {"not_found": True, "query": ad}
        if len(matches) > 1:
            cand = matches[["id","ad_soyad","tc_kimlik"]].copy()
            cand["tc_mask"] = cand["tc_kimlik"].apply(mask_tc)
            return {
                "need_disambiguation": True,
                "candidates": cand[["id","ad_soyad","tc_mask"]].to_dict(orient="records")
            }
        tc = matches.iloc[0]["tc_kimlik"]
        df = hekim_raporlarini_getir(tc)
        return paginate(df.to_dict(orient="records"), limit, offset)

    raise HTTPException(400, "tc_kimlik veya ad parametresi zorunlu.")


# ---- Uzman kapasite / kullanım ----
@app.get("/tools/uzman_kapasite")
def uzman_kapasite(_: bool = Depends(require_token), request: Request = None):
    if request: rate_limit(request)
    u = tum_uzmanlari_getir()
    conn = sqlite3.connect("isg_uzmanlari.db")
    df_rep = pd.read_sql_query("""
        SELECT uzman_tc, SUM(dakika) AS toplam_dakika
        FROM uzman_kar_zarar_raporu
        GROUP BY uzman_tc
    """, conn)
    conn.close()
    u = u.merge(df_rep, left_on="tc_kimlik", right_on="uzman_tc", how="left")
    u["toplam_dakika"] = u["toplam_dakika"].fillna(0).astype(int)
    u["aylik_maksimum_dakika"] = u["aylik_maksimum_dakika"].fillna(0).astype(int)
    u["kalan_dakika"] = (u["aylik_maksimum_dakika"] - u["toplam_dakika"]).clip(lower=0)
    records = u[["id","ad_soyad","tc_kimlik","isg_sinifi","aylik_maksimum_dakika","toplam_dakika","kalan_dakika"]].to_dict(orient="records")
    for r in records: r["tc_kimlik"] = mask_tc(r["tc_kimlik"])
    return {"rows": records}

# ---- Atama önerisi (heuristic) ----
@app.post("/tools/recommend_assignment")
def recommend_assignment(body: RecommendBody, _: bool = Depends(require_token), request: Request = None):
    if request: rate_limit(request)
    firmalar = tum_firmalari_getir()
    f = firmalar[firmalar["firma_id"] == body.firma_id]
    if f.empty: raise HTTPException(404, "Firma bulunamadı")
    f = f.iloc[0]
    cap = uzman_kapasite(_)
    rows = cap["rows"]
    loc = (f.get("lokasyon") or "").strip().lower()
    risk = (f.get("tehlike_sinifi") or "").strip().lower()
    scored = []
    for r in rows:
        s = 0
        denom = max(1, (r["aylik_maksimum_dakika"] or 1))
        s += (r["kalan_dakika"] or 0) / denom * 60
        if loc and loc in (f.get("lokasyon") or "").lower():
            s += 15
        if risk and (r.get("isg_sinifi") or "").strip().lower() in [risk, "a", "b", "c"]:
            s += 10
        scored.append({**r, "score": round(s, 2)})
    scored.sort(key=lambda x: x["score"], reverse=True)
    return {"firma": {"id": int(f["firma_id"]), "ad": f["firma_ad"]}, "candidates": scored[:body.top_n]}

# ---- Atama senaryosu (etki analizi) ----
@app.post("/tools/assignment_scenario")
def assignment_scenario(body: ScenarioBody, _: bool = Depends(require_token), request: Request = None):
    if request: rate_limit(request)
    f = tum_firmalari_getir()
    firm = f[f["firma_id"] == body.firma_id]
    if firm.empty: raise HTTPException(404, "Firma bulunamadı")
    firm = firm.iloc[0].to_dict()
    u = tum_uzmanlari_getir()
    uz = u[u["id"] == body.uzman_id]
    if uz.empty: raise HTTPException(404, "Uzman bulunamadı")
    uz = uz.iloc[0].to_dict()
    cap = uzman_kapasite(_)
    row = next((r for r in cap["rows"] if r["id"] == body.uzman_id), None)
    if not row: raise HTTPException(400, "Kapasite bilgisi bulunamadı")
    kalan = int(row["kalan_dakika"])
    after = max(0, kalan - int(body.tahmini_dakika))
    maxd = max(1, int(row["aylik_maksimum_dakika"]))
    utilization_before = 1 - (kalan / maxd)
    utilization_after  = 1 - (after / maxd)
    return {
        "firma": {"id": firm["firma_id"], "ad": firm["firma_ad"], "risk": firm.get("tehlike_sinifi"), "lokasyon": firm.get("lokasyon")},
        "uzman": {"id": uz["id"], "ad": uz["ad_soyad"], "sinif": uz.get("isg_sinifi")},
        "etki": {
            "tahmini_dakika": body.tahmini_dakika,
            "kalan_once": kalan,
            "kalan_sonra": after,
            "kullanim_once": round(utilization_before*100,1),
            "kullanim_sonra": round(utilization_after*100,1),
        },
        "yorum": "Kalan dakika negatif olmazsa uygun; lokasyon ve sınıf uyumu artı puandır."
    }

# ---- Admin: temizle ----
@app.post("/admin/firmalar/temizle")
def admin_firmalar_temizle(confirm: str, _: bool = Depends(require_token), request: Request = None):
    if request: rate_limit(request)
    if confirm != "EVET_SILIYORUM":
        raise HTTPException(status_code=400, detail="Onay metni hatalı")
    firmalar_tablosunu_temizle()
    return {"ok": True}

# ==== OpenAI Tools (Function-calling) şeması ====
OPENAI_TOOLS_SPEC = [
    {
        "type": "function",
        "function": {
            "name": "get_counts",
            "description": "Firma/uzman/hekim sayıları özetini döndürür.",
            "parameters": {"type": "object", "properties": {}}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "summary",
            "description": "Firma verileri için genel özet ve istatistikler.",
            "parameters": {"type": "object", "properties": {}}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_firmalar",
            "description": "Basit filtrelerle firma listesi (maskeli).",
            "parameters": {
                "type": "object",
                "properties": {
                    "filters": {
                        "type": "object",
                        "properties": {
                            "lokasyon": {"type": "string"},
                            "tehlike_sinifi": {"type": "string"},
                            "atali_uzman_tc": {"type": "string"},
                            "q": {"type": "string"}
                        }
                    },
                    "limit": {"type": "integer", "minimum": 1, "maximum": 200},
                    "offset": {"type": "integer", "minimum": 0}
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_firmalar_v2",
            "description": "Gelişmiş filtrelerle firma listesi.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filters": {
                        "type": "object",
                        "properties": {
                            "lokasyon": {"type": "string"},
                            "tehlike_sinifi_in": {"type": "array", "items": {"type": "string"}},
                            "atama_bekliyor_mu": {"type": "boolean"},
                            "sozlesme_onay_bekliyor_mu": {"type": "boolean"},
                            "min_kisi": {"type": "integer"},
                            "max_kisi": {"type": "integer"},
                            "q": {"type": "string"}
                        }
                    },
                    "limit": {"type": "integer", "minimum": 1, "maximum": 200},
                    "offset": {"type": "integer", "minimum": 0}
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_firma",
            "description": "Firma detayını getirir (firma_id).",
            "parameters": {"type": "object", "properties": {"firma_id": {"type": "integer"}}, "required": ["firma_id"]}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "firma_summary",
            "description": "Firma KPI ve durum özeti.",
            "parameters": {"type": "object", "properties": {"firma_id": {"type": "integer"}}, "required": ["firma_id"]}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search",
            "description": "Serbest arama (firma adı/SGK/lokasyon).",
            "parameters": {"type": "object", "properties": {"q": {"type": "string"}, "limit": {"type": "integer"}, "offset": {"type": "integer"}}}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "uzman_kapasite",
            "description": "Uzman kapasite ve kullanım listesi.",
            "parameters": {"type": "object", "properties": {}}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "recommend_assignment",
            "description": "Belirli firma için uzman öner.",
            "parameters": {"type": "object", "properties": {"firma_id": {"type": "integer"}, "top_n": {"type": "integer"}}, "required": ["firma_id"]}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "assignment_scenario",
            "description": "Atama etki analizi.",
            "parameters": {"type": "object", "properties": {"firma_id": {"type": "integer"}, "uzman_id": {"type": "integer"}, "tahmini_dakika": {"type": "integer"}}, "required": ["firma_id","uzman_id"]}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_uzman_raporu",
            "description": "Belirli bir uzmanın kar/zarar raporlarını döndür (sayfalı).",
            "parameters": {
                "type": "object",
                "properties": {
                    "tc_kimlik": {"type": "string"},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 200},
                    "offset": {"type": "integer", "minimum": 0}
                },
                "required": ["tc_kimlik"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_hekim_raporu",
            "description": "Belirli bir işyeri hekiminin kar/zarar raporlarını döndür (sayfalı).",
            "parameters": {
                "type": "object",
                "properties": {
                    "tc_kimlik": {"type": "string"},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 200},
                    "offset": {"type": "integer", "minimum": 0}
                },
                "required": ["tc_kimlik"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "uzman_raporu_smart",
            "description": "Uzmanın kar/zarar raporunu AD veya TC ile getirir. Çok eşleşme varsa adayları döndürür.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ad": {"type": "string"},
                    "tc_kimlik": {"type": "string"},
                    "limit": {"type": "integer"},
                    "offset": {"type": "integer"}
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "hekim_raporu_smart",
            "description": "Hekimin kar/zarar raporunu AD veya TC ile getirir. Çok eşleşme varsa adayları döndürür.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ad": {"type": "string"},
                    "tc_kimlik": {"type": "string"},
                    "limit": {"type": "integer"},
                    "offset": {"type": "integer"}
                }
            }
        }
    },
    {
        "type":"function",
        "function":{
            "name":"sql_schema",
            "description":"Veritabanı tablo ve kolon şemasını döndürür.",
            "parameters":{"type":"object","properties":{}}
        }
    },
    {
        "type":"function",
        "function":{
            "name":"sql_select",
            "description":"Read-only SELECT çalıştır (yalnızca beyaz listedeki tablolardan). LIMIT 200 uygulanır.",
            "parameters":{
                "type":"object",
                "properties":{
                    "query":{"type":"string"},
                    "params":{"type":"array","items":{"type":"string"}}
                },
                "required":["query"]
            }
        }
    }
]

@app.get("/openai-tools-spec")
def tools_spec(_: bool = Depends(require_token)):
    return OPENAI_TOOLS_SPEC
