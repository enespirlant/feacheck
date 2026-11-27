"""Belirsizlik bandı kalibrasyonu: tam çözümü bilinen parametrik vaka ailesi.

Amaç bir sayı üretmek: "aracın bildirdiği sayısal belirsizlik bandı, tam çözümlü N vakanın kaçında gerçek hatayı
kapsıyor?" (ASME V&V 20 / ITTC yaklaşımı: GCI ~%95 kapsama hedefler). Yalnız tam çözümler kullanılır; yaklaşık
referansların (Kt eğrisi, kiriş teorisi) hatası sayısal değil model biçimi hatasıdır ve kalibrasyonu bozar.

Aileler (hepsi doğrusal elastik, E = 200 GPa, ν = 0,3; geometri cadquery ile üretilir, sınır şartı yüzleri
merkez/alanla seçilir):
  - Lamé kalın silindir, iç basınç, açık uç (çeyrek model, iki simetri düzlemi + taban)
  - Lamé kalın küre, iç basınç (sekizde bir model, üç simetri düzlemi)
  - Dolu ve içi boş mil burulması (bir uç ankastre, diğer uca moment)
"""
from __future__ import annotations

import math
from pathlib import Path

from . import kiyas as K

E, NU = 200000.0, 0.3


def _ref_lame(p):
    ri, ro, P = p["ri"], p["ro"], p["p"]
    st = P * (ro ** 2 + ri ** 2) / (ro ** 2 - ri ** 2)
    sr = -P
    return {"gerilme": math.sqrt(st * st + sr * sr - st * sr), "deformasyon": None, "tol": 3.0,
            "formul": "Lamé silindir, açık uç", "kaynak": "tam çözüm"}


def _ref_kure(p):
    ri, ro, P = p["ri"], p["ro"], p["p"]
    st = P * (ro ** 3 + 2 * ri ** 3) / (2 * (ro ** 3 - ri ** 3))
    return {"gerilme": st + P, "deformasyon": None, "tol": 3.0, "formul": "Lamé küre", "kaynak": "tam çözüm"}


def _ref_burulma(p):
    D, d, T = p["D"], p.get("d", 0.0), p["T"]
    tau = 16 * T * D / (math.pi * (D ** 4 - d ** 4))
    return {"gerilme": math.sqrt(3) * tau, "deformasyon": None, "tol": 3.0,
            "formul": "Saint-Venant burulması (dairesel/halka kesit)", "kaynak": "tam çözüm"}


# ad: (aile, ölçüler)
VAKALAR = {
    "KAL_silindir_ince": ("silindir", {"ri": 40.0, "ro": 50.0, "L": 20.0, "p": 50.0}),
    "KAL_silindir_orta": ("silindir", {"ri": 30.0, "ro": 60.0, "L": 20.0, "p": 100.0}),
    "KAL_silindir_kalin": ("silindir", {"ri": 20.0, "ro": 80.0, "L": 20.0, "p": 100.0}),
    "KAL_kure_ince": ("kure", {"ri": 40.0, "ro": 50.0, "p": 50.0}),
    "KAL_kure_kalin": ("kure", {"ri": 25.0, "ro": 75.0, "p": 100.0}),
    "KAL_mil_dolu_ince": ("mil", {"D": 10.0, "L": 80.0, "T": 10000.0}),
    "KAL_mil_dolu_kalin": ("mil", {"D": 40.0, "L": 120.0, "T": 500000.0}),
    "KAL_mil_boru_kalin": ("mil", {"D": 40.0, "d": 20.0, "L": 120.0, "T": 400000.0}),
    "KAL_mil_boru_ince": ("mil", {"D": 40.0, "d": 34.0, "L": 120.0, "T": 200000.0}),
}
_REF = {"silindir": _ref_lame, "kure": _ref_kure, "mil": _ref_burulma}


def _geom(aile, p):
    import cadquery as cq
    if aile == "silindir":
        ri, ro, L = p["ri"], p["ro"], p["L"]
        return (cq.Workplane("XY").moveTo(ri, 0).lineTo(ro, 0)
                .threePointArc((ro / math.sqrt(2), ro / math.sqrt(2)), (0, ro)).lineTo(0, ri)
                .threePointArc((ri / math.sqrt(2), ri / math.sqrt(2)), (ri, 0)).close().extrude(L))
    if aile == "kure":
        ri, ro = p["ri"], p["ro"]
        return (cq.Workplane("XY").sphere(ro).cut(cq.Workplane("XY").sphere(ri))
                .intersect(cq.Workplane("XY").box(ro, ro, ro, centered=False)))
    w = cq.Workplane("XY").circle(p["D"] / 2)
    if p.get("d"):
        w = w.circle(p["d"] / 2)
    return w.extrude(p["L"])


def _bcs(aile, p, shape):
    """Sınır şartları kiyas.SINIR_SARTLARI biçiminde; yüz merkezleri/alanları üretilen geometriden ölçülür."""
    faces = [(f.geomType(), f.Area(), f.Center()) for f in shape.val().Faces()]
    r3 = lambda c: (round(c.x, 4), round(c.y, 4), round(c.z, 4))  # noqa: E731
    out = []
    if aile in ("silindir", "kure"):
        ri = p["ri"]
        inner = min((f for f in faces if f[0] in ("CYLINDER", "SPHERE")),
                    key=lambda f: math.hypot(f[2].x, f[2].y) if aile == "silindir" else f[2].Length)
        out.append(("Pressure", r3(inner[2]), round(inner[1], 3), p["p"], None))
        for t, a, c in faces:
            # silindirde üst uç serbest (açık uç, σz = 0): yalnız z = 0 tabanı ve iki simetri düzlemi
            if t == "PLANE" and not (aile == "silindir" and abs(c.z - p["L"]) < 1e-6):
                out.append(("Frictionless", r3(c), round(a, 3), None, None))
        return out
    for t, a, c in faces:
        if t == "PLANE" and abs(c.z) < 1e-6:
            out.append(("Fixed", r3(c), round(a, 3), None, None))
        elif t == "PLANE" and abs(c.z - p["L"]) < 1e-6:
            out.append(("Moment", r3(c), round(a, 3), p["T"], "z"))
    return out


def register() -> list[str]:
    """Vakaları kiyas.KIYASLAR ve SINIR_SARTLARI'na ekler (cadquery gerekir); eklenen adları döndürür."""
    for ad, (aile, p) in VAKALAR.items():
        if ad in K.KIYASLAR:
            continue
        shape = _geom(aile, p)
        K.KIYASLAR[ad] = {"olcu": p, "aciklama": f"Kalibrasyon: {aile} {p}", "ref": _REF[aile]}
        K.SINIR_SARTLARI[ad] = _bcs(aile, p, shape)
    return list(VAKALAR)


def hazirla(home) -> list[str]:
    import cadquery as cq
    register()
    out = Path(home) / "parts"
    out.mkdir(parents=True, exist_ok=True)
    for ad, (aile, p) in VAKALAR.items():
        cq.exporters.export(_geom(aile, p), str(out / f"{ad}.step"))
    return list(VAKALAR)


def kapsama(results: list[dict], names=None) -> dict:
    """Her tam çözümlü vaka için: hata, bildirilen U (GCI ile güvenilir LSR'nin büyüğü), kapsıyor mu, tasarım
    değeri referansın üstünde mi. names verilmezse KAL_ vakaları ve K1/K2/K6/K7 (tam çözümler)."""
    names = names or (list(VAKALAR) + ["K1_Lame", "K2_NAFEMS_LE1", "K6_Lame_kure", "K7_burulma"])
    son = {}
    for r in results:
        for ad in names:
            if ad.lower() in str(r.get("model", "")).lower() and r.get("timestamp", "") >= son.get(ad, {}).get(
                    "timestamp", ""):
                son[ad] = r
    rows = []
    for ad in names:
        r = son.get(ad)
        if r is None or ad not in K.KIYASLAR:
            continue
        ref = K.referans(ad)["gerilme"]
        ds = r.get("design_stress") or {}
        fine = ds.get("fine_mesh_mpa")
        if fine is None:
            rows.append({"ad": ad, "ref": ref, "fea": None})
            continue
        q = (r.get("quantities") or {}).get(ds.get("source") or "") or {}
        lsr = q.get("lsr") or {}
        g = ds.get("gci_pct") or 0.0
        U = max(g, lsr.get("U_pct") or 0.0) if lsr.get("reliable") else g
        err = 100 * (fine - ref) / ref
        rows.append({"ad": ad, "ref": ref, "fea": fine, "hata_pct": err, "gci_pct": g, "U_pct": U,
                     "kapsar": abs(err) <= U, "ihtiyatli": (ds.get("value_mpa") or 0) >= ref,
                     "oran": abs(err) / U if U > 0 else math.inf})
    ok = [x for x in rows if x.get("fea") is not None]
    return {"rows": rows, "n": len(ok), "kapsanan": sum(1 for x in ok if x["kapsar"]),
            "ihtiyatli": sum(1 for x in ok if x["ihtiyatli"]),
            "max_hata_pct": max((abs(x["hata_pct"]) for x in ok), default=None)}
