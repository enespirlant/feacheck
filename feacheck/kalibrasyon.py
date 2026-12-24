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


def _vm(s1, s2, s3):
    return math.sqrt(0.5 * ((s1 - s2) ** 2 + (s2 - s3) ** 2 + (s3 - s1) ** 2))


def _ref_lame_genel(p):
    """Lamé silindir, iç pi ve dış po basınç; açık uç (σz = 0) ya da kapalı uç (σz sabit). En büyük von Mises
    kalınlık boyunca taranır (yeri varsayılmaz)."""
    ri, ro, pi_, po = p["ri"], p["ro"], p.get("pi", 0.0), p.get("po", 0.0)
    d = ro ** 2 - ri ** 2
    A = (pi_ * ri ** 2 - po * ro ** 2) / d
    B = (pi_ - po) * ri ** 2 * ro ** 2 / d
    sz = A if p.get("kapali") else 0.0
    vm = max(_vm(A + B / r ** 2, A - B / r ** 2, sz) for r in (ri + (ro - ri) * i / 400 for i in range(401)))
    return {"gerilme": vm, "deformasyon": None, "tol": 3.0, "formul": "Lamé silindir (genel)", "kaynak": "tam çözüm"}


def _ref_kure_genel(p):
    ri, ro, pi_, po = p["ri"], p["ro"], p.get("pi", 0.0), p.get("po", 0.0)
    d = ro ** 3 - ri ** 3
    out = 0.0
    for i in range(401):
        r = ri + (ro - ri) * i / 400
        sr = (pi_ * ri ** 3 - po * ro ** 3) / d - (pi_ - po) * ri ** 3 * ro ** 3 / (d * r ** 3)
        st = (pi_ * ri ** 3 - po * ro ** 3) / d + (pi_ - po) * ri ** 3 * ro ** 3 / (2 * d * r ** 3)
        out = max(out, abs(st - sr))   # σθ = σφ olduğundan von Mises = |σθ − σr|
    return {"gerilme": out, "deformasyon": None, "tol": 3.0, "formul": "Lamé küre (genel)", "kaynak": "tam çözüm"}


def _ref_kiris(p):
    """Saf eğilme (Saint-Venant; uçlardan uzakta tam): σ = 6M/(b h²)."""
    return {"gerilme": 6 * p["M"] / (p["b"] * p["h"] ** 2), "deformasyon": None, "tol": 3.0,
            "formul": "saf eğilme σ = 6M/(b h²)", "kaynak": "tam çözüm"}


def _ref_dikdortgen_burulma(p):
    """Dikdörtgen kesit burulması, Saint-Venant seri çözümü (Timoshenko & Goodier, Theory of Elasticity, §109).
    Kısa kenar b, uzun kenar a, n tek: J = (a b³/3)[1 − (192 b/(π⁵ a)) Σ tanh(nπa/2b)/n⁵],
    τmax = Gθ b [1 − (8/π²) Σ 1/(n² cosh(nπa/2b))]. von Mises = √3 τmax."""
    a, b = max(p["a"], p["b"]), min(p["a"], p["b"])
    ns = [n for n in range(1, 200, 2) if n * math.pi * a / (2 * b) < 600]  # cosh taşmasın; terimler ihmal edilebilir
    J = a * b ** 3 / 3 * (1 - 192 * b / (math.pi ** 5 * a) * sum(math.tanh(n * math.pi * a / (2 * b)) / n ** 5
                                                                for n in ns))
    k = 1 - 8 / math.pi ** 2 * sum(1 / (n ** 2 * math.cosh(n * math.pi * a / (2 * b))) for n in ns)
    return {"gerilme": math.sqrt(3) * p["T"] / J * b * k, "deformasyon": None, "tol": 3.0,
            "formul": "dikdörtgen kesit burulması (seri çözüm)", "kaynak": "tam çözüm"}


# Kör doğrulama seti (28.11): GCI kuralı (p > 2,1 → p = 2, Fs = 3) KAL_ vakalarıyla ayarlandıktan SONRA tanımlandı;
# sonuçlarına bakılarak kurala dokunulmaz. Yeni yük tipleri (dış basınç, kapalı uç kuvveti, eğilme) ve yeni kesitler
# (kare/dikdörtgen burulma) içerir. Kiriş/çubuklarda ankastre tabanın Poisson tekilliği bilerek bırakıldı.
KOR_VAKALAR = {
    "KOR_silindir_dis_basinc": ("silindir", {"ri": 30.0, "ro": 50.0, "L": 20.0, "po": 50.0}),
    "KOR_silindir_ic_dis_basinc": ("silindir", {"ri": 25.0, "ro": 60.0, "L": 20.0, "pi": 120.0, "po": 40.0}),
    "KOR_silindir_kapali_uc": ("silindir", {"ri": 35.0, "ro": 55.0, "L": 20.0, "pi": 80.0, "kapali": True}),
    "KOR_kure_dis_basinc": ("kure", {"ri": 30.0, "ro": 50.0, "po": 60.0}),
    "KOR_kiris_egilme_kare": ("kiris", {"b": 20.0, "h": 30.0, "L": 150.0, "M": 500000.0}),
    "KOR_kiris_egilme_yassi": ("kiris", {"b": 40.0, "h": 12.0, "L": 120.0, "M": 150000.0}),
    "KOR_mil_kare_burulma": ("cubuk", {"a": 30.0, "b": 30.0, "L": 150.0, "T": 300000.0}),
    "KOR_mil_dikdortgen_burulma": ("cubuk", {"a": 40.0, "b": 20.0, "L": 150.0, "T": 200000.0}),
    # İkinci kör set (30.11): dışlama mesafesi (yüz açıklığı) ve mesnet bölgesi uyarısı düzeltmelerinden SONRA,
    # sonuçlara bakılmadan tanımlandı. Yeni kesitler (dolu/boru yuvarlak, kutu kesit eğilmesi, 3:1 burulma) ve oranlar.
    "KOR2_kure_ic_dis_basinc": ("kure", {"ri": 30.0, "ro": 50.0, "pi": 150.0, "po": 30.0}),
    "KOR2_silindir_kapali_kalin": ("silindir", {"ri": 20.0, "ro": 50.0, "L": 25.0, "pi": 120.0, "kapali": True}),
    "KOR2_yuvarlak_kiris_egilme": ("yuvarlak", {"D": 30.0, "L": 200.0, "M": 400000.0}),
    "KOR2_boru_kiris_egilme": ("yuvarlak", {"D": 40.0, "d": 30.0, "L": 250.0, "M": 500000.0}),
    "KOR2_kutu_kiris_egilme": ("kutu", {"b": 30.0, "h": 40.0, "t": 4.0, "L": 250.0, "M": 600000.0}),
    "KOR2_mil_3e1_burulma": ("cubuk", {"a": 60.0, "b": 20.0, "L": 300.0, "T": 300000.0}),
    # Üçüncü kör set (04.12): dışlama üst sınırı max(Lc/2, L/4), daire kenarlı yüz açıklığı ve basınç yüzlerinin
    # tekil sayılmaması düzeltmelerinden SONRA, sonuçlara bakılmadan tanımlandı. Yeni kesitler (elips, eşkenar üçgen
    # burulması), birleşik yük (eğilme + burulma), eksenel çekme, eğri çubuk (düzlem şekil değiştirme) ve ince cidar.
    "KOR3_elips_burulma": ("elips", {"a": 30.0, "b": 15.0, "L": 200.0, "T": 200000.0}),
    "KOR3_ucgen_burulma": ("ucgen", {"a": 40.0, "L": 200.0, "T": 150000.0}),
    "KOR3_yuvarlak_egilme_burulma": ("yuvarlak", {"D": 30.0, "L": 200.0, "M": 200000.0, "T": 150000.0}),
    "KOR3_boru_egilme_burulma": ("yuvarlak", {"D": 50.0, "d": 40.0, "L": 250.0, "M": 600000.0, "T": 800000.0}),
    "KOR3_yuvarlak_cekme": ("yuvarlak", {"D": 20.0, "L": 150.0, "F": 50000.0}),
    "KOR3_egri_cubuk_genis": ("egri", {"ri": 40.0, "ro": 70.0, "t": 10.0, "M": 300000.0}),
    "KOR3_egri_cubuk_keskin": ("egri", {"ri": 20.0, "ro": 50.0, "t": 10.0, "M": 300000.0}),
    # Dördüncü kör set (25.12, GPT eleştirisi): "çok keskin ama sonlu" yığılma. Inglis eliptik delik, Kt = 5, 7, 11.
    # Beklenti sonuçlardan önce PROGRESS'e yazıldı: tekillik denmeyecek; Kt 5 ve 7'de |hata| ≤ %3; Kt 11 keşif
    # (ρ = 0,4 mm, t/ρ = 2,5: 3B etkisi beklenir, ±%5).
    "KOR4_inglis_kt5": ("inglis", {"a": 10.0, "b": 5.0, "t": 2.0, "W": 200.0, "H": 200.0, "F": 4000.0}),
    "KOR4_inglis_kt7": ("inglis", {"a": 10.0, "b": 10.0 / 3.0, "t": 1.0, "W": 200.0, "H": 200.0, "F": 2000.0}),
    "KOR4_inglis_kt11": ("inglis", {"a": 10.0, "b": 2.0, "t": 1.0, "W": 200.0, "H": 200.0, "F": 2000.0}),
    # Kenar yükü (Flamant benzeri, σ ~ 1/r: gerçek tekillik) ve aynı kuvvetin 4 mm şeride basınç olarak verildiği
    # negatif kontrol (sonlu tepe). Sayısal referans yok; ölçüt sınıflandırma (PROGRESS 25.12, koşudan önce).
    "KOR4_kenar_yuku": ("blok", {"L": 200.0, "B": 100.0, "H": 100.0, "F": 1000.0}),
    "KOR4_serit_basinc": ("blok", {"L": 200.0, "B": 100.0, "H": 100.0, "w": 4.0, "p": 2.5}),
    # Düzeltilmiş negatif kontrol (25.12-3): küçük blok (h şeridi çözer), iki y yüzü sürtünmesiz (serbest yan yüz
    # köşesi yok), referans yarı düzlem şerit çözümü 1,471 MPa.
    "KOR4_serit_ds": ("blok", {"L": 40.0, "B": 10.0, "H": 20.0, "w": 4.0, "p": 2.5, "ds": True}),
    "KOR3_silindir_ince": ("silindir", {"ri": 95.0, "ro": 100.0, "L": 20.0, "pi": 10.0}),
}


def _ref_egilme_genel(p):
    """Saf eğilme σ = M c / I: dolu/boru yuvarlak (I = π(D⁴ − d⁴)/64, c = D/2), kutu kesit
    (I = [b h³ − (b − 2t)(h − 2t)³]/12, c = h/2; moment x ekseni, h y yönünde). Yuvarlakta isteğe bağlı eksenel
    kuvvet F (σ = F/A) ve burulma T (τ = T c / J, J = 2I) üst üste: von Mises = √((σ_a + σ_b)² + 3τ²); τ çevre
    boyunca sabit olduğundan en büyüğü eğilmenin en büyük olduğu liftedir (Saint-Venant, uçlardan uzakta tam)."""
    if "D" in p:
        D, d = p["D"], p.get("d", 0.0)
        I = math.pi * (D ** 4 - d ** 4) / 64
        s = p.get("M", 0.0) * (D / 2) / I + p.get("F", 0.0) / (math.pi * (D ** 2 - d ** 2) / 4)
        tau = p.get("T", 0.0) * (D / 2) / (2 * I)
        s = math.sqrt(s * s + 3 * tau * tau)
    else:
        b, h, t = p["b"], p["h"], p["t"]
        s = p["M"] * (h / 2) / ((b * h ** 3 - (b - 2 * t) * (h - 2 * t) ** 3) / 12)
    return {"gerilme": s, "deformasyon": None, "tol": 3.0, "formul": "saf eğilme σ = Mc/I", "kaynak": "tam çözüm"}


def _ref_elips_burulma(p):
    """Eliptik kesit burulması (Saint-Venant, tam): τmax = 2T/(π a b²), küçük eksen uçlarında; a ≥ b yarı eksenler."""
    a, b = max(p["a"], p["b"]), min(p["a"], p["b"])
    return {"gerilme": math.sqrt(3) * 2 * p["T"] / (math.pi * a * b * b), "deformasyon": None, "tol": 3.0,
            "formul": "eliptik kesit burulması τ = 2T/(πab²)", "kaynak": "tam çözüm"}


def _ref_ucgen_burulma(p):
    """Eşkenar üçgen kesit burulması (Saint-Venant, tam; Timoshenko & Goodier §106): τmax = 20T/a³, kenar ortalarında."""
    return {"gerilme": math.sqrt(3) * 20 * p["T"] / p["a"] ** 3, "deformasyon": None, "tol": 3.0,
            "formul": "eşkenar üçgen burulması τ = 20T/a³", "kaynak": "tam çözüm"}


def _egri_gerilme(p, r):
    """Eğri çubuğun saf eğilmesi, Golovin düzlem çözümü (Timoshenko & Goodier §29). M birim kalınlık başına."""
    a, b, M = p["ri"], p["ro"], p["M"] / p["t"]
    L = math.log(b / a)
    N = (b * b - a * a) ** 2 - 4 * a * a * b * b * L * L
    k = -4 * M / N
    sr = k * (a * a * b * b / r ** 2 * L + b * b * math.log(r / b) + a * a * math.log(a / r))
    st = k * (-a * a * b * b / r ** 2 * L + b * b * math.log(r / b) + a * a * math.log(a / r) + b * b - a * a)
    return sr, st


def _ref_egri_cubuk(p):
    """Eğri çubuk saf eğilme, düzlem şekil değiştirme (iki yan yüz sürtünmesiz: w = 0, σz = ν(σr + σθ)). Düzlem
    gerilmeler malzemeden bağımsız (Michell); en büyük von Mises kalınlık boyunca taranır."""
    out = 0.0
    for i in range(401):
        r = p["ri"] + (p["ro"] - p["ri"]) * i / 400
        sr, st = _egri_gerilme(p, r)
        out = max(out, _vm(sr, st, NU * (sr + st)))
    return {"gerilme": out, "deformasyon": None, "tol": 3.0, "formul": "eğri çubuk saf eğilme (Golovin)",
            "kaynak": "tam çözüm"}


def _ref_serit(p):
    """Yarı düzlemde düzgün şerit basıncı, düzlem şekil değiştirme (Johnson 1985, §2.7): σ1,3 = −p/π (α ± sin α),
    σ2 = ν(σ1 + σ3); en büyük vM α ≈ 95°'de 0,5884·p (ν = 0,3), şeridin altında içeride: sonlu tepe. Blok derinliği
    10·(w/2), sürtünmesiz taban; sonlu blok etkisi için tolerans %5."""
    import math
    nu, best = 0.3, 0.0
    for i in range(1, 20000):
        a = math.pi * i / 20000
        s1, s3 = -(a + math.sin(a)) / math.pi, -(a - math.sin(a)) / math.pi
        s2 = nu * (s1 + s3)
        best = max(best, math.sqrt(((s1 - s2) ** 2 + (s2 - s3) ** 2 + (s3 - s1) ** 2) / 2))
    return {"gerilme": best * p["p"], "deformasyon": None, "tol": 5.0,
            "formul": "şerit basıncı, yarı düzlem, max vM = 0,588 p", "kaynak": "tam çözüm (yarı düzlem)"}


def _ref_inglis(p):
    """Eliptik delikli levha, delik ekseni a yüke dik, b yüke paralel (Inglis 1913): Kt = 1 + 2a/b, σmax = Kt·σ∞,
    σ∞ = F/((W/2)·t) (çeyrek model). Sonsuz levha ve düzlem gerilme için tam; 2a/W = 0,1'de sonlu genişlik etkisi
    yaklaşık %+1, kalınlık t ≲ ρ = b²/a tutularak 3B etkisi küçük tutuldu. Delik kenarında gerilme tek eksenli: vM = σ1."""
    s_inf = p["F"] / (p["W"] / 2 * p["t"])
    return {"gerilme": (1 + 2 * p["a"] / p["b"]) * s_inf, "deformasyon": None, "tol": 3.0,
            "formul": "Inglis eliptik delik Kt = 1 + 2a/b", "kaynak": "tam çözüm (sonsuz levha)"}


_REF_KOR = {"silindir": _ref_lame_genel, "kure": _ref_kure_genel, "kiris": _ref_kiris,
            "cubuk": _ref_dikdortgen_burulma, "yuvarlak": _ref_egilme_genel, "kutu": _ref_egilme_genel,
            "elips": _ref_elips_burulma, "ucgen": _ref_ucgen_burulma, "egri": _ref_egri_cubuk,
            "inglis": _ref_inglis, "blok": lambda p: (_ref_serit(p) if p.get("ds") else
                                K._kor({"kaynak": "Flamant (sonsuz ortam): sayısal referans yok"}))}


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
    if aile in ("kiris", "cubuk"):
        bx, by = (p["b"], p["h"]) if aile == "kiris" else (p["a"], p["b"])
        return cq.Workplane("XY").box(bx, by, p["L"], centered=(True, True, False))
    if aile == "kutu":
        return (cq.Workplane("XY").rect(p["b"], p["h"]).rect(p["b"] - 2 * p["t"], p["h"] - 2 * p["t"])
                .extrude(p["L"]))
    if aile == "elips":
        return cq.Workplane("XY").ellipse(p["a"], p["b"]).extrude(p["L"])
    if aile == "ucgen":
        a = p["a"]
        h = a * math.sqrt(3) / 2
        return cq.Workplane("XY").polyline([(-a / 2, -h / 3), (a / 2, -h / 3), (0, 2 * h / 3)]).close().extrude(p["L"])
    if aile == "inglis":   # çeyrek levha, delik merkezi orijinde; a x ekseninde (yüke dik), yük y yönünde
        plate = cq.Workplane("XY").box(p["W"] / 2, p["H"] / 2, p["t"], centered=False)
        return plate.cut(cq.Workplane("XY").ellipse(p["a"], p["b"]).extrude(p["t"]))
    if aile == "blok":   # üst yüz x = 0 çizgisinde (kenar) ya da |x| ≤ w/2 şeridinde bölünmüş blok
        L, B, H, w = p["L"], p["B"], p["H"], p.get("w", 0.0)
        xs = [-L / 2, 0.0, L / 2] if not w else [-L / 2, -w / 2, w / 2, L / 2]
        out = None
        for x0, x1 in zip(xs, xs[1:]):
            b = cq.Workplane("XY").box(x1 - x0, B, H, centered=False).translate((x0, 0, 0))
            out = b if out is None else out.union(b, clean=False)
        return out
    if aile == "egri":   # yarım halka (180°): uç bölgeleri iç lifin ortasını yutmasın
        ri, ro = p["ri"], p["ro"]
        return (cq.Workplane("XY").moveTo(ri, 0).lineTo(ro, 0).threePointArc((0, ro), (-ro, 0)).lineTo(-ri, 0)
                .threePointArc((0, ri), (ri, 0)).close().extrude(p["t"]))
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
        curved = [f for f in faces if f[0] in ("CYLINDER", "SPHERE")]
        rad = (lambda f: math.hypot(f[2].x, f[2].y)) if aile == "silindir" else (lambda f: f[2].Length)  # noqa: E731
        inner, outer = min(curved, key=rad), max(curved, key=rad)
        pi_ = p.get("pi", p.get("p", 0.0))
        if pi_:
            out.append(("Pressure", r3(inner[2]), round(inner[1], 3), pi_, None))
        if p.get("po"):
            out.append(("Pressure", r3(outer[2]), round(outer[1], 3), p["po"], None))
        for t, a, c in faces:
            top = aile == "silindir" and abs(c.z - p["L"]) < 1e-6
            # silindirde üst uç: açık uçta serbest (σz = 0); kapalı uçta kapağın kuvveti düzgün çekme olarak
            if t == "PLANE" and not top:
                out.append(("Frictionless", r3(c), round(a, 3), None, None))
            elif t == "PLANE" and p.get("kapali"):
                out.append(("Force", r3(c), round(a, 3), round(pi_ * math.pi * p["ri"] ** 2 / 4, 4), "z"))
        return out
    if aile == "inglis":
        # x = 0, y = 0 simetri düzlemleri ve z = 0 orta düzlem sürtünmesiz; y = H/2 yüzünde çekme kuvveti
        for t, a, c in faces:
            if t != "PLANE":
                continue
            if abs(c.x) < 1e-6 or abs(c.y) < 1e-6 or abs(c.z) < 1e-6:
                out.append(("Frictionless", r3(c), round(a, 3), None, None))
            elif abs(c.y - p["H"] / 2) < 1e-6:
                out.append(("Force", r3(c), round(a, 3), p["F"], "y"))
        return out
    if aile == "blok":
        # alt yüz, x = −L/2 ve y = 0 yüzleri sürtünmesiz (tekil olmayan mesnet); yük üst yüzde: kenar kuvveti (−z)
        # ya da şerit basıncı. Ankastre taban kullanılmadı: onun Poisson tekilliği yükün tekilliğiyle karışırdı.
        for t, a, c in faces:
            if t != "PLANE":
                continue
            if abs(c.z) < 1e-6 or abs(c.x + p["L"] / 2) < 1e-6 or abs(c.y) < 1e-6 or \
                    (p.get("ds") and abs(c.y - p["B"]) < 1e-6):   # ds: iki y yüzü de sürtünmesiz → düzlem ş.d.
                out.append(("Frictionless", r3(c), round(a, 3), None, None))
            elif p.get("w") and abs(c.z - p["H"]) < 1e-6 and abs(c.x) < 1e-6:
                out.append(("Pressure", r3(c), round(a, 3), p["p"], None))
        if not p.get("w"):
            out.append(("ForceEdge", (0.0, round(p["B"] / 2, 4), p["H"]), p["B"], -p["F"], "z"))
        return out
    if aile == "egri":
        # sabit uç x > 0 yarısında, moment (z ekseni) x < 0 ucunda; iki yan yüz sürtünmesiz: düzlem şekil değiştirme
        for t, a, c in faces:
            if t != "PLANE":
                continue
            if abs(c.z) < 1e-6 or abs(c.z - p["t"]) < 1e-6:
                out.append(("Frictionless", r3(c), round(a, 3), None, None))
            elif c.x > 0:
                out.append(("Fixed", r3(c), round(a, 3), None, None))
            else:
                out.append(("Moment", r3(c), round(a, 3), p["M"], "z"))
        return out
    if aile in ("kiris", "cubuk", "yuvarlak", "kutu"):
        bend = aile != "cubuk"
        for t, a, c in faces:
            if t == "PLANE" and abs(c.z) < 1e-6:
                out.append(("Fixed", r3(c), round(a, 3), None, None))
            elif t == "PLANE" and abs(c.z - p["L"]) < 1e-6:
                if aile == "yuvarlak":   # eğilme (x), burulma (z), eksenel kuvvet (z): verilenler üst üste
                    if p.get("M"):
                        out.append(("Moment", r3(c), round(a, 3), p["M"], "x"))
                    if p.get("T"):
                        out.append(("Moment", r3(c), round(a, 3), p["T"], "z"))
                    if p.get("F"):
                        out.append(("Force", r3(c), round(a, 3), p["F"], "z"))
                else:
                    out.append(("Moment", r3(c), round(a, 3), p["M"] if bend else p["T"], "x" if bend else "z"))
        return out
    for t, a, c in faces:
        if t == "PLANE" and abs(c.z) < 1e-6:
            out.append(("Fixed", r3(c), round(a, 3), None, None))
        elif t == "PLANE" and abs(c.z - p["L"]) < 1e-6:
            out.append(("Moment", r3(c), round(a, 3), p["T"], "z"))
    return out


def _set(kor: bool):
    return (KOR_VAKALAR, _REF_KOR, "Kör doğrulama") if kor else (VAKALAR, _REF, "Kalibrasyon")


def register(kor: bool = False) -> list[str]:
    """Vakaları kiyas.KIYASLAR ve SINIR_SARTLARI'na ekler (cadquery gerekir); eklenen adları döndürür."""
    vakalar, refs, etiket = _set(kor)
    for ad, (aile, p) in vakalar.items():
        if ad in K.KIYASLAR:
            continue
        shape = _geom(aile, p)
        K.KIYASLAR[ad] = {"olcu": p, "aciklama": f"{etiket}: {aile} {p}", "ref": refs[aile]}
        K.SINIR_SARTLARI[ad] = _bcs(aile, p, shape)
    return list(vakalar)


def hazirla(home, kor: bool = False) -> list[str]:
    import cadquery as cq
    vakalar = register(kor) and _set(kor)[0]
    out = Path(home) / "parts"
    out.mkdir(parents=True, exist_ok=True)
    for ad, (aile, p) in vakalar.items():
        cq.exporters.export(_geom(aile, p), str(out / f"{ad}.step"))
    return list(vakalar)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float | None, float | None]:
    """Kapsama oranı k/n için Wilson skor aralığı (%95). Küçük örneklemde (13/13, 16/19) oranın kendisi kadar
    belirsizliği de raporlanmalı (GPT eleştirisi, 25.12)."""
    if n <= 0:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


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
        if ref is None:   # kör (referanssız) vaka: kapsamaya girmez
            continue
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
