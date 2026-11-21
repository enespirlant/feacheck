"""Yorulma ön değerlendirmesi (yüksek çevrim, gerilme-ömür yöntemi). Kaynak: Shigley, Mechanical Engineering
Design (Budynas & Nisbett), Bölüm 6.

Bu bir ÖN değerlendirmedir: tek eksenli baskın gerilme, sabit genlikli yük, çelik varsayılır. Amaç tasarım
gerilmesindeki mesh belirsizliğinin ömre ne kadar büyüyerek yansıdığını göstermek: S-N eğrisi log-log'da
eğimli olduğundan gerilmedeki küçük fark ömürde büyük fark yapar.

Varsayımlar ve sınırlar (raporda da yazılır):
  - FEA gerilmesi geometrik Kt'yi zaten içerir; çentik hassasiyeti q = 1 alınır (Kf = Kt), ihtiyatlı.
  - Eşdeğer (von Mises) gerilme işaretsizdir; R = σmin/σmax ile genlik/ortalama ayrımı yaklaşıktır.
  - Se' = 0,5·Sut (Sut ≤ 1400 MPa), değilse 700 MPa: yalnız çelik. Başka malzemede `se` elle girilmeli
    (alüminyumda yorulma sınırı yoktur; 5·10⁸ çevrim dayanımı kullanılır).
  - Ömür denklemi 10³–10⁶ çevrim arasında geçerli.
"""
from __future__ import annotations

import math

# Shigley Bölüm 6, yüzey katsayısı: ka = a·Sut^b (Sut MPa)
SURFACE = {"taslanmis": (1.58, -0.085), "islenmis": (4.51, -0.265), "soguk_cekilmis": (4.51, -0.265),
           "sicak_haddelenmis": (57.7, -0.718), "dovme": (272.0, -0.995)}
# Shigley Bölüm 6, güvenilirlik katsayısı ke
RELIABILITY = {50: 1.0, 90: 0.897, 95: 0.868, 99: 0.814, 99.9: 0.753, 99.99: 0.702}
# Shigley Bölüm 6, yük katsayısı kc. Burulma/karma yükte von Mises gerilmesi kullanıldığı için kc = 1.
LOAD = {"egilme": 1.0, "eksenel": 0.85, "burulma": 1.0, "karma": 1.0}


def f_fraction(sut: float) -> float:
    """Shigley Bölüm 6 (f kesri şekli): 10³ çevrimdeki dayanımın Sut'a oranı. 70–200 kpsi arası eğri uydurması,
    altında 0,9. Aralık dışı (Sut > 1379 MPa) sınır değerde tutulur."""
    s = sut / 6.894757  # kpsi
    if s < 70:
        return 0.9
    s = min(s, 200.0)
    return 1.06 - 2.8e-3 * s + 6.9e-6 * s * s


def size_factor(d_mm: float | None, load: str) -> tuple[float, str]:
    """Shigley Bölüm 6 boyut katsayısı: dönen dairesel kesitte eğilme/burulma; eksenel yükte kb = 1."""
    if load == "eksenel":
        return 1.0, "eksenel yük: kb = 1"
    if not d_mm:
        return 1.0, "çap verilmedi: kb = 1 alındı (ihtiyatsız olabilir)"
    d = float(d_mm)
    if d < 2.79:
        return 1.0, "d < 2,79 mm: kb = 1"
    if d <= 51:
        return 1.24 * d ** -0.107, "kb = 1,24·d^−0,107"
    if d <= 254:
        return 1.51 * d ** -0.157, "kb = 1,51·d^−0,157"
    raise ValueError(f"çap {d:g} mm, boyut katsayısı eğrisinin dışında (≤ 254 mm)")


def endurance(sut: float, surface: str = "islenmis", d_mm: float | None = None, load: str = "egilme",
              reliability: float = 50, se: float | None = None) -> dict:
    notes = []
    if se is not None:
        return {"se": float(se), "se_prime": None, "factors": {}, "notes": ["Se elle girildi"]}
    if surface not in SURFACE:
        raise ValueError(f"yüzey '{surface}' bilinmiyor; seçenekler: {', '.join(SURFACE)}")
    if load not in LOAD:
        raise ValueError(f"yük tipi '{load}' bilinmiyor; seçenekler: {', '.join(LOAD)}")
    if reliability not in RELIABILITY:
        raise ValueError(f"güvenilirlik %{reliability:g} tabloda yok; seçenekler: {', '.join(map(str, RELIABILITY))}")
    se_p = 0.5 * sut if sut <= 1400 else 700.0
    a, b = SURFACE[surface]
    ka = a * sut ** b
    kb, kb_note = size_factor(d_mm, load)
    notes.append(kb_note)
    kc, ke = LOAD[load], RELIABILITY[reliability]
    return {"se": ka * kb * kc * ke * se_p, "se_prime": se_p,
            "factors": {"ka": ka, "kb": kb, "kc": kc, "kd": 1.0, "ke": ke}, "notes": notes}


def life(sigma_max: float, sut: float, se: float, R: float = -1.0, f: float | None = None) -> dict:
    """Goodman ile eşdeğer tam değişken genlik, Basquin ile ömür. N = None → sonsuz ömür (≥ 10⁶)."""
    if not -1.0 <= R < 1.0:
        raise ValueError("R = σmin/σmax, −1 ≤ R < 1 olmalı")
    sa = sigma_max * (1 - R) / 2
    sm = sigma_max * (1 + R) / 2
    nf = 1.0 / (sa / se + sm / sut)
    if sm >= sut:
        return {"sa": sa, "sm": sm, "n_goodman": nf, "sar": math.inf, "N": 0.0, "range": "statik kırılma"}
    sar = sa / (1 - sm / sut)  # Goodman eşdeğer tam değişken genlik
    f = f or f_fraction(sut)
    a = (f * sut) ** 2 / se
    b = -math.log10(f * sut / se) / 3
    if sar <= se:
        return {"sa": sa, "sm": sm, "n_goodman": nf, "sar": sar, "N": None, "range": "sonsuz (≥ 10⁶)", "f": f}
    N = (sar / a) ** (1 / b)
    rng = "10³–10⁶" if N >= 1e3 else "düşük çevrim (< 10³): bu yöntem geçerli değil"
    return {"sa": sa, "sm": sm, "n_goodman": nf, "sar": sar, "N": N, "range": rng, "f": f, "a": a, "b": b}


def assess(sigma_max: float, gci_pct: float | None, sut: float, **kw) -> dict:
    """Tasarım gerilmesi ve GCI bandının iki ucu için ömür: belirsizliğin ömre yansıması."""
    R = float(kw.pop("R", -1.0))
    f = kw.pop("f", None)
    e = endurance(sut, **kw)
    out = {"endurance": e, "R": R, "sut": sut, "nominal": life(sigma_max, sut, e["se"], R, f)}
    if gci_pct:
        g = float(gci_pct) / 100
        out["band"] = {"low": life(sigma_max * (1 - g), sut, e["se"], R, f),
                       "high": life(sigma_max * (1 + g), sut, e["se"], R, f), "gci_pct": float(gci_pct)}
    return out


def attach(res: dict, hc: dict | None) -> None:
    """elhesap.yaml girişinde `yorulma:` alt sözlüğü varsa tasarım gerilmesi için yorulma ön değerlendirmesi."""
    y = (hc or {}).get("yorulma")
    if not isinstance(y, dict):
        return
    ds = res.get("design_stress") or {}
    if not ds.get("fine_mesh_mpa"):
        res.setdefault("warnings", []).append(
            "Yorulma değerlendirmesi yapılmadı: güvenilir tasarım gerilmesi yok (tekil ya da yakınsamamış).")
        return
    try:
        kw = {"surface": y.get("yuzey", "islenmis"), "d_mm": y.get("cap"), "load": y.get("yuk", "egilme"),
              "reliability": float(y.get("guvenilirlik", 50)), "se": y.get("se"), "R": y.get("R", -1), "f": y.get("f")}
        a = assess(float(ds["fine_mesh_mpa"]), ds.get("gci_pct"), float(y["sut"]), **kw)
    except (KeyError, TypeError, ValueError) as e:
        res.setdefault("warnings", []).append(f"elhesap.yaml '{hc.get('key')}' yorulma girişi okunamadı: {e}")
        return
    res["fatigue"] = a
    n = a["nominal"]
    if n["N"] is not None and n["N"] < 1e6:
        res.setdefault("findings", []).append(
            f"Yorulma: tahmini ömür ≈ {n['N']:.3g} çevrim (Goodman emniyet {n['n_goodman']:.2f}). "
            "Sonsuz ömür isteniyorsa gerilmeyi düşür.")
