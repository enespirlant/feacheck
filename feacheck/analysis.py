"""Mechanical'dan gelen ham yakınsama verisini yorumlar ve karar verir."""
from __future__ import annotations

import math

from .gci import gci3, rep_h


def _series(levels, key, sub=None):
    out = []
    for lv in levels:
        v = lv.get(key)
        if sub and isinstance(v, dict):
            v = v.get(sub)
        out.append(v)
    return out


def _quantity(name, unit, levels, tol_pct, h):
    """Bir büyüklüğün mesh serisi + GCI kararı. Değer ve h birlikte süzülür (eksik seviye = eksik veri)."""
    raw_vals = _series(levels, *name.split(".")) if "." in name else _series(levels, name)
    pairs = [(v, hh) for v, hh in zip(raw_vals, h) if v is not None]
    vals = [v for v, _ in pairs]
    hs = [hh for _, hh in pairs]
    q = {"values": vals, "unit": unit}
    missing = len(raw_vals) - len(vals)
    if missing and vals:
        q["missing_levels"] = missing
    if len(vals) >= 2:
        q["last_change_pct"] = round(100 * abs(vals[-1] - vals[-2]) / max(abs(vals[-1]), 1e-30), 3)
    if len(vals) >= 3:
        q["gci"] = gci3([vals[-1], vals[-2], vals[-3]], [hs[-1], hs[-2], hs[-3]])
    if len(vals) >= 4:
        # ikinci, bağımsız tahmin: tüm seviyelere en küçük kareler (Eça & Hoekstra 2014). Kararı değiştirmez,
        # GCI'nin saçılmayı görmediği durumları raporda gösterir.
        from .lsr import estimate
        try:
            q["lsr"] = estimate(hs, vals)
        except (ValueError, ZeroDivisionError, OverflowError):
            pass
    g = q.get("gci", {})
    st = g.get("status")
    # Değişimler gürültü düzeyindeyse (her adım ≤ eşik/2) ε oranı anlamsızlaşır: 0,6 → 1,3'lük iki artış
    # "ıraksıyor" sayılırdı. Tekillikte r = 1,5 ile adım başı artış > %4 (q > 0,1), yani bu kuralın üstünde.
    if st == "diverging" and len(vals) >= 3:
        rel = [100 * abs(vals[i + 1] - vals[i]) / max(abs(vals[i + 1]), 1e-30) for i in range(len(vals) - 3, len(vals) - 1)]
        d1, d2 = vals[-2] - vals[-3], vals[-1] - vals[-2]
        # Aynı yönde ve büyüyen adımlar gürültü değil: seri asimptotik bölgeye girmemiş (gerçek R5 koşusu:
        # 178,4 → 179,5 → 181,9 → 186,2; adımlar 1,0 → 2,4 → 4,4). Yalnız salınım ya da küçülen adım kabul.
        # Taban: adımların hepsi eşik/10'un (varsayılan %0,5) altındaysa yön önemsizdir, değer oturmuştur
        # (K6 Lamé küre, 26.11: 170,45 → 170,70 → 171,19 MPa, adımlar %0,15 / %0,29; tam çözüm 171,43).
        accelerating = d1 * d2 > 0 and abs(d2) > abs(d1) and max(rel) > tol_pct / 10
        if accelerating and max(rel) <= tol_pct / 2:
            g["accelerating"] = True
            g["step_changes_pct"] = [round(x, 3) for x in rel]
            g["note"] = ("Değişimler küçük ama her incelmede aynı yönde büyüyor (hızlanan artış): seri henüz "
                         "yakınsama bölgesinde değil, değer artmaya devam edebilir. Gürültü sayılmadı.")
        if not accelerating and max(rel) <= tol_pct / 2:
            last3 = vals[-3:]
            spread = 100 * (max(last3) - min(last3)) / max(abs(vals[-1]), 1e-30)
            g["small_change"] = True
            g["step_changes_pct"] = [round(x, 3) for x in rel]
            g["gci_fine_pct"] = round(1.25 * spread, 3)
            g["note"] = ("Adım değişimleri gürültü düzeyinde; yakınsama yönü belirsiz. Belirsizlik, son üç "
                         "değerin aralığı × 1,25 olarak verildi.")
            q["verdict"] = "güvenilir (küçük değişim)"
            # Yön belirsiz ama bant çok darsa (≤ %0,5) değer mesh'ten bağımsızdır. Kör set 3 (04.12): ince cidarlı
            # silindir (bant %0,001, hata %0,00) ve eğilme+burulma borusu (%0,06 / %0,06) "düşük" çıkıyordu.
            q["confidence"] = "orta" if g["gci_fine_pct"] <= 0.5 else "düşük"
            q["design_value"], q["conservative_value"] = _design_values(q)
            return q
    if st == "oscillatory":
        last3 = vals[-3:]
        mean = sum(last3) / 3
        spread = 100 * (max(last3) - min(last3)) / max(abs(mean), 1e-30)
        g["spread_pct"] = round(spread, 3)
        g["gci_fine_pct"] = round(spread / 2, 3)  # Celik 2008: salinimli -> yari aralik
        # Fs = 3 (Eça & Hoekstra) denendi (30.11) ve geri alındı: kör setteki kare burulma farkı sayısal değil uç
        # bölgesi (model biçimi) etkisiydi; salınımlı delikli plakada yarım aralık (%3,9) gerçek hatayı (%2,6)
        # kapsıyor. Fs = 3 bu vakayı reddettirirdi; kanıt olmadan sıkılaştırılmadı.
        if spread / 2 <= tol_pct:
            q["verdict"] = "güvenilir (salınımlı)"
            q["confidence"] = "orta" if spread / 2 <= 0.5 else "düşük"
        else:
            q["verdict"] = "salınımlı, belirsiz"
    elif st == "converging" and g.get("gci_fine_pct") is not None and g["gci_fine_pct"] <= 2 * tol_pct:
        # Eşiğin 2 katına kadar: yakınsıyor ve belirsizlik ölçülmüş; düşük güvenle, bandın üst ucuyla kullanılır.
        wide = g["gci_fine_pct"] > tol_pct
        q["verdict"] = "güvenilir (geniş belirsizlik)" if wide else "güvenilir"
        q["confidence"] = ("düşük" if (wide or g.get("low_order")) else
                           "orta" if g.get("non_asymptotic") else "yüksek")
        if wide:
            g["wide"] = True
        if len(vals) >= 4:
            dirs = [b - a for a, b in zip(vals, vals[1:])]
            if any(d * dirs[-1] < 0 for d in dirs[:-2]):
                q["early_reversal"] = True
                g["note"] = ((g.get("note") + " ") if g.get("note") else "") + (
                    "Tüm seviyelere bakınca seri tek yönlü değil (önce ters yönde değişti); GCI son üç seviyeden "
                    "hesaplandı, kaba seviye asimptotik bölgenin dışında kalıyor olabilir.")
    elif st == "exact" or (st is None and len(vals) == 2 and q.get("last_change_pct", 99) <= tol_pct / 2):
        q["verdict"] = "güvenilir"
        q["confidence"] = "düşük" if st is None else "yüksek"
    elif st == "diverging":
        q["verdict"] = "yakınsamıyor"
    elif st == "converging":
        q["verdict"] = "yakınsıyor ama GCI yüksek"
    elif st == "invalid":
        q["verdict"] = "belirsiz"
    else:
        q["verdict"] = "belirsiz"
    if missing and vals and q["verdict"].startswith("güvenilir"):
        q["confidence"] = "düşük"
    q["design_value"], q["conservative_value"] = _design_values(q)
    return q


def _design_values(q):
    """(ince mesh değeri, ihtiyatlı değer). İhtiyatlı: azalan seride ekstrapolasyon ince değerin altına
    düşer; emniyet katsayısını şişirmemek için büyük olan / GCI bandının üstü alınır."""
    if not q["values"]:
        return None, None
    f1 = q["values"][-1]
    g = q.get("gci", {})
    if g.get("status") == "converging" and (g.get("low_order") or g.get("wide")) and g.get("gci_fine_pct") is not None:
        # Düşük mertebede ekstrapolasyonun kendisi p'ye çok duyarlı: GCI bandının üst ucu alınır.
        return f1, max(f1 * (1 + g["gci_fine_pct"] / 100.0), g.get("extrapolated") or f1)
    if g.get("status") == "converging" and g.get("extrapolated") is not None:
        return f1, max(f1, g["extrapolated"])
    if g.get("gci_fine_pct") is not None:
        return f1, f1 * (1 + g["gci_fine_pct"] / 100.0)
    return f1, f1


_NONLINEAR_CONTACT = ("Frictional", "Frictionless", "NoSeparation", "Rough", "FrictionlessSurface")


def _connections(raw: dict, out: dict) -> None:
    """Montaj bağlantılarından bulgular. Bulgular 'Bağlantı:' ile başlar (rapor bunları kurulum uyarısı sayar)."""
    con = raw.get("connections")
    if not con:
        return
    active = {k: [c for c in con.get(k, []) if not c.get("suppressed")] for k in ("contacts", "joints", "beams")}
    out["connections"] = {"bodies": con.get("bodies"), **active}
    nb = con.get("bodies") or 1
    n_links = sum(len(v) for v in active.values())
    if nb > 1 and n_links == 0:
        out["findings"].append(
            f"Bağlantı: modelde {nb} gövde var ama aralarında temas, mafsal ya da kiriş bağlantısı yok. Gövdeler "
            "paylaşılan topolojiyle (multi-body part) birleştirilmediyse birbirine yük aktarmaz; serbest kalan gövde "
            "rijit cisim hareketi yapar ya da çözüm başarısız olur.")
    types = {}
    for c in active["contacts"]:
        t = str(c.get("contact_type", "?")).split(".")[-1]
        types.setdefault(t, []).append(c["name"])
    if types:
        out["connections"]["contact_types"] = {k: len(v) for k, v in types.items()}
    if types.get("Bonded"):
        out["findings"].append(
            f"Bağlantı: {len(types['Bonded'])} bonded temas var. Bonded yüzeyler kaymaz ve ayrılmaz: cıvatalı ya da "
            "geçme bir bağlantı için gerçekten daha rijittir ve yük yolunu değiştirebilir. Bonded yüzün bittiği "
            "kenar da keskin köşe gibi gerilme tekilliği üretebilir.")
    nl = [k for k in types if k in _NONLINEAR_CONTACT]
    if nl:
        out["findings"].append(
            f"Bağlantı: doğrusal olmayan temas var ({', '.join(f'{k}: {len(types[k])}' for k in nl)}). Her mesh "
            "seviyesi iteratif çözülür ve temas durumu (açık/kapalı, kayma) mesh ile değişebilir; GCI bu değişimi "
            "ayırt etmez. Her seviyede Contact Tool ile temas durumunun aynı kaldığını kontrol et.")
    # Tepe bir temas yüzünün yakınında mı?
    lv = [x for x in raw.get("levels", []) if "max_vm" in x]
    peak = ((lv[-1].get("max_location") or {}).get("xyz_mm")) if lv else None
    if not peak:
        return
    best = None
    for c in active["contacts"]:
        for f in (c.get("source") or []) + (c.get("target") or []):
            if not f.get("c") or not f.get("area_mm2"):
                continue
            d = math.dist(peak, f["c"])
            lim = math.sqrt(f["area_mm2"])
            if d <= lim and (best is None or d / lim < best[1]):
                best = (c["name"], d / lim, d, str(c.get("contact_type", "?")).split(".")[-1])
    if best:
        out["connections"]["peak_near_contact"] = {"name": best[0], "distance_mm": round(best[2], 2), "type": best[3]}
        out["findings"].append(
            f"Bağlantı: en yüksek gerilme '{best[0]}' ({best[3]}) temas yüzünün yakınında (yüz merkezine "
            f"{best[2]:.1f} mm). Temas kenarındaki tepe, bağlantının modellenme biçimine bağlıdır (mesnet tekilliği "
            "gibi düşün); tasarım değerini temas bölgesi dışından al ya da bağlantıyı daha gerçekçi modelle "
            "(ön yüklü cıvata, sürtünmeli temas).")


def _bcs(raw: dict) -> list:
    """Mesnet/yük nesneleri, seçili yüzlerin merkez koordinatları ve kuvvet bileşenleri."""
    out = []
    for e in raw.get("tree", []):
        if "faces" not in e:
            continue
        out.append({"name": e["name"], "type": e["type"], "faces": e["faces"],
                    "suppressed": e.get("suppressed", False)})
    return out


_LEVEL_KEY = {"von_mises_outside_zone": "max_outside_zone", "von_mises_away_from_peak": "max_away_from_peak"}


def _in_bc_zone(levels, key, excl):
    for lv in levels:
        rec = lv.get(_LEVEL_KEY[key]) or {}
        d = rec.get("dist_to_bc_mm")
        if d is not None and d <= excl:
            return True
    return False


def _max_face_radius(levels):
    for f in (levels[-1].get("max_faces") or []):
        if "Cylind" in f.get("type", "") or "Cone" in f.get("type", "") or "Torus" in f.get("type", ""):
            if f.get("radii_mm"):
                return min(f["radii_mm"])
    fits = [f["rho_fit_mm"] for f in (levels[-1].get("max_faces") or []) if _fit_ok(f, levels)]
    return round(min(fits), 3) if fits else None


def _fit_ok(f, levels):
    """Şablonun yerel kuadratik uydurmasıyla kestirilen eğrilik yarıçapı kabul edilebilir mi (ön kayıt 25.12-2:
    bağıl uyum hatası ≤ %2 ve ρ < 20·h)."""
    rho, rms = f.get("rho_fit_mm"), f.get("rho_fit_rms")
    h = float(levels[-1].get("element_size_mm") or 0.0)
    return bool(rho and rms is not None and rms <= 0.02 and h > 0 and rho < 20.0 * h)


def nominal_load_stress(raw: dict) -> float | None:
    """Tek bir (bastırılmamış) Force yükü varsa |F| / (yük yüzlerinin toplam alanı), MPa; yoksa None.
    Birden çok kuvvet, basınç, moment ya da alanı okunamayan yüzde hesaplanmaz."""
    forces = [e["name"] for e in (raw.get("tree") or []) if e.get("type") == "Force" and not e.get("suppressed")]
    others = [e for e in (raw.get("tree") or []) if e.get("type") in ("Pressure", "Moment", "RemoteForce")
              and not e.get("suppressed")]
    app = raw.get("applied_force_n")
    if len(forces) != 1 or others or not app:
        return None
    faces = (raw.get("bc_locations") or {}).get(forces[0]) or []
    area = sum(float(f.get("area_mm2") or 0.0) for f in faces)
    if not faces or any(not f.get("area_mm2") for f in faces) or area <= 0:
        return None
    return math.sqrt(sum(a * a for a in app)) / area


def _steady_growth(steps):
    """Sığ keskin köşe (Williams q ≤ 0,1, ≈ 10° ve altı) imzası: tepe her adımda artıyor ve adım üsleri azalmıyor.
    Sonlu bir tepeye yakınsayan seride üsler r^−p hızıyla düşer (kuadratikte r = 1,5 için adım başı ~2,25 kat).
    Zorlama testi 26.12: 10° köşede üsler 0,0999 / 0,0999 / 0,0999 iken tek eşik (q > 0,1) tekillik adı koymuyordu."""
    return bool(steps) and len(steps) >= 2 and all(s_ > 0.03 for s_ in steps) and steps[-1] >= 0.9 * steps[0]


def _looks_like_radius(levels, steps):
    """Keskin köşe mi, henüz çözülmemiş radyus mu? Önce maksimumun yüz tipine bakılır
    (silindirik/torus = radyus, yalnızca düzlemsel = keskin kenar). Yüz bilgisi yoksa
    büyüme hızına bakılır: tekillikte adım üssü sabit/artan, çözülmemiş yığılmada azalan."""
    faces = levels[-1].get("max_faces")
    if faces:
        curved = any(("Cylind" in f.get("type", "") or "Torus" in f.get("type", "") or "Cone" in f.get("type", ""))
                     for f in faces)
        if curved:
            return True
        if any(_fit_ok(f, levels) for f in faces):
            return True
        # Eliptik/serbest biçimli radyus Ansys'e B-spline yüz olarak gelir (KOR4 Inglis, 25.12: Kt 7 elips deliği
        # "geometrik tekillik" sanılıp tepe dışı değer verildi, %−84). B-spline yüz yarıçapsız da olabilir (keskin
        # köşeye bitişik serbest yüz), o yüzden yalnız büyüme tekillik imzası taşımıyorsa radyus sayılır: tekillikte
        # adım üsleri sürekli pozitif ve azalmayandır; azalan ya da işaret değiştiren seri çözülmemiş yığılmadır.
        if any("BSpline" in f.get("type", "") or "Spline" in f.get("type", "") for f in faces):
            singular_sig = bool(steps) and all(s_ > 0 for s_ in steps) and (
                len(steps) < 2 or steps[-1] >= 0.9 * steps[0])
            return not singular_sig
        return False
    if steps and len(steps) >= 2 and steps[0] > 0:
        return steps[-1] < 0.9 * steps[0]
    return False


def _series_above_global(raw, tol, out):
    """Global seri "güvenilir" sayılsa da yerel radyus serisi güvenilir yakınsadı ve global ihtiyatlı değerin
    üstündeyse global bant gerçeği kapsamıyordur (KOR4 Inglis Kt 7, 25.12: global 133,1, GCI %3,2; yerel seri
    140,1 → 139,3 → 142,2 → 140,0; tam çözüm 140). Yüksek değer ihtiyatlı yöndür."""
    rs = _radius_series(raw, tol)
    q = (rs or {}).get("quantity")
    gq = out["quantities"]["max_von_mises"]
    return bool(q and q["verdict"].startswith("güvenilir") and rs.get("peak_on_radius")
                and q["values"][-1] > float(gq.get("conservative_value") or gq["values"][-1]))


def _radius_series(raw, tol):
    """Radyus yüzüne yerel sıklaştırmayla yapılan ek seri (global boyut sabit, yalnız radyus incelir).
    h olarak radyustaki yerel eleman boyu kullanılır."""
    rs = raw.get("radius_series")
    if not rs:
        return None
    lv = [x for x in rs.get("levels", []) if "max_vm" in x]
    out = {"radius_mm": rs.get("radius_mm"), "global_size_mm": rs.get("global_size_mm"),
           "global_coarsened_from_mm": rs.get("global_coarsened_from_mm"),
           "sizes_mm": rs.get("sizes_mm"), "levels": rs.get("levels", []),
           "elements_on_arc": [x.get("elements_on_arc") for x in lv]}
    if rs.get("skipped"):
        out["skipped"] = rs["skipped"]
    if rs.get("extra_level"):
        out["extra_level"] = rs["extra_level"]
    for k in ("growth_rate", "growth_rate_requested", "adaptive_sizing"):
        if rs.get(k) is not None:
            out[k] = rs[k]
    if len(lv) < 3:
        out["quantity"] = None
        return out
    out["quantity"] = _quantity("max_vm", "MPa", lv, tol, [float(x["element_size_mm"]) for x in lv])
    out["peak_on_radius"] = all(x.get("on_target", True) for x in lv)
    out["location_mm"] = (lv[-1].get("max_location") or {}).get("xyz_mm")
    out["dist_to_bc_mm"] = (lv[-1].get("max_location") or {}).get("dist_to_bc_mm")
    return out


def exclusion_distance(bc_locations: dict, lc_mm: float, h0_mm: float,
                       skip: list | None = None, ext_mm: float | None = None) -> tuple[float, str]:
    """Saint-Venant dışlama mesafesi. Karakteristik boy parçanın değil yükün uygulandığı bölgenin EN BÜYÜK
    boyudur: her mesnet/yük nesnesi için max(√(seçili yüz alanı), yüz açıklığı); en büyüğü alınır. Açıklık yüz köşe
    noktaları arasındaki en büyük uzaklık (köşesiz dairesel yüzde yok, √A kalır). Kör doğrulama (28.11): √A 20×30
    kiriş ucunda 22,4 mm verdi; eğilmenin sönüm boyu kesit derinliği (30 mm) mertebesinde. Alt sınır 2·h0 (en kaba mesh'te
    tekil alan en az iki eleman boyu), üst sınır max(Lc/2, L/4), L = parçanın en büyük boyu: iki uç bölgesi birlikte
    parçanın yarısından fazlasını yutmaz. Kör set 1-2 (02.12): yalnız Lc/2 iken 40×20 ve 60×20 çubuk burulmasında
    çarpılma kısıtı bölgesi kırpıldı (+%5-6, "yüksek" güven). skip: simetri düzlemleri ve düzgün basınç yüzleri
    (sınırlı gerilme üretir, tekil değil).
    mech_converge.py şablonundaki aynı kural bununla birebir tutulmalı (test_feacheck'te karşılaştırılır)."""
    areas = []
    for nm, faces in (bc_locations or {}).items():
        if nm in (skip or ()):  # simetri düzlemi (Frictionless): Saint-Venant bölgesi yok
            continue
        a = sum(float(f.get("area_mm2") or 0.0) for f in faces)
        sp = max([float(f.get("span_mm") or 0.0) for f in faces] or [0.0])
        if a > 0:
            areas.append((max(a ** 0.5, sp), sp > a ** 0.5))
    if not areas:
        return round(lc_mm / 2.0, 2), "Lc/2 (yüz alanı okunamadı)"
    ex, by_span = max(areas)
    rule = "yüz açıklığı (en büyük mesnet/yük yüzü)" if by_span else "√A (en büyük mesnet/yük yüzü)"
    if ex < 2.0 * h0_mm:
        ex, rule = 2.0 * h0_mm, "2·h0 (alt sınır)"
    ub = max(lc_mm / 2.0, (ext_mm or 0.0) / 4.0)
    if ex > ub:
        ex, rule = ub, "max(Lc/2, L/4) (üst sınır)"
    return round(ex, 2), rule


def _dist(a, b):
    return math.sqrt(sum((float(x) - float(y)) ** 2 for x, y in zip(a, b)))


def span_mm(raw: dict) -> float:
    """Mesnet/yük yüz merkezleri arasındaki en büyük mesafe (mm); okunamazsa 0."""
    cs = [f["c"] for faces in (raw.get("bc_locations") or {}).values() for f in (faces or []) if f.get("c")]
    return max((_dist(a, b) for i, a in enumerate(cs) for b in cs[i + 1:]), default=0.0)


def frictionless_normal_reaction(raw: dict, last: dict, rea):
    """Sürtünmesiz mesnetin tepkisini yüz normaline izdüşürür; düzeltilmiş toplamı ve çıkarılan teğet büyüklüğü
    döndürür. Ansys mesnet tepkisini seçili düğümlerdeki tüm bileşenlerin toplamı olarak verir; iki mesnetin
    paylaştığı kenar düğümündeki tepki ikisinde de görünür (K1/K2/K3 kıyaslarında taban düzlemi %2–3).
    Normali bilinmeyen ya da birden çok yüzlü sürtünmesiz mesnet varsa düzeltme yapılmaz (rea aynen döner)."""
    per = last.get("reactions_by_support") or []
    if not rea or not any(s_.get("type") == "FrictionlessSupport" for s_ in per):
        return rea, 0.0
    locs = raw.get("bc_locations") or {}
    tot = [0.0, 0.0, 0.0]
    tang = 0.0
    for s_ in per:
        r = list(s_["r_n"])
        if s_.get("type") == "FrictionlessSupport":
            faces = locs.get(s_["name"]) or []
            n = faces[0].get("normal") if len(faces) == 1 else None
            if not n:
                return rea, 0.0
            dn = sum(a * b for a, b in zip(r, n))
            t = [a - dn * b for a, b in zip(r, n)]
            tang += math.sqrt(sum(x * x for x in t))
            r = [dn * b for b in n]
        tot = [a + b for a, b in zip(tot, r)]
    return tot, tang


def coplanar_supports(raw: dict, last: dict) -> list[list[str]]:
    """Aynı düzlemde (aynı normal ve aynı n·c) yer alan, tepkisi okunan mesnet grupları (≥ 2 mesnet). Bitişiklerse
    ortak kenar düğümlerinin tepkisi iki kez sayılır; normali aynı olduğundan izdüşümle ayıklanamaz."""
    locs = raw.get("bc_locations") or {}
    planes = []
    for s_ in last.get("reactions_by_support") or []:
        faces = locs.get(s_.get("name")) or []
        if len(faces) != 1 or not faces[0].get("normal") or not faces[0].get("c"):
            continue
        n, c = faces[0]["normal"], faces[0]["c"]
        planes.append((s_["name"], n, sum(a * b for a, b in zip(n, c))))
    groups = []
    used = set()
    for i, (a, na, da) in enumerate(planes):
        if a in used:
            continue
        g = [a]
        for b, nb, db in planes[i + 1:]:
            dot = sum(x * y for x, y in zip(na, nb))
            if b not in used and abs(abs(dot) - 1) < 1e-6 and abs(da - dot * db) < 1e-3 * max(1.0, abs(da)):
                g.append(b)
        if len(g) > 1:
            used.update(g)
            groups.append(g)
    return groups


def energy_error(levels: list[dict], h: list[float]) -> dict | None:
    """Zienkiewicz–Zhu (1987) enerji normu bağıl hatası η ve mesh ile azalma hızı k (η ∝ h^k, log-log en küçük
    kareler). A priori kestirim ‖e‖_E ≤ C·h^min(p, λ): düzgün çözümde k ≈ eleman mertebesi p (kuadratikte 2),
    tekillik varsa k ≈ λ < 1 (90° iç köşede λ ≈ 0,545). Global bir ölçüdür; yerel tepe gerilmesinin hatası değildir."""
    zs = [(hh, lv["zz"]) for hh, lv in zip(h, levels) if isinstance(lv.get("zz"), dict)]
    pts = [(hh, z["eta_pct"]) for hh, z in zs if (z.get("eta_pct") or 0) > 0]
    power = 1.0
    if pts:
        out = {"eta_pct": [round(e, 4) for _, e in pts], "h_mm": [round(x, 4) for x, _ in pts],
               "fine_eta_pct": round(pts[-1][1], 4)}
    else:
        # Gerinim enerjisi okunamadıysa (2024 R1 API'sinde yok): ΣSERR ∝ ‖e‖² ∝ h^2k, eğim/2 = k
        pts = [(hh, z["serr_sum"]) for hh, z in zs if (z.get("serr_sum") or 0) > 0]
        if not pts:
            return None
        power = 0.5
        out = {"serr_sum": [e for _, e in pts], "h_mm": [round(x, 4) for x, _ in pts], "fine_serr": pts[-1][1]}
    if len(pts) >= 2:
        xs = [math.log(x) for x, _ in pts]
        ys = [math.log(e) for _, e in pts]
        mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
        sxx = sum((x - mx) ** 2 for x in xs)
        if sxx > 0:
            k = power * sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
            out["rate"] = round(k, 3)
            # Adım adım hızlar: kaba seviyeler asimptotik öncesidir, son adım eğilimi gösterir (25.11, 8 kıyas:
            # düzgünlerde 3,3 → 2,6 gibi 2'ye yukarıdan iner; keskin köşede 0,74 → 0,63, kuram 0,545; tam plakada
            # 3,05 → 1,97 → 1,39: ankastre kenarın tekilliği inceldikçe enerji hatasına hâkim olmaya başlar).
            steps = [power * (ys[i] - ys[i + 1]) / (xs[i] - xs[i + 1]) for i in range(len(xs) - 1)
                     if xs[i] != xs[i + 1]]
            if steps:
                out["step_rates"] = [round(s_, 3) for s_ in steps]
                out["last_rate"] = round(steps[-1], 3)
            out["regime"] = ("düzgün (eleman mertebesine yakın)" if k >= 1.5 else
                             "tekillik ya da çözülmemiş yerel bölge baskın" if k < 1.0 else "ara")
    return out


def symmetry_hint(raw: dict, res: dict) -> str | None:
    """Düğüm sınırı çözünürlüğü kısıtladıysa ve modelde simetri mesnedi yoksa yarım/çeyrek model önerisi.

    Öğrenci lisansında (128 bin düğüm) belirsizliği büyük tutan şey çoğu zaman mesh değil düğüm bütçesidir
    (L-braket R5: GCI %8). Bir simetri düzlemi düğüm sayısını yarıya indirir; aynı bütçeyle eleman boyu ≈ 2^(1/3)
    = 1,26 kat küçülür. Araç geometriyi okumadığı için simetrinin varlığını bilemez; yalnız öneri yapar."""
    if raw.get("symmetry_bcs"):
        return None
    lv = raw.get("levels") or []
    rs = raw.get("radius_series") or {}
    limited = (any("dugum limiti" in str(x.get("skipped", "")) for x in lv + list(rs.get("levels") or []))
               or rs.get("global_coarsened_from_mm") is not None)
    if not limited:
        return None
    ds = res.get("design_stress") or res.get("indicative_stress") or {}
    wide = ds.get("gci_pct") is None or ds.get("gci_pct") > 2.0 or not str(ds.get("verdict", "güvenilir")).startswith("güvenilir")
    if not wide:
        return None
    return ("Düğüm sınırına ulaşıldı ve çözünürlük bununla kısıtlandı. Parça, malzeme ve yük bir düzleme göre "
            "simetrikse yarım model (simetri düzlemine Frictionless Support) düğüm sayısını yarıya, çeyrek model "
            "dörtte birine indirir; aynı bütçeyle kritik bölge daha ince çözülür. Simetri yoksa bu öneriyi yok say.")


def principal_at_design(res: dict, raw: dict) -> dict | None:
    """Tasarım değerinin okunduğu serideki en büyük asal gerilme (S1) maksimumu.

    Peterson/Roark Kt'leri en büyük asal gerilmeye göre tanımlıdır; çok eksenli tepede (mil omzu, kalın levhada
    delik kenarının orta düzlemi) von Mises daha düşüktür (25.11: K4 omuzda vM 152,7, S1 168,3 MPa). El hesabı bu
    tanımla kıyaslanmalıdır. S1 modelin GLOBAL maksimumudur; bu yüzden yalnız tepe tekil sayılmadığında (global
    maksimum ya da radyus serisi) kullanılır, bölge dışı/probe değerlerinde None."""
    ds = res.get("design_stress") or {}
    src = ds.get("source")
    if src == "radius_peak":
        lv = [x for x in (raw.get("radius_series") or {}).get("levels", []) if "max_vm" in x]
    elif src == "max_von_mises":
        lv = [x for x in raw.get("levels", []) if "max_vm" in x]
    else:
        return None
    # Tercih: von Mises tepesinin düğümündeki S1 (s1_at_peak). Yalnız global S1 maksimumu varsa (eski koşular) o
    # da tepedeki değerin üst sınırıdır; ama tekil bir kenardan gelebileceği için yalnız tepe tekil değilken ve
    # global S1, tepe S1 bilgisi olmadığında kullanılır.
    if lv and all(x.get("s1_at_peak") is not None for x in lv):
        key, where = "s1_at_peak", "tepe düğümü"
    elif lv and all(x.get("max_s1") is not None for x in lv):
        key, where = "max_s1", "global maksimum (tepe düğümü okunmadı)"
    else:
        return None
    return {"values": [round(x[key], 3) for x in lv], "fine_mpa": round(lv[-1][key], 3), "source": src,
            "where": where}


def cross_check(res: dict) -> dict | None:
    """Üç bağımsız mesh göstergesinin (GCI, LSR, ZZ) ve tekillik kararının tutarlılığı.

    - LSR (tüm seviyeler, saçılmayı görür) GCI'nin belirgin üstündeyse GCI iyimser olabilir.
    - ZZ hızı k < 1 ise enerji hatasına tekil bir bölge hâkim; araç tekillik/radyus görmediyse bu bir çelişkidir
      (ör. dışlama bölgesi içinde kalan bir kenar). Tekillik varken k ≥ 1,5 çelişki değildir: tekil bölge küçükse
      global enerjiye katkısı da küçüktür."""
    items, warn, zz_sing = [], False, False
    ds = res.get("design_stress") or {}
    q = (res.get("quantities") or {}).get(ds.get("source") or "") or {}
    lsr = q.get("lsr") or {}
    g, L = ds.get("gci_pct"), lsr.get("U_pct")
    if g is not None and L is not None:
        big = L > 1.5 * g and L - g > 0.5
        # Yalnız LSR'nin kendi güvenilir saydığı uydurmada (Fs = 1,25) uyarı: düzensiz veride LSR tasarımı gereği
        # ihtiyatlıdır (Fs = 3). Delikli plaka (25.11): GCI p = 3,8 ile %0,19, LSR %2,45; LSR'nin h→0 değeri
        # 125,33 MPa, Peterson 125,32 MPa: gerçek hata (%1,7) GCI bandının dışında, LSR bandının içinde.
        bad = big and bool(lsr.get("reliable"))
        warn |= bad
        items.append(f"LSR %{L:.2f} / GCI %{g:.2f}: " + (
            "LSR belirgin büyük, GCI iyimser olabilir (bandın üst ucunu LSR'den al)" if bad else
            "LSR düzensiz veride ihtiyatlı (Fs = 3), çelişki değil" if big else "tutarlı"))
    ee = res.get("energy_error") or {}
    k = ee.get("rate")
    if k is not None:
        sing = res.get("singularity") or {}
        local = bool(sing.get("detected") or sing.get("kind") in ("geometrik", "çözülmemiş radyus")
                     or sing.get("resolved_radius") or res.get("radius_series"))
        if not local and k < 1.0:
            warn = True
            zz_sing = True
            items.append(f"ZZ hızı k = {k:.2f} < 1 tekil bir bölgeye işaret ediyor ama tepe tekil sayılmadı: "
                         "dışlama bölgesi içinde ya da tepe dışında bir tekillik olabilir")
        elif local and k < 1.5:
            items.append(f"ZZ hızı k = {k:.2f}: tekillik/radyus kararıyla tutarlı")
        elif local:
            items.append(f"ZZ hızı k = {k:.2f}: tekil bölge küçük, global enerjiye katkısı az")
        else:
            items.append(f"ZZ hızı k = {k:.2f}: düzgün çözüm, tekillik yok kararıyla tutarlı")
    if not items:
        return None
    out = {"ok": not warn, "items": items}
    if zz_sing:
        out["zz_singular"] = True
    if g is not None and L is not None and bad:
        out.update({"gci_optimistic": True, "lsr_pct": round(L, 3)})
    return out


def pivot_hint(raw: dict, out: dict) -> None:
    """Çözücü 'pivot' hatası = model yeterince tutulmamış (rijit cisim hareketi). Çok gövdeli modelde en sık neden
    gövdeler arası bağlantı (temas/mafsal) eksikliğidir. FreeCAD-library menteşesi (02.12): 3 gövde, boşluklu pim,
    otomatik temas yok -> Mechanical yalnız 'pivot warnings or errors' diyordu."""
    if not any("pivot" in str(e).lower() for e in raw.get("errors", [])):
        return
    import re
    m = re.search(r"degree of freedom of node \d+ located in ([^.|\s]+)", " ".join(str(e) for e in raw.get("errors", [])))
    yer = (f" Mechanical sorunlu düğümü '{m.group(1).split('|')[0]}' gövdesinde gösteriyor: önce o gövdenin "
           "bağlantılarına ve mesnetlerine bak.") if m else ""
    con = raw.get("connections") or {}
    nb = con.get("bodies") or 0
    nc = len([c for c in (con.get("contacts") or []) + (con.get("joints") or []) + (con.get("beams") or [])
              if not c.get("suppressed")])
    if nb > 1 and nc < nb - 1:
        out["findings"].append(
            f"Çözücü pivot hatası verdi: model {nb} gövdeli ama yalnız {nc} etkin bağlantı (temas/mafsal) var; "
            f"{nb} gövdeyi birbirine bağlamak için en az {nb - 1} gerekir. Bağlantısız gövde serbestçe hareket edebilir "
            "(rijit cisim hareketi). Gövdeler arasına temas ya da mafsal ekle (Connections), boşluklu pim/delikte "
            "temas otomatik oluşmaz; ya da her gövdeyi ayrıca mesnetle." + yer)
    else:
        out["findings"].append(
            "Çözücü pivot hatası verdi: model yeterince tutulmamış (rijit cisim hareketi). Mesnetlerin parçayı altı "
            "serbestlik derecesinde de tuttuğunu kontrol et; yalnız sürtünmesiz mesnet varsa dönme ve kayma "
            "serbest kalabilir. Çok gövdeli modelde temasların hangi gövde çiftlerini bağladığını da kontrol et: bir "
            "gövdenin bağlantıları yalnız kendi içinde dönmesine izin veriyor olabilir (ör. delikte bonded pim)." + yer)


def evaluate(raw: dict, cfg: dict) -> dict:
    levels = [lv for lv in raw.get("levels", []) if "max_vm" in lv]
    tol = float(cfg.get("gci_tol_pct", 5.0))
    out = {"analysis": raw.get("analysis"), "levels": raw.get("levels", []),
           "warnings": list(raw.get("warnings", [])), "errors": list(raw.get("errors", [])),
           "findings": [], "bcs": _bcs(raw)}
    pivot_hint(raw, out)
    if len(levels) < 2:
        allv = raw.get("levels", [])
        first_skip = next((x for x in allv if "dugum limiti" in str(x.get("skipped", ""))), None)
        if first_skip is not None and len(levels) == 0:
            # NIST CTC-02/04 (25.11): yüzlerce küçük delik mesh'i belirliyor; 114 mm global boyda bile 157 bin düğüm
            out["errors"].append(
                "Parça en kaba mesh'te bile düğüm sınırına sığmıyor ("
                + f"{int(first_skip.get('nodes', 0)):,}".replace(",", ".")
                + f" düğüm, eleman boyu {float(first_skip.get('element_size_mm', 0)):g} mm): küçük özellikler "
                "(delikler, radyuslar, pahlar) mesh'i belirliyor, global boyu büyütmek düğüm sayısını düşürmüyor. "
                "İncelenen bölgeyle ilgisiz küçük özellikleri bastır (defeaturing), parçanın yalnız ilgili bölümünü "
                "modelle ya da simetri kullan.")
        else:
            out["errors"].append("En az iki çözülmüş mesh seviyesi gerekli.")
        return out
    # Temsili eleman boyu: yerel incelmede sicak bolgedeki eleman boyu, global incelmede (1/N)^(1/3)
    if raw.get("mode") == "local":
        h = [float(lv.get("h_eff_mm") or lv["element_size_mm"]) for lv in levels]
    else:
        h = [rep_h(lv["nodes"]) for lv in levels]
    out["mode"] = raw.get("mode", "global")
    if raw.get("extra_level"):
        out["extra_level"] = raw["extra_level"]

    dfm = _quantity("max_def", "mm", levels, tol, h)
    vm = _quantity("max_vm", "MPa", levels, tol, h)
    vmo = _quantity("max_outside_zone.value", "MPa", levels, tol, h)
    z1 = ((levels[-1].get("max_outside_zone") or {}).get("value")) if levels else None
    z2 = ((levels[-1].get("max_outside_zone_125") or {}).get("value")) if levels else None
    if z1 and z2:
        # Bölge 1,25 kat genişletilince okunan en büyük gerilme: farkı dışlama mesafesi seçimine duyarlılıktır
        # (uç etkisi kalıntısı ya da bölge sınırına yakın gerçek bir yığılma). Yalnız raporlanır: önceden yazılan
        # kural (v₂ ve U = max(GCI, fark)) 19 kör vakada kapsamayı 13'ten 16'ya çıkardı ama keskin eğri çubukta
        # genişleyen bölge tepe bölgesini yuttu (%−0,4 → %−44); kabul ölçütü tutmadı (23.12).
        vmo["zone_125"] = {"value": float(z2), "diff_pct": round(100.0 * (z1 - z2) / z1, 3)}
    vpr = _quantity("probe.value", "MPa", levels, tol, h)
    vaw = _quantity("max_away_from_peak.value", "MPa", levels, tol, h)
    out["quantities"] = {"max_deformation": dfm, "max_von_mises": vm, "von_mises_outside_zone": vmo,
                         "von_mises_probe": vpr, "von_mises_away_from_peak": vaw}
    out["probe_xyz_mm"] = raw.get("probe_xyz_mm")
    ee = energy_error(levels, h)
    if ee:
        out["energy_error"] = ee

    # ---- tekillik kararı
    last = levels[-1]
    loc = last.get("max_location") or {}
    near_bc = loc.get("dist_to_bc_mm") is not None and loc["dist_to_bc_mm"] <= float(cfg["exclusion_mm"])
    # Büyüme üssü: sigma ~ h^(-q). 90° iç köşede elastisite teorisi q ≈ 0.455 (Williams 1952); yakınsayan
    # büyüklükte q -> 0. Hem uçtan uca hem adım adım hesaplanır (hızlanan artış = asimptotik değil).
    q_exp = None
    vv = vm["values"]
    if len(vv) >= 2 and vv[0] > 0 and h[0] != h[-1]:
        q_exp = math.log(vv[-1] / vv[0]) / math.log(h[0] / h[-1])
        out["vm_growth_exponent"] = round(q_exp, 3)
        out["vm_growth_steps"] = [round(math.log(vv[i + 1] / vv[i]) / math.log(h[i] / h[i + 1]), 3)
                                  for i in range(len(vv) - 1) if vv[i] > 0 and h[i] != h[i + 1]]
    unreliable = not vm["verdict"].startswith("güvenilir")
    # Sınır şartı kenarında mesnet yakınlığı zaten güçlü kanıt: eşik 0.05 (adım başı ~%2 artış).
    if unreliable and near_bc and q_exp is not None and q_exp > 0.05:
        out["singularity"] = {
            "detected": True, "kind": "sınır şartı",
            "location_mm": loc.get("xyz_mm"), "dist_to_bc_mm": round(loc["dist_to_bc_mm"], 3),
            "growth_exponent": round(q_exp, 3),
            "why": "Maksimum gerilme mesh inceldikçe artıyor, yakınsamıyor ve bir mesnet/yük yüzeyinin "
                   f"{cfg['exclusion_mm']:g} mm yakınında. Bu bir sınır şartı tekilliğidir; değeri fiziksel değil."}
        out["findings"].append("Maksimum von Mises bir TEKİLLİK: tasarım değeri olarak kullanılamaz. "
                               "Bağlantı bölgesi (cıvata, kaynak, yatak) bu modelle değerlendirilemez; ayrıca incele.")
    elif unreliable and q_exp is not None and q_exp > 0.1 and _looks_like_radius(levels, out.get("vm_growth_steps")):
        rad = _max_face_radius(levels)
        hf = float(levels[-1].get("element_size_mm") or 0.0)
        out["singularity"] = {
            "detected": False, "unresolved": True, "kind": "çözülmemiş radyus",
            "location_mm": loc.get("xyz_mm"), "growth_exponent": round(q_exp, 3), "radius_mm": rad,
            "why": ("Maksimum gerilme hâlâ artıyor ama artış hızı azalıyor (adım üsleri "
                    f"{out.get('vm_growth_steps')}); bu bir tekillik değil, mesh'in henüz çözemediği bir "
                    "gerilme yığılması (radyus/çentik)."
                    + (f" Radyus {rad:g} mm, en ince eleman {hf:g} mm: radyusta yalnızca ~{rad * 1.5708 / hf:.0f} "
                       "eleman var (en az 8 önerilir)." if rad and hf else ""))}
        out["findings"].append("ÇÖZÜNÜRLÜK YETERSİZ: kritik nokta bir radyusta ve gerilme henüz yakınsamadı. "
                               "Radyus yüzüne yerel eleman boyutu ver (yarıçap/4 ya da daha küçük) veya mesh seviyesi ekle. "
                               "Başka noktalardan okunan değerler bu noktadan düşük olduğu için tasarım değeri olarak kullanılmaz.")
    elif unreliable and q_exp is not None and (q_exp > 0.1 or _steady_growth(out.get("vm_growth_steps"))):
        out["singularity"] = {
            "detected": True, "kind": "geometrik",
            "location_mm": loc.get("xyz_mm"), "growth_exponent": round(q_exp, 3),
            "why": f"Maksimum gerilme mesh inceldikçe büyüyor (σ ∝ h^-{q_exp:.2f}) ve hiçbir mesnet/yük "
                   "yüzeyine yakın değil. Büyük ihtimalle radyussuz bir iç köşe (keskin kenar): elastik çözümde "
                   "gerilme sonsuz, mesh ne kadar incelirse o kadar büyür."}
        out["findings"].append("Maksimum von Mises bir GEOMETRİK TEKİLLİK (keskin köşe). Bu köşenin gerilmesi "
                               "bu modelle belirlenemez; gerçek imalat radyusunu modelleyip tekrar kontrol et. "
                               "Yorulma çatlakları genellikle böyle köşelerden başlar.")
    else:
        out["singularity"] = {"detected": False}

    # ---- güvenilir tasarım gerilmesi: aday listesi + karar izi
    kind = out["singularity"].get("kind")
    h_coarse = float(levels[0].get("element_size_mm") or 0.0)
    sing_xyz = out["singularity"].get("location_mm")
    cand_loc = {
        "von_mises_probe": raw.get("probe_xyz_mm"),
        "von_mises_outside_zone": (last.get("max_outside_zone") or {}).get("xyz_mm"),
        "von_mises_away_from_peak": (last.get("max_away_from_peak") or {}).get("xyz_mm"),
        "max_von_mises": loc.get("xyz_mm"),
    }
    names = {"max_von_mises": "Global maksimum", "von_mises_probe": "Sabit nokta (probe)",
             "von_mises_outside_zone": "Bölge dışı maksimum", "von_mises_away_from_peak": "Tepe dışı maksimum"}
    if kind == "sınır şartı":
        order = ["von_mises_probe", "von_mises_outside_zone", "von_mises_away_from_peak"]
    elif kind == "geometrik":
        order = ["von_mises_probe", "von_mises_away_from_peak", "von_mises_outside_zone"]
    else:
        order = ["max_von_mises", "von_mises_probe", "von_mises_outside_zone"]
    trace, design = [], None
    rsr = _radius_series(raw, tol) if kind == "çözülmemiş radyus" else None
    if rsr is not None:
        out["radius_series"] = rsr
    rq = (rsr or {}).get("quantity")
    # Global tepe tekil, tasarım değerinin alınacağı bölge dışı tepe bir radyusta: şablon o radyusu yerel olarak
    # çözdü (NIST FTC-09, 25.11). Tekillik kararı aynen kalır; radyus serisi yakınsadıysa ilk aday olur.
    gv = out["quantities"]["max_von_mises"].get("verdict", "")
    if (kind is None and raw.get("radius_series") and "radius_peak" not in out["quantities"]
            and (raw.get("radius_trigger") or {}).get("source", "global") == "global"
            and (gv not in ("güvenilir", "güvenilir (küçük değişim)") or _series_above_global(raw, tol, out))):
        # Global seri temiz yakınsadıysa (delikli plaka) ona dokunulmaz; yalnız salınımlı/geniş/yakınsamamışsa.
        # Global seri tekil/çözülmemiş sayılmadı (örn. salınımlı) ama şablon radyusu yine de yerel olarak çözdü:
        # yakınsadıysa en iyi aday odur (NIST CTC-05, 26.11: global 2,39 → 2,28 → 2,42 salınım, mesh incelmiyordu).
        rsg = _radius_series(raw, tol)
        rqg = (rsg or {}).get("quantity")
        if rqg and rqg["verdict"].startswith("güvenilir") and rsg.get("peak_on_radius"):
            out["radius_series"] = rsg
            out["quantities"]["radius_peak"] = rqg
            cand_loc["radius_peak"] = rsg.get("location_mm")
            names["radius_peak"] = "Radyustaki tepe (yerel sıklaştırma)"
            if rqg.get("confidence") == "yüksek":
                rqg["confidence"] = "orta"
            order = ["radius_peak"] + order
    if kind in ("sınır şartı", "geometrik") and (raw.get("radius_trigger") or {}).get("source") == "bolge_disi":
        rso = _radius_series(raw, tol)
        if rso is not None:
            out["radius_series"] = rso
            rqo = rso.get("quantity")
            if rqo and rqo["verdict"].startswith("güvenilir") and rso.get("peak_on_radius"):
                out["quantities"]["radius_peak"] = rqo
                cand_loc["radius_peak"] = rso.get("location_mm")
                names["radius_peak"] = "Bölge dışı radyustaki tepe (yerel sıklaştırma)"
                if rqo.get("confidence") == "yüksek":
                    rqo["confidence"] = "orta"
                order = ["radius_peak"] + order
                out["findings"].append(
                    f"Tekil tepe dışındaki en yüksek gerilme R = {rso.get('radius_mm'):g} mm radyusta; yerel "
                    f"sıklaştırmayla yakınsadı (radyus boyunca {rso['elements_on_arc'][-1]} eleman). Tasarım değeri "
                    "bu noktadan alındı.")
            else:
                trace.append({"source": "radius_peak", "name": "Bölge dışı radyustaki tepe (yerel sıklaştırma)",
                              "accepted": False,
                              "reason": ("yerel seri 3 seviyeye ulaşamadı" if not rqo else
                                         f"yerel seri yakınsamadı ({rqo['verdict']})")})
                if rqo:
                    out["quantities"]["radius_peak"] = rqo
    if rq and rq["verdict"].startswith("güvenilir") and rsr.get("peak_on_radius"):
        # Radyus yerel sıklaştırmayla çözüldü: tepe gerçek bir gerilme yığılması, tasarım değeri o.
        out["quantities"]["radius_peak"] = rq
        cand_loc["radius_peak"] = rsr.get("location_mm")
        names["radius_peak"] = "Radyustaki tepe (yerel sıklaştırma)"
        if rq.get("confidence") == "yüksek":
            rq["confidence"] = "orta"   # yalnız radyus inceldi: GCI'nin sistematik incelme varsayımı kısmen
        rad = rsr.get("radius_mm")
        out["singularity"] = {
            "detected": False, "resolved_radius": True, "kind": None, "radius_mm": rad,
            "location_mm": rsr.get("location_mm"),
            "why": (f"Global seride radyusta çözünürlük yetersizdi; R = {rad:g} mm yüzüne yerel eleman boyu "
                    f"{rsr['sizes_mm']} mm verilerek gerilme yakınsatıldı (radyus boyunca "
                    f"{rsr['elements_on_arc'][-1]} eleman). Bu gerçek bir gerilme yığılmasıdır.")}
        # Global serinin "çözünürlük yetersiz" bulgusu artık geçersiz; raporda çelişki olmasın.
        out["findings"] = [f for f in out["findings"] if not f.startswith("ÇÖZÜNÜRLÜK YETERSİZ")]
        out["findings"].append("Kritik nokta radyusta; yerel sıklaştırma ile yakınsadı. Tasarım değeri bu "
                               "noktadan alındı (gerilme yığılması gerçek, tekillik değil).")
        kind = None
        trace.append({"source": "max_von_mises", "name": names["max_von_mises"], "accepted": False,
                      "reason": "global seride radyusta çözünürlük yetersiz; yerel seri kullanıldı"})
        order = ["radius_peak"]
    elif kind == "çözülmemiş radyus":
        trace.append({"source": "max_von_mises", "name": names["max_von_mises"], "accepted": False,
                      "reason": "kritik nokta, ama henüz yakınsamadı (çözünürlük yetersiz)"})
        if rsr is not None:
            why = ("yerel seri 3 seviyeye ulaşamadı" if not rq else
                   "tepe yerel seride radyustan kaydı" if not rsr.get("peak_on_radius") else
                   f"yerel seri de yakınsamadı ({rq['verdict']})")
            trace.append({"source": "radius_peak", "name": "Radyustaki tepe (yerel sıklaştırma)",
                          "accepted": False, "reason": why})
        for key in ("von_mises_probe", "von_mises_outside_zone", "von_mises_away_from_peak"):
            trace.append({"source": key, "name": names[key], "accepted": False,
                          "reason": "kritik noktadan düşük; tasarım değeri olarak kullanmak ihtiyatsız olur"})
        order = []
        if rq:
            out["quantities"]["radius_peak"] = rq
            steps = [round(b - a, 2) for a, b in zip(rq["values"][-3:], rq["values"][-2:])]
            accel = (rq.get("gci") or {}).get("accelerating")
            out["findings"] = [f for f in out["findings"] if not f.startswith("ÇÖZÜNÜRLÜK YETERSİZ")]
            out["findings"].append(
                f"ÇÖZÜNÜRLÜK YETERSİZ: radyus yüzü {rsr['sizes_mm']} mm yerel eleman boyuyla inceltildi "
                f"(radyus boyunca {rsr['elements_on_arc'][-1]} eleman), ama tepe gerilme yakınsamadı "
                f"({' → '.join(f'{v:.1f}' for v in rq['values'])} MPa"
                + (f"; son adımlar {steps} MPa, giderek büyüyor" if accel else "") + "). "
                + ("Hacim büyüme oranı düşürülmüş olmasına rağmen yakınsamadı: radyusa komşu yüzleri de inceltmek ya da "
                   "radyus merkezli bir etki küresi (sphere of influence) gerekir. "
                   if rsr.get("adaptive_sizing") == "False" and rsr.get("growth_rate") else
                   "Olası neden: yalnız radyus yüzeyi inceldiği için yüzeyin altındaki hacim kaba kalıyor ve gerilme "
                   "gradyanı içeri doğru çözülemiyor (bu koşuda hacim büyüme oranı etkin değildi). ")
                + "Son değer bir alt sınırdır, el hesabıyla karşılaştır.")
        mv = rq or out["quantities"]["max_von_mises"]
        out["indicative_stress"] = {"source": "radius_peak" if rq else "max_von_mises",
                                    "value_mpa": round(mv["values"][-1], 3),
                                    "gci_pct": mv.get("gci", {}).get("gci_fine_pct"), "verdict": mv["verdict"],
                                    "note": ("Yerel sıklaştırmaya rağmen yakınsamadı; değer gösterge niteliğinde. "
                                             "Mesh seviyesi ekle veya el hesabıyla karşılaştır." if rq else
                                             "Alt sınır: gerçek değer bundan yüksek. Radyusa yerel sıklaştırma "
                                             "yapıp tekrar çalıştır.")}
    elif kind:
        trace.append({"source": "max_von_mises", "name": names["max_von_mises"], "accepted": False,
                      "reason": f"tekillik ({kind}), q = {q_exp:.2f}"})
    for key in order:
        qq = out["quantities"][key]
        reason = None
        if len(qq["values"]) < 3:
            reason = "en az 3 seviyede değer yok" if qq["values"] else "veri yok"
        elif key in ("von_mises_outside_zone", "von_mises_away_from_peak") and _in_bc_zone(levels, key, float(cfg["exclusion_mm"])):
            reason = f"en az bir seviyede okuma mesnet/yük bölgesinde (< {float(cfg['exclusion_mm']):g} mm): tekil alan"
        elif kind == "geometrik" and sing_xyz and cand_loc.get(key) and h_coarse > 0 \
                and _dist(cand_loc[key], sing_xyz) <= 2 * h_coarse:
            reason = (f"konumu tekil noktaya {_dist(cand_loc[key], sing_xyz):.1f} mm uzaklıkta "
                      f"(< 2 × {h_coarse:g} mm): tekil alanın içinde")
        elif not qq["verdict"].startswith("güvenilir"):
            reason = qq["verdict"]
        gtxt = qq.get("gci", {}).get("gci_fine_pct")
        if reason or design:
            trace.append({"source": key, "name": names[key], "accepted": False,
                          "reason": reason or "daha öncelikli aday seçildi", "gci_pct": gtxt})
            continue
        design = (key, qq)
        trace.append({"source": key, "name": names[key], "accepted": True,
                      "reason": f"{qq['verdict']}, GCI %{gtxt}", "gci_pct": gtxt})
    # Nominal yük yoğunluğu alt sınırı (ön kayıt PROGRESS 26.12; zorlama testi 26.12 hata 1): bölge dışı/tepe
    # dışı okuma, dışlama bölgeleri yükün geçtiği kesiti tümüyle yuttuğunda başka bir bölgeye kayar (kademeli
    # çubuk: dar bölüm 100 MPa, okuma geniş bölümde 61,5). Yük yüzündeki ortalama yük yoğunluğu |F|/A, taranmayan
    # bölgede en az bu mertebede gerilme olduğunu söyler; okunan değer bunun %80'inin altındaysa değer verilmez.
    if design and design[0] in ("von_mises_away_from_peak", "von_mises_outside_zone"):
        snom = nominal_load_stress(raw)
        dv = design[1]["values"][-1]
        if snom and dv < 0.8 * snom:
            trace.append({"source": design[0], "accepted": False,
                          "reason": f"{dv:.4g} MPa < 0,8·|F|/A = {0.8 * snom:.4g} MPa: okuma yük yolunu kaçırdı"})
            out["findings"].append(
                f"Okunan değer ({dv:.4g} MPa) yük yüzündeki ortalama yük yoğunluğunun (|F|/A = {snom:.4g} MPa) "
                "altında. Mesnet/yük yüzleri ve tekil nokta çevresindeki dışlama bölgeleri yükün geçtiği kesiti "
                "yutmuş olabilir; taranmayan bölgede gerilme en az bu mertebede. Tasarım değeri verilmedi. Yüklü "
                "bölümü uzat, tekil köşeye gerçek radyusunu ver ya da o kesitte sabit bir nokta (probe) oku.")
            design = None
    # İkinci güvenlik katmanı (ön kayıt PROGRESS 25.12-2): tekillik sınıflandırması yanlışsa tepe dışı değer
    # emniyetsiz olur (Inglis Kt 7 eski kod: 22,5 / 133 = 0,17, tam çözüm 140 MPa). Gerçek keskin köşelerde oran
    # 0,59–0,71 ölçüldü. Fiziksel bir ayırt edici değil, ihtiyatlı filtre: oran < 0,3 ise tasarım değeri verilmez.
    if design and kind == "geometrik" and design[0] == "von_mises_away_from_peak":
        pk = vm["values"][-1] if vm["values"] else 0.0
        ratio = design[1]["values"][-1] / pk if pk > 0 else 1.0
        if ratio < 0.3:
            trace.append({"source": design[0], "accepted": False,
                          "reason": f"tepe dışı/tepe oranı {ratio:.2f} < 0,3: tekillik yanlış sınıflandırılmış olabilir"})
            out["findings"].append(
                f"Tepe dışı değer tepenin yalnız %{100 * ratio:.0f}'i. Tepe gerçekten tekil bir köşe değil de çözülmemiş "
                "bir çentik/radyus ise gerçek gerilme tepe değerine yakındır ve tepe dışı değer emniyetsiz olur; bu "
                "yüzden tasarım değeri verilmedi. Tepe noktasının geometrisini kontrol et (keskin köşe mi, eğri yüz mü).")
            design = None
    out["decision_trace"] = trace
    # Ortalamasız/ortalamalı tepe farkı D (ön kayıt 25.12-4, tuttu): şerit ds %19,8 (tepe tam çözümün %16 üstünde),
    # referansa ±%3 içindeki 7 vakada ≤ %0,5. Süreksizliği gösterir; düşük tahmini göstermez (Inglis Kt 7 kaba
    # seri D = 0, hata %−5). Karar değişmez, bulgu olarak raporlanır.
    du = [100.0 * (lv["max_vm_unavg"] - lv["max_vm"]) / lv["max_vm"] for lv in levels
          if lv.get("max_vm_unavg") and lv.get("max_vm")]
    if du:
        out["unaveraged_diff_pct"] = [round(x, 2) for x in du]
        # Eğilim q_D = d ln D / d ln h (son üç seviye, log-log EKK; GPT 25.12): > 0,3 azalan, |q| ≤ 0,2 kalıcı,
        # < −0,3 artan hassasiyet. Yardımcı teşhis: tekillik türü ya da güvenilirlik kararı bundan verilmez.
        hd = [(float(lv["element_size_mm"]), d_) for lv, d_ in
              zip([lv for lv in levels if lv.get("max_vm_unavg") and lv.get("max_vm")], du)][-3:]
        if du[-1] > 5.0 and len(hd) >= 3 and all(d_ > 0.5 for _, d_ in hd) and hd[0][0] > hd[-1][0]:
            xs, ys = [math.log(a) for a, _ in hd], [math.log(b) for _, b in hd]
            mx, my = sum(xs) / 3, sum(ys) / 3
            sxx = sum((x - mx) ** 2 for x in xs)
            if sxx > 0:
                q = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
                lab = ("azalan" if q > 0.3 else "kalıcı" if abs(q) <= 0.2 else "artan" if q < -0.3 else "belirsiz")
                out["unaveraged_trend"] = {"q_d": round(q, 3), "label": lab}
        if design and design[0] == "max_von_mises" and du[-1] > 5.0:
            out["findings"].append(
                f"Tepede ortalamasız gerilme ortalamalıdan %{du[-1]:.1f} yüksek"
                + (" ve fark mesh inceldikçe büyüyor" if len(du) >= 2 and du[-1] > du[0] else "")
                + ": tepede gerilme süreksizliği var (kısmi yük kenarı, kesit/malzeme geçişi ya da tekil nokta). "
                "Ortalamalı tepe yakınsıyor görünse de doğru olmayabilir: kör şerit yükü vakasında D %19,8 iken tepe "
                "tam çözümün %16 üstündeydi. Yük kenarına yerel sıklaştırma ver ya da tepeyi kenardan uzakta oku.")
    if design:
        key, qq = design
        g = qq.get("gci", {})
        val = qq["conservative_value"]
        out["design_stress"] = {"source": key, "value_mpa": round(val, 3), "fine_mesh_mpa": round(qq["values"][-1], 3),
                                "extrapolated_mpa": round(g["extrapolated"], 3) if g.get("extrapolated") else None,
                                "gci_pct": g.get("gci_fine_pct"), "verdict": qq["verdict"],
                                "confidence": qq.get("confidence"), "location_mm": cand_loc.get(key)}
        if key == "von_mises_away_from_peak":
            out["design_stress"]["note"] = ("Tekil köşe hariç parçanın geri kalanındaki en yüksek gerilme. "
                                            "Köşenin kendisi bu modelle değerlendirilemez; radyuslu modelle tekrar kontrol et.")
        sy = cfg.get("yield_mpa")
        if sy:
            out["design_stress"]["safety_factor"] = round(float(sy) / val, 3)
            if val > float(sy):
                out["findings"].append("Tasarım gerilmesi akmayı aşıyor: doğrusal analiz geçersiz, plastisite gerekir.")
    elif kind == "geometrik":
        aw = out["quantities"]["von_mises_away_from_peak"]
        if aw["values"] and not _in_bc_zone(levels, "von_mises_away_from_peak", float(cfg["exclusion_mm"])):
            out["indicative_stress"] = {"source": "von_mises_away_from_peak", "value_mpa": round(aw["values"][-1], 3),
                                        "gci_pct": aw.get("gci", {}).get("gci_fine_pct"), "verdict": aw["verdict"],
                                        "note": "Güvenilir değil, yalnızca gösterge: tekil köşenin etki alanında "
                                                "kalan düğümler hâlâ bu değeri etkiliyor olabilir."}

    # ---- maksimum konumunun seviyeler arası kayması (GCI aynı noktayı varsayar)
    locs = [(lv.get("max_location") or {}).get("xyz_mm") for lv in levels]
    if all(locs) and len(locs) >= 2:
        shift = max(_dist(locs[i], locs[i + 1]) for i in range(len(locs) - 1))
        # Bilgi olarak raporlanır; simetrik ikiz tepelerde (delik iki yanı) büyük kayma normaldir.
        out["max_location_shift_mm"] = round(shift, 2)
    # ---- gerçek incelme oranı (Celik 2008: r > 1.3)
    if len(h) >= 2:
        rr = [h[i] / h[i + 1] for i in range(len(h) - 1) if h[i + 1] > 0]
        out["refinement_ratios"] = [round(r, 3) for r in rr]
        ds_ = out.get("design_stress")
        if ds_ and ds_.get("source") != "radius_peak" and len(rr) >= 2 and min(rr[-2:]) < 1.1:
            # Seviyeler gerçekte incelmediyse (Mechanical'ın eğrilik/yakınlık boyutlandırması baskın) GCI ve
            # tekillik ölçümü anlamsızdır: değer gösterge olur.
            ds_["verdict"] = "şüpheli (mesh gerçekte incelmedi, oran %.2f)" % min(rr[-2:])
            ds_["confidence"] = "düşük"
            out["findings"].append(
                f"Mesh seviyeleri gerçekte incelmedi: düğüm sayısından gerçek oran {min(rr[-2:]):.2f} (hedef 1,5). "
                "Mechanical'ın eğrilik/yakınlık boyutlandırması küçük özelliklerde global boyutu bastırıyor olabilir. "
                "Mesh > Sizing'de Capture Curvature/Proximity ayarlarını kontrol et ya da kritik bölgeye yerel boyut ver.")
        if rr and min(rr) < 1.3:
            out["warnings"].append(f"Gerçek incelme oranı {min(rr):.2f} < 1.3 (Celik 2008): GCI zayıf.")

    # ---- denge
    app = raw.get("applied_force_n")
    rea = last.get("reaction_n")
    rea, tang = frictionless_normal_reaction(raw, last, rea)
    vmag = raw.get("applied_force_vector_mag_n")
    other = raw.get("other_loads") or raw.get("reaction_incomplete")
    if app and rea and any(abs(a) > 0 for a in app) and not vmag and not other:
        resid = [a + r for a, r in zip(app, rea)]
        mag = math.sqrt(sum(a * a for a in app))
        err = 100 * math.sqrt(sum(x * x for x in resid)) / mag
        out["equilibrium"] = {"applied_n": app, "reaction_n": rea, "error_pct": round(err, 3),
                              "ok": err < 1.0}
        if tang:
            out["equilibrium"]["note"] = (
                f"Sürtünmesiz mesnetlerin teğet tepkisi ({tang:.4g} N) çıkarıldı: bu mesnet yalnız normal yönde "
                "kuvvet taşır, teğet bileşen başka mesnetle paylaşılan kenar düğümlerinin iki kez sayılmasıdır.")
        cop = coplanar_supports(raw, last)
        if cop:
            out["equilibrium"]["coplanar_supports"] = cop
        if err >= 1.0 and cop:
            # KOR4 kenar yükü (25.12): taban x = 0'da ikiye bölünmüş, iki sürtünmesiz mesnet; tam yükün altındaki
            # ortak kenarın tepkisi iki mesnette de sayıldı (taban toplamı 1013,9 N / 1000 N, %1,79). Normal
            # izdüşümü bunu gideremez (iki yüzün normali aynı).
            out["findings"].append(
                f"Denge hatası %{err:.2f}. Aynı düzlemde birden çok mesnet var ({'; '.join(', '.join(g) for g in cop)}); "
                "birbirine değiyorlarsa ortak kenar düğümlerinin tepkisi ikisinde de sayılır ve toplam gerçekte "
                "olduğundan büyük görünür. Kurulum büyük ihtimalle doğrudur; kontrol için bu yüzleri tek mesnette "
                "topla ya da tek bir Force Reaction sondasıyla bak.")
        elif err >= 1.0:
            out["findings"].append(f"Denge hatası %{err:.2f}: sınır şartı veya temas kurulumunu kontrol et.")
    elif rea and vmag and not other and not any(abs(a) > 0 for a in (app or [])) \
            and raw.get("applied_force_vector_count") == 1:
        rmag = math.sqrt(sum(r * r for r in rea))
        err = 100 * abs(rmag - vmag) / vmag
        out["equilibrium"] = {"applied_n": None, "applied_mag_n": vmag, "reaction_n": rea,
                              "reaction_mag_n": rmag, "error_pct": round(err, 3), "ok": err < 1.0,
                              "note": "Kuvvet vektörle tanımlı: büyüklükler karşılaştırıldı."}
        if err >= 1.0:
            out["findings"].append(f"Denge hatası %{err:.2f}: sınır şartı veya temas kurulumunu kontrol et.")
    elif rea and (other or (vmag and raw.get("applied_force_vector_count", 0) > 1)):
        out["equilibrium"] = {"skipped": True, "reaction_n": rea,
                              "note": ("Tepkisi okunamayan mesnet var" if raw.get("reaction_incomplete") else
                                       "Basınç/moment/kütle-atalet/termal ya da çoklu vektör yük var ("
                                       + ", ".join(raw.get("other_load_types", [])) + ")")
                                      + "; otomatik denge kontrolü yapılmadı. Toplam tepkiyi el hesabıyla karşılaştır."}

    # ---- mesnet başına tepki ve iç kuvvet oranı Σ|R_i| / |ΣR_i| (aşırı kısıtlama göstergesi)
    per = last.get("reactions_by_support") or []
    if per:
        mags = [math.sqrt(sum(c * c for c in s_["r_n"])) for s_ in per]
        tot = [sum(s_["r_n"][i] for s_ in per) for i in range(3)]
        tmag = math.sqrt(sum(c * c for c in tot))
        ratio = (sum(mags) / tmag) if tmag > 1e-9 else None
        out["support_reactions"] = {"supports": [{"name": s_["name"], "r_n": [round(c, 2) for c in s_["r_n"]],
                                                  "mag_n": round(m, 2)} for s_, m in zip(per, mags)],
                                    "internal_force_ratio": round(ratio, 2) if ratio else None}
        if len(per) >= 2 and (ratio is None or ratio > 3.0):
            out["findings"].append(
                "Mesnetler birbirine karşı çalışıyor: tek tek tepkilerin toplamı net tepkinin "
                + (f"{ratio:.1f} katı".replace(".", ",") if ratio else "çok üstünde (net tepki ≈ 0)")
                + ". Parça aşırı kısıtlanmış olabilir (ör. iki uçtan Fixed). Gerçek bağlantı gerçekten böyle mi? "
                  "Değilse mesnetlerden birini serbestlik bırakan bir tiple değiştir.")

        # Eksen başına iç kuvvet: (Σ|R_a| − |ΣR_a|)/2. Toplam oran ≈ 1 iken de mesnetler bir eksende birbirine
        # karşı çalışabilir (öz test 25.11, K3: yan yüze Fixed, Poisson daralmasını engelledi; y'de ±3808 N,
        # uygulanan yükün %30'u; toplam oran 1,39 < 3 olduğu için önceki kontrol kaçırdı). Eşik %10 ilk ayar.
        if len(per) >= 2 and tmag > 1e-9:
            axes = []
            for i, ax in enumerate("XYZ"):
                internal = (sum(abs(s_["r_n"][i]) for s_ in per) - abs(tot[i])) / 2
                if internal / tmag > 0.10:
                    pair = sorted(per, key=lambda s_: s_["r_n"][i])
                    axes.append((ax, internal, pair[0]["name"], pair[-1]["name"]))
            out["support_reactions"]["axial_internal_n"] = {
                ax: round((sum(abs(s_["r_n"][i]) for s_ in per) - abs(tot[i])) / 2, 2) for i, ax in enumerate("XYZ")}
            if axes and not (ratio is None or ratio > 3.0):
                ax, internal, a_, b_ = max(axes, key=lambda t: t[1])
                pct = f"{100 * internal / tmag:.0f}"
                out["findings"].append(
                    f"Mesnetler {ax} yönünde birbirine karşı çalışıyor: '{a_}' ve '{b_}' arasında ≈ "
                    f"{internal:.0f} N iç kuvvet var (net tepkinin %{pct}'i) ve bu yönde net yük yok. Bir mesnet "
                    "parçanın serbestçe uzamasını/daralmasını (Poisson, ısıl) engelliyor olabilir: parça aşırı kısıtlanmış. "
                    "Gerçek bağlantı bunu yapıyor mu? Değilse o mesneti serbestlik bırakan bir tiple değiştir.")

        # Yük yolu kısa devresi: mesnetler aynı yönde çalışınca oran ≈ 1 kalır, ama biri neredeyse hiç yük
        # taşımıyorsa diğeri yükü parçaya uğramadan alıyor demektir (öz test 17.11: ikinci Fixed %99,9 aldı,
        # tepe 183 → 65 MPa). Eşik %5 ilk ayar.
        if len(per) >= 2 and sum(mags) > 1e-9:
            share = [m / sum(mags) for m in mags]
            out["support_reactions"]["shares"] = [round(x, 4) for x in share]
            # Simetri düzlemindeki Frictionless mesnet yalnız rijit cisim hareketini tutar; yüksüz olması normaldir.
            idle = [s_["name"] for s_, x in zip(per, share)
                    if x < 0.05 and s_.get("type") != "FrictionlessSupport"]
            if idle:
                big = max(zip(share, per), key=lambda t: t[0])
                pct = f"{100 * big[0]:.1f}".replace(".", ",")
                out["findings"].append(
                    f"Mesnet neredeyse yüksüz: {', '.join(idle)} toplam tepkinin %5'inden azını taşıyor; yükün "
                    f"%{pct}'ini '{big[1]['name']}' alıyor. Ya bu mesnet gereksiz ya da diğeri yükü parçadan "
                    "geçirmeden kısa devre ediyor (aşırı kısıtlama); gerilme olduğundan düşük çıkabilir. "
                    "Gerçek bağlantıyı kontrol et.")

    # ---- montaj bağlantıları (temas, mafsal, kiriş bağlantısı)
    _connections(raw, out)

    # ---- silindirik/eğri yüze Fixed Support (cıvata deliği tipik hatası)
    for b in out["bcs"]:
        if b.get("suppressed") or b.get("type") != "FixedSupport":
            continue
        curved = [f for f in b.get("faces", []) if any(k in str(f.get("surface", "")) for k in ("Cylind", "Cone", "Torus"))]
        if curved:
            rad = sorted({r for f in curved for r in (f.get("edge_radii_mm") or [])})
            rtxt = f" (yarıçap ≈ {rad[0]:g} mm)" if rad else ""
            out["findings"].append(
                f"'{b['name']}' Fixed Support'u {len(curved)} silindirik/eğri yüze uygulanmış{rtxt}. "
                "Delik yüzeyini tamamen ankastre yapmak cıvata/pimin gerçek davranışından çok rijittir: "
                "deliğin kenarında yapay gerilme yığılması ve hatalı yük yolu oluşturur. Pim/mil için "
                "Cylindrical Support (teğetsel serbest), cıvata için ön yük + temas ya da rondela izi "
                "alanına Fixed/Remote Displacement daha gerçekçidir.")

    # ---- eleman derecesi ve kalınlık boyunca eleman sayısı
    eo = str(raw.get("element_order") or "")
    if "Linear" in eo:
        out["findings"].append("Eleman derecesi LINEAR: doğrusal tetrahedronlar eğilmede aşırı rijittir, gerilme ve "
                               "sehim düşük çıkar ve yakınsama çok yavaştır. Mesh > Element Order = Quadratic yap.")
    t_eff = raw.get("t_eff_mm")
    h_f = float(last.get("element_size_mm") or 0.0)
    if t_eff and h_f > 0:
        n_t = float(t_eff) / h_f
        out["elements_through_thickness"] = round(n_t, 2)
        if n_t < 2.0:
            out["findings"].append(f"En ince mesh'te kalınlık boyunca yalnızca ~{n_t:.1f} eleman var (etkin kalınlık "
                                   f"{float(t_eff):.3g} mm, eleman {h_f:g} mm). Eğilmede en az 2 kuadratik eleman "
                                   "önerilir; sonuç düşük çıkabilir.")
        if n_t < 1.0:
            # NIST CTC-03 (26.11): 1,9 mm sac, bütçe yüzünden eleman 2,8 mm (0,7 eleman), kalite 0,055; karar 'güvenilir'
            # çıkıyordu. Kalınlıktan büyük katı elemanla eğilme çözülemez: yakınsama görünse de anlamsızdır.
            ds_ = out.get("design_stress")
            if ds_:
                ds_["verdict"] = f"şüpheli (kalınlık boyunca {n_t:.1f} eleman)"
                ds_["confidence"] = "düşük"
            out["findings"].append(
                "Eleman kalınlıktan büyük: katı (solid) elemanla ince cidarlı parça düğüm sınırı içinde çözülemiyor. "
                "Sac/ince cidarlı parçalarda yüzey (shell) modeli kullan (DesignModeler/SpaceClaim'de Midsurface) "
                "ya da yalnız ilgilendiğin bölgeyi modelle.")

    # ---- mesh kalitesi
    qmin = last.get("quality_min")
    if qmin is not None and qmin < 0.1:
        out["findings"].append(f"Element Quality min {qmin:.3f} < 0.1: bozuk eleman var.")
    qavg = last.get("quality_avg")
    if qavg is not None and qavg < 0.7:
        out["findings"].append(f"Ortalama element quality {qavg:.3f} < 0.7: mesh kalitesi düşük.")
    sk = last.get("skewness_max")
    if sk is not None and sk > 0.9:
        out["findings"].append(f"Skewness maks {sk:.3f} > 0.9: bozuk elemanlar sonuçları etkileyebilir.")
    ar = last.get("aspect_max")
    if ar is not None and ar > 20:
        out["findings"].append(f"Aspect ratio maks {ar:.1f} > 20: uzamış elemanlar var.")

    # ---- büyük deformasyon
    # ∛V narin parçada boyu küçük gösterir (K5 konsol 24.11: ∛V = 34 mm, boy 200 mm; δ = 2 mm %1 iken "%5'i
    # aştı" denildi). Mesnet ve yük yüzleri arasındaki en büyük mesafe yük yolunun boyudur; büyüğü alınır.
    size = max([cfg.get("model_size_mm") or 0.0, span_mm(raw)]) or None
    if size and dfm["values"] and dfm["values"][-1] > 0.05 * size:
        out["findings"].append(f"Deformasyon ({dfm['values'][-1]:.3g} mm) parça boyunun (~{size:.0f} mm) %5'inden "
                               "büyük: Large Deflection açılmalı.")

    if raw.get("user_sizings"):
        names = ", ".join(s["name"] for s in raw["user_sizings"])
        out["findings"].append(f"Kullanıcı lokal mesh kontrolleri ({names}) global boyutla orantılı ölçeklendi.")
    if dfm["verdict"].startswith("güvenilir"):
        out["findings"].append("Deformasyon yakınsadı: güvenilir.")
    s1 = principal_at_design(out, raw)
    if s1:
        out["s1_at_design"] = s1
    ds_x = out.get("design_stress") or {}
    rs_x = out.get("radius_series") or {}
    if (ds_x.get("source") == "radius_peak" and rs_x.get("dist_to_bc_mm") is not None
            and rs_x["dist_to_bc_mm"] <= float(cfg["exclusion_mm"])):
        # Radyus mesnet/yük yüzüne Saint-Venant mesafesinden yakın: değer sınır şartının idealleştirmesine bağlı
        # (NIST FTC-10, 26.11: radyus tepesi ankastre tabanın etki bölgesinde, bölge dışı gerilme < 1 MPa).
        ds_x["confidence"] = "düşük"
        out["findings"].append(
            f"Tasarım değerinin alındığı radyus mesnet/yük yüzüne {rs_x['dist_to_bc_mm']:.1f} mm uzaklıkta, "
            f"{float(cfg['exclusion_mm']):.1f} mm'lik etki bölgesinin içinde: radyus yerel olarak yakınsadı ama "
            "değeri mesnedin nasıl idealleştirildiğine bağlıdır. Gerçek bağlantıyı (cıvata, temas, elastik mesnet) "
            "modelleyip tekrar kontrol et.")
    loc_x = (levels[-1].get("max_location") or {}) if levels else {}
    oz_x = (out.get("quantities") or {}).get("von_mises_outside_zone") or {}
    near_x = (ds_x.get("source") == "max_von_mises" and loc_x.get("dist_to_bc_mm") is not None
              and loc_x["dist_to_bc_mm"] <= float(cfg["exclusion_mm"]))
    if near_x and oz_x.get("values") and ds_x.get("fine_mesh_mpa"):
        # Bölge dışındaki en büyük gerilme tepeyle belirsizlik içinde aynıysa tepe sınır şartıyla büyümemiştir: alan
        # etki bölgesinin dışında da aynı (kör set 3, 04.12: kapalı uçlu silindirde kapak kuvveti yüzüne yakın tepe
        # 232,87, bölge dışı 232,80 MPa; güveni düşürmek yanlış alarmdı).
        tol = max(float(ds_x.get("gci_pct") or 0.0), 0.5)
        if oz_x["values"][-1] >= float(ds_x["fine_mesh_mpa"]) * (1 - tol / 100.0):
            near_x = False
            out["findings"].append(
                f"En büyük gerilme mesnet/yük yüzüne {loc_x['dist_to_bc_mm']:.1f} mm uzaklıkta ama bölge dışındaki "
                f"en büyük gerilme ({oz_x['values'][-1]:.4g} MPa) onunla %{tol:.2g} içinde aynı: tepe sınır şartının "
                "idealleştirmesiyle büyümemiş, güven düşürülmedi.")
    if near_x:
        # Tepe ıraksamıyor (tekillik değil) ama mesnet/yük yüzünün Saint-Venant bölgesinde: değer mesnedin ve yükün
        # nasıl idealleştirildiğine bağlıdır (kör doğrulama 28.11: kare burulmada tepe moment yüzünde, %+16).
        ds_x["confidence"] = "düşük"
        oz = (out.get("quantities") or {}).get("von_mises_outside_zone") or {}
        oz_txt = (f" Bölge dışındaki en büyük gerilme {oz['values'][-1]:.4g} MPa ({oz.get('verdict')})."
                  if oz.get("values") else "")
        if oz.get("values") and oz.get("zone_125"):
            oz_txt += (f" Bölge 1,25 kat genişletilince {oz['zone_125']['value']:.4g} MPa (fark "
                       f"%{oz['zone_125']['diff_pct']:.2g}). Fark büyükse bölge dışı değer bölge sınırına duyarlıdır: ya "
                       "uç etkisi henüz sönmemiştir ya da genişleyen bölge gerçek bir yüksek gerilme bölgesini "
                       "kapsamıştır; hangisi olduğunu sonuç haritasında kontrol et.")
        out["findings"].append(
            f"En büyük gerilme yakınsadı ama mesnet/yük yüzüne {loc_x['dist_to_bc_mm']:.1f} mm uzaklıkta, "
            f"{float(cfg['exclusion_mm']):.1f} mm'lik etki bölgesinin içinde: değer (ihtiyatlı olarak) tasarım "
            f"değeri bırakıldı ama mesnedin/yükün idealleştirilmesine bağlıdır.{oz_txt} Gerçek bağlantı "
            "(cıvata, temas, elastik mesnet) modellenmeden bu tepeye güvenme.")
    oz_used = (near_x or ds_x.get("source") in ("von_mises_outside_zone", "von_mises_probe",
                                                "von_mises_away_from_peak"))
    if str(raw.get("exclusion_rule") or "").startswith("max(Lc/2") and oz_x.get("values") and oz_used:
        # Bölge parça boyuyla kırpıldı: okuma noktası uç etkisinin sönümlenmediği yerde kalabilir. Kör setlerde
        # kırpılan dört vaka (05.12): 2:1 burulma %+2,1 (Saint-Venant boyu 44,7, L/4 = 37,5 mm), kare burulma %+0,01,
        # 40×12 kiriş %+0,35 (sonda), keskin eğri çubuk %−0,40. Sınır oranı (Saint-Venant/kullanılan) bu dördü ayırmıyor
        # (1,13–1,39), o yüzden yalnız bilgi verilir, güven değişmez. Kural kör sonuca göre değiştirilmedi.
        skip = set(raw.get("symmetry_bcs") or []) | set(raw.get("smooth_bcs") or [])
        sv = max([max(sum(float(f.get("area_mm2") or 0.0) for f in fs) ** 0.5,
                      max([float(f.get("span_mm") or 0.0) for f in fs] or [0.0]))
                  for nm, fs in (raw.get("bc_locations") or {}).items() if nm not in skip and fs] or [0.0])
        if sv > float(cfg["exclusion_mm"]):
            out["findings"].append(
                f"Etki bölgesi parça boyuyla kırpıldı: mesnet/yük yüzünün Saint-Venant boyu {sv:.1f} mm, kullanılan "
                f"{float(cfg['exclusion_mm']):.1f} mm. Bölge dışı değer uç etkisini kısmen içerebilir; kör setlerde "
                "böyle dört vakada tam çözümden %−0,4 ile %+2,1 arasında saptı. Daha kesin değer için yük yolunu "
                "uzat ya da mesnedi gerçek bağlantıya göre modelle.")
    if ((out.get("singularity") or {}).get("kind") == "sınır şartı"
            and ds_x.get("source") in ("von_mises_outside_zone", "von_mises_probe", "von_mises_away_from_peak")):
        # Rover braketi (26.11): R5 gövde-taban radyusu ankastre tabana 8 mm uzaklıkta, 23,6 mm'lik bölgenin içinde.
        out["findings"].append(
            f"Tasarım değeri mesnet/yük yüzlerinden en az {float(cfg['exclusion_mm']):.1f} mm uzaktan alındı. Bu "
            "bölgenin içinde gerçek bir gerilme yığılması (mesnede yakın bir radyus, delik, kesit geçişi) varsa bu "
            "değer onu kapsamaz: oradaki gerilme mesnedin idealleştirmesine bağlıdır. Böyle bir detay varsa mesnedi "
            "gerçek bağlantıya göre modelle (cıvata delikleri, temas) ya da yük yolunu uzat.")
    if (not out.get("design_stress") and (out.get("singularity") or {}).get("kind") == "sınır şartı"
            and not out["quantities"]["von_mises_outside_zone"].get("values")):
        # Tekil tepe dışında aday yok: yüksek gerilmeli bölgenin tamamı mesnet/yük etki bölgesinde (NIST FTC-11,
        # CTC-01, 25.11: tabanın tamamı ankastre).
        out["findings"].append(
            f"Tasarım değeri verilemedi: en yüksek gerilmeli bölgenin tamamı mesnet/yük yüzlerinin "
            f"{float(cfg['exclusion_mm']):.0f} mm'lik etki bölgesinde (Saint-Venant). Bu bölgedeki gerilme, sınır "
            "şartının nasıl idealleştirildiğine bağlıdır. Büyük bir yüzün tamamı ankastreyse gerçek bağlantıyı "
            "modelle (cıvata delikleri, temas, elastik mesnet) ya da parçanın ilgilendiğin bölgesini mesnetten "
            "uzaklaştır.")
    hint = symmetry_hint(raw, out)
    if hint:
        out["findings"].append(hint)
    cc = cross_check(out)
    if cc:
        out["cross_check"] = cc
        if not cc["ok"]:
            out["findings"].append("Çapraz kontrol: " + "; ".join(x for x in cc["items"]) + ".")
        ds_ = out.get("design_stress")
        if ds_ and cc.get("zz_singular") and ds_.get("source") == "max_von_mises":
            # Global tepe tekil sayılmadı ama enerji hatası tekil bir bölge gösteriyor: tepe büyük olasılıkla
            # yakınsamamış bir sınır şartı kenarında (NIST FTC-10 kör testi, 25.11: gerçek incelme oranı 1,02,
            # tepe 9,28 → 9,73 MPa). Karar 'güvenilir' kalmamalı.
            ds_["verdict"] = "şüpheli (çapraz kontrol: ZZ tekillik gösteriyor)"
            ds_["confidence"] = "düşük"
        if ds_ and cc.get("gci_optimistic"):
            # GCI'nin görmediği saçılma var: güven bir düzey düşer, LSR belirsizliği yanında gösterilir
            ds_["lsr_pct"] = cc["lsr_pct"]
            ds_["confidence"] = {"yüksek": "orta", "orta": "düşük"}.get(ds_.get("confidence"), ds_.get("confidence"))
    out["ok"] = not out["errors"]
    return out
