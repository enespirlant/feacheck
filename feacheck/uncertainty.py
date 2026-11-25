"""Belirsizlik bütçesi: mesh belirsizliğine (GCI) giriş belirsizliklerini ekler.

Kaynaklar bağımsız varsayılır ve kareleri toplamının kökü (RSS) alınır; ASME V&V 20-2009'daki
u_val = √(u_num² + u_input² + u_D²) birleşimiyle aynı yaklaşım. Hepsi yüzde (bağıl) olarak taşınır.

Doğrusal statik, kuvvet yüklü, tek malzemeli modelde:
  - gerilme yükle doğru orantılı → yük toleransı gerilmeye birebir geçer,
  - gerilme E'den bağımsızdır (ν'ye zayıf bağlı) → E toleransı yalnız deformasyona geçer (δ ∝ 1/E),
  - emniyet katsayısı Sy/σ → akma toleransı ile gerilme belirsizliği birleşir.
Deplasman yüklü modelde gerilme E ile orantılı olur; bu durum burada kapsanmaz (rapor notunda yazılır).
"""
from __future__ import annotations

import math

KEYS = {"yuk_toleransi": "load", "akma_toleransi": "yield", "e_toleransi": "E"}


def _rss(parts: list[float]) -> float:
    return math.sqrt(sum(p * p for p in parts))


def budget(res: dict, tol: dict) -> dict | None:
    """res: evaluate() sonucu; tol: {"load": %, "yield": %, "E": %} (verilmeyen 0).

    Tasarım gerilmesi yoksa (tekil ya da yakınsamamış) None: GCI'si olmayan bir değerin bütçesi çıkarılmaz."""
    ds = res.get("design_stress") or {}
    g = ds.get("gci_pct")
    fine = ds.get("fine_mesh_mpa")
    if g is None or not fine:
        return None
    u_load, u_y, u_e = (abs(float(tol.get(k) or 0)) for k in ("load", "yield", "E"))
    # İki sayısal tahmin varsa ihtiyatlı olan: LSR yalnız kendi güvenilir saydığı uydurmada (Fs = 1,25) kullanılır.
    lsr = ((res.get("quantities") or {}).get(ds.get("source") or "") or {}).get("lsr") or {}
    mesh_lbl, mesh_u = "Mesh (GCI)", float(g)
    if lsr.get("reliable") and (lsr.get("U_pct") or 0) > mesh_u:
        mesh_lbl, mesh_u = "Mesh (LSR; GCI'den büyük)", float(lsr["U_pct"])
    rows = [(mesh_lbl, mesh_u)] + ([("Yük toleransı", u_load)] if u_load else [])
    u_s = _rss([r[1] for r in rows])
    out = {"stress": {"rows": rows, "total_pct": round(u_s, 3), "fine_mpa": fine,
                      "low_mpa": round(fine * (1 - u_s / 100), 3), "high_mpa": round(fine * (1 + u_s / 100), 3)},
           "inputs": {"load": u_load, "yield": u_y, "E": u_e}}
    sy = (res.get("settings") or {}).get("yield_mpa")
    if sy:
        u_sf = _rss([u_s, u_y])
        sf = float(sy) / fine
        out["safety_factor"] = {"rows": [("Gerilme (üstteki toplam)", round(u_s, 3))] + ([("Akma toleransı", u_y)] if u_y else []),
                                "total_pct": round(u_sf, 3), "nominal": round(sf, 3),
                                "low": round(sf * (1 - u_sf / 100), 3)}
    dq = (res.get("quantities") or {}).get("max_deformation") or {}
    gd = (dq.get("gci") or {}).get("gci_fine_pct")
    dv = (dq.get("values") or [None])[-1]
    if gd is not None and dv:
        drows = [("Mesh (GCI)", float(gd))] + [(n, v) for n, v in (("Yük toleransı", u_load), ("E toleransı", u_e)) if v]
        u_d = _rss([r[1] for r in drows])
        out["deformation"] = {"rows": drows, "total_pct": round(u_d, 3), "fine_mm": dv,
                              "low_mm": dv * (1 - u_d / 100), "high_mm": dv * (1 + u_d / 100)}
    # Hangi kaynak baskın? Kullanıcıya "mesh'i inceltmek işe yarar mı" sorusunun cevabı.
    dom = max(rows, key=lambda r: r[1])
    out["dominant"] = dom[0]
    return out


def attach(res: dict, hc: dict | None) -> None:
    """elhesap.yaml girişindeki yuk_toleransi / akma_toleransi / e_toleransi (%) ile bütçeyi ekler.

    Giriş toleransı hiç verilmemişse yalnız mesh payı vardır; o zaman ayrı bir bölüm eklemek bilgi katmaz."""
    if not hc:
        return
    tol = {v: hc.get(k) for k, v in KEYS.items() if hc.get(k) is not None}
    if not tol:
        return
    try:
        tol = {k: float(v) for k, v in tol.items()}
    except (TypeError, ValueError) as e:
        res.setdefault("warnings", []).append(f"elhesap.yaml '{hc.get('key')}' tolerans girişi okunamadı: {e}")
        return
    b = budget(res, tol)
    if b:
        res["uncertainty_budget"] = b
