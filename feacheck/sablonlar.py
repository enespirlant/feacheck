"""Hazır el hesabı şablonları: kullanıcı tip seçip ölçüleri girer, feacheck referans gerilmeyi kendisi hesaplar.

Her şablon FEA'nın *tepe von Mises* gerilmesiyle kıyaslanacak tek bir değer üretir. Birimler N, mm, MPa, N·mm.
Şablon parçaya uymuyorsa (yük yolu, mesnet, geometri farklı) kıyas anlamsızdır; bu yüzden her şablonun
`uygun` metni raporda da yazılır. Eğri uydurmalarının geçerlilik aralığı dışındaki girişler ValueError verir.

Ansys içi pencere şablon listesini (`ui_spec`) buradan alır; hesap her zaman bu modülde (CPython) yapılır.
"""
from __future__ import annotations

import math

from .handcalc import kt_plate_central_hole_tension, kt_shaft_shoulder

SQ3 = math.sqrt(3.0)


def _out(value, formula, source):
    return {"value": value, "formula": formula, "source": source}


def _cekme(g):
    s = g["F"] / g["A"]
    return _out(s, f"σ = F/A = {g['F']:g}/{g['A']:g}", "basit çekme/basma")


def _delikli_levha(g):
    k = kt_plate_central_hole_tension(g["d"], g["W"])
    kt = k["value"]
    s = kt * g["F"] / ((g["W"] - g["d"]) * g["t"])
    return _out(s, f"σmax = Kt·F/((W−d)t), Kt = {kt:.3f} (d/W = {g['d'] / g['W']:.2f}, net kesit)", k["source"])


def _mil_kt(g, load):
    k = kt_shaft_shoulder(g["D"], g["d"], g["r"], load)
    return k["value"], f"Kt = {k['value']:.3f} (D/d = {g['D'] / g['d']:.2f}, r/d = {g['r'] / g['d']:.3f})", k["source"]


def _mil_cekme(g):
    kt, kts, src = _mil_kt(g, "tension")
    return _out(kt * 4 * g["F"] / (math.pi * g["d"] ** 2), f"σmax = Kt·4F/(πd²), {kts}", src)


def _mil_egilme(g):
    kt, kts, src = _mil_kt(g, "bending")
    return _out(kt * 32 * g["M"] / (math.pi * g["d"] ** 3), f"σmax = Kt·32M/(πd³), {kts}", src)


def _mil_burulma(g):
    kt, kts, src = _mil_kt(g, "torsion")
    tau = kt * 16 * g["T"] / (math.pi * g["d"] ** 3)
    return _out(SQ3 * tau, f"σvM = √3·τmax, τmax = Kt·16T/(πd³), {kts}", src)


def _burulma(g):
    tau = 16 * g["T"] / (math.pi * g["d"] ** 3)
    return _out(SQ3 * tau, "σvM = √3·16T/(πd³)", "burulma teorisi + von Mises")


def _konsol_dik(g):
    if not 0 <= g["x"] < g["L"]:
        raise ValueError("0 ≤ x < L olmalı")
    s = 6 * g["F"] * (g["L"] - g["x"]) / (g["b"] * g["h"] ** 2)
    return _out(s, f"σ(x) = 6F(L−x)/(bh²), x = {g['x']:g} mm", "Euler-Bernoulli kiriş")


def _konsol_yuv(g):
    if not 0 <= g["x"] < g["L"]:
        raise ValueError("0 ≤ x < L olmalı")
    s = 32 * g["F"] * (g["L"] - g["x"]) / (math.pi * g["d"] ** 3)
    return _out(s, f"σ(x) = 32F(L−x)/(πd³), x = {g['x']:g} mm", "Euler-Bernoulli kiriş")


def _basit_kiris(g):
    s = 1.5 * g["F"] * g["L"] / (g["b"] * g["h"] ** 2)
    return _out(s, "σmax = 6(FL/4)/(bh²) = 1,5FL/(bh²)", "Euler-Bernoulli kiriş, basit mesnetli, ortada tekil yük")


def _lame(g):
    ri, ro, p = g["ri"], g["ro"], g["p"]
    if not ro > ri > 0:
        raise ValueError("ro > ri > 0 olmalı")
    st = p * (ro ** 2 + ri ** 2) / (ro ** 2 - ri ** 2)
    sr = -p
    s = math.sqrt(st * st + sr * sr - st * sr)
    return _out(s, "σθ = p(ro²+ri²)/(ro²−ri²), σr = −p, σz = 0; σvM = √(σθ²+σr²−σθσr) (iç yüzey)",
                "Lamé kalın cidarlı silindir (Timoshenko & Goodier, §33), açık uç")


# girdi: (anahtar, etiket, birim)
SABLONLAR: dict[str, dict] = {
    "cekme_cubugu": {
        "buyukluk": "S1",
        "ad": "Çekme/basma çubuğu (çentiksiz)", "hesap": _cekme,
        "girdiler": [("F", "Eksenel kuvvet", "N"), ("A", "Kesit alanı", "mm²")],
        "uygun": "Düz, çentiksiz, eksenel yüklü çubuk; tepe uzak kesitte."},
    "delikli_levha": {
        "buyukluk": "S1",
        "ad": "Merkezi delikli levha, çekme", "hesap": _delikli_levha,
        "girdiler": [("F", "Çekme kuvveti", "N"), ("W", "Levha genişliği", "mm"), ("d", "Delik çapı", "mm"),
                     ("t", "Kalınlık", "mm")],
        "uygun": "Sonlu genişlikte levha, ortada delik, eksenel çekme; tepe delik kenarında, net kesitte."},
    "kademeli_mil_cekme": {
        "buyukluk": "S1",
        "ad": "Kademeli mil omzu, eksenel çekme", "hesap": _mil_cekme,
        "girdiler": [("F", "Eksenel kuvvet", "N"), ("D", "Büyük çap", "mm"), ("d", "Küçük çap", "mm"),
                     ("r", "Omuz radyusu", "mm")],
        "uygun": "Dairesel mil, tek omuz, eksenel yük; tepe omuz radyusunda."},
    "kademeli_mil_egilme": {
        "buyukluk": "S1",
        "ad": "Kademeli mil omzu, eğilme", "hesap": _mil_egilme,
        "girdiler": [("M", "Omuzdaki eğilme momenti", "N·mm"), ("D", "Büyük çap", "mm"), ("d", "Küçük çap", "mm"),
                     ("r", "Omuz radyusu", "mm")],
        "uygun": "Dairesel mil, tek omuz, eğilme; M omuz kesitindeki moment."},
    "kademeli_mil_burulma": {
        "ad": "Kademeli mil omzu, burulma", "hesap": _mil_burulma,
        "girdiler": [("T", "Burulma momenti", "N·mm"), ("D", "Büyük çap", "mm"), ("d", "Küçük çap", "mm"),
                     ("r", "Omuz radyusu", "mm")],
        "uygun": "Dairesel mil, tek omuz, saf burulma."},
    "mil_burulma": {
        "ad": "Düz dolu mil, burulma", "hesap": _burulma,
        "girdiler": [("T", "Burulma momenti", "N·mm"), ("d", "Çap", "mm")],
        "uygun": "Çentiksiz dolu dairesel mil, saf burulma; tepe dış yüzeyde."},
    "konsol_dikdortgen": {
        "buyukluk": "S1",
        "ad": "Konsol kiriş, dikdörtgen kesit, uç yükü", "hesap": _konsol_dik,
        "girdiler": [("F", "Uç kuvveti", "N"), ("L", "Boy", "mm"), ("b", "Genişlik", "mm"),
                     ("h", "Yükseklik (yük yönünde)", "mm"), ("x", "Kesit konumu (ankastreden)", "mm")],
        "uygun": "Ankastre köşe tekildir: x'i dışlama bölgesinin dışında seç (rapordaki 'bölge dışı' değerle kıyas)."},
    "konsol_yuvarlak": {
        "buyukluk": "S1",
        "ad": "Konsol kiriş, dolu daire kesit, uç yükü", "hesap": _konsol_yuv,
        "girdiler": [("F", "Uç kuvveti", "N"), ("L", "Boy", "mm"), ("d", "Çap", "mm"),
                     ("x", "Kesit konumu (ankastreden)", "mm")],
        "uygun": "Ankastre kenarı tekildir: x'i dışlama bölgesinin dışında seç."},
    "basit_kiris_orta": {
        "buyukluk": "S1",
        "ad": "Basit mesnetli kiriş, ortada tekil yük", "hesap": _basit_kiris,
        "girdiler": [("F", "Kuvvet", "N"), ("L", "Mesnet aralığı", "mm"), ("b", "Genişlik", "mm"),
                     ("h", "Yükseklik (yük yönünde)", "mm")],
        "uygun": "İnce kiriş (L/h > 10); yük uygulama noktası yerel tepe yapabilir."},
    "kalin_cidarli_silindir": {
        "ad": "Kalın cidarlı silindir, iç basınç (Lamé)", "hesap": _lame,
        "girdiler": [("p", "İç basınç", "MPa"), ("ri", "İç yarıçap", "mm"), ("ro", "Dış yarıçap", "mm")],
        "uygun": "Açık uçlu (eksenel gerilme yok) silindir; tepe iç yüzeyde."},
}


def hesapla(sablon: str, girdiler: dict) -> dict:
    """Şablonu çalıştırır; {"value", "formula", "source", "ad", "uygun", "girdiler"} döndürür."""
    if sablon not in SABLONLAR:
        raise ValueError(f"şablon '{sablon}' bilinmiyor; seçenekler: {', '.join(SABLONLAR)}")
    s = SABLONLAR[sablon]
    g = {}
    for key, label, unit in s["girdiler"]:
        v = girdiler.get(key)
        if v is None or str(v).strip() == "":
            raise ValueError(f"{label} ({key}) girilmedi")
        g[key] = float(str(v).replace(",", "."))
        if key != "x" and g[key] <= 0:
            raise ValueError(f"{label} ({key}) pozitif olmalı")
    out = s["hesap"](g)
    out.update({"ad": s["ad"], "uygun": s["uygun"], "girdiler": g, "sablon": sablon,
                "buyukluk": s.get("buyukluk", "vM")})
    return out


def ui_spec() -> list:
    """Ansys penceresi için sade liste: [[id, ad, [[anahtar, etiket, birim], ...], uygun], ...]."""
    return [[k, s["ad"], [list(x) for x in s["girdiler"]], s["uygun"]] for k, s in SABLONLAR.items()]
