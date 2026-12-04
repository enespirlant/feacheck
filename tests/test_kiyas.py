"""Kıyas seti: referans değerler, sınır şartı yüzlerinin geometriyle eşleşmesi, Mechanical scripti ve özet."""
import ast
import math
import sys
from pathlib import Path

import pytest
import yaml

from feacheck import kiyas as K


def test_referanslar_elle():
    # Lamé: σθ = 100·(100²+50²)/(100²−50²) = 166,7; σr = −100 → σvM = √(166,7² + 100² + 166,7·100) = 233,3
    assert K.referans("K1_Lame")["gerilme"] == pytest.approx(233.333, abs=1e-3)
    assert K.referans("K1_Lame")["deformasyon"] == pytest.approx(0.04921, abs=1e-5)
    assert K.referans("K2_NAFEMS_LE1")["gerilme"] == 92.7
    lv = K.referans("K3_delikli_levha")  # Kt(0,3) = 2,347; σnom = 50000/700
    assert lv["kt"] == pytest.approx(2.3468, abs=1e-4) and lv["gerilme"] == pytest.approx(167.63, abs=0.01)
    assert K.referans("K4_kademeli_mil")["gerilme"] == pytest.approx(1.8603 * 100000 / (math.pi * 400), rel=1e-4)
    ks = K.referans("K5_konsol")  # 6·1000·200/(10·20²) = 300 MPa; δ = 2,0 + 0,0156 mm
    assert ks["ust"] == 300 and ks["deformasyon"] == pytest.approx(2.0156, abs=1e-4)


def test_elhesap_girisleri_ve_ekleme(tmp_path):
    g = K.elhesap_girisleri()
    assert g["K1_Lame"]["deger"] == 233.3 and g["K5_konsol"]["alt"] == 258.5   # 0,97·300·(1 − 22,36/200): kök yüzü köşegeni
    assert K.elhesap_ekle(tmp_path) == [k for k in K.KIYASLAR if not K.referans(k).get("kor")]
    assert "nist_ftc_10" not in g  # kör testin referansı yok
    assert K.elhesap_ekle(tmp_path) == []  # ikinci çağrı bir şey eklemez
    d = yaml.safe_load((tmp_path / "elhesap.yaml").read_text(encoding="utf-8"))
    assert d["K3_delikli_levha"]["tolerans"] == 5.0


def test_mechanical_scripti_ascii_ve_sozdizimi(tmp_path):
    p = K.build_kiyas(tmp_path, tmp_path / "feacheck_button.py")
    src = p.read_bytes().decode("ascii").replace("\r\n", "\n")  # Windows'ta CRLF yazılır
    ast.parse(src)
    assert "finally:\n        FEACHECK_SESSIZ = False" in src  # konsolda açık kalmasın
    assert "FEACHECK_SADECE_KURULUM" in src  # öz test toplu koşusu yalnız sınır şartlarını kurar
    assert "FEACHECK_SESSIZ = True" in src and "AddFrictionlessSupport" in src and "K5_konsol" in src


def test_buton_sessiz_mod():
    from feacheck.app import BUTTON_FOOT
    assert 'globals().get("FEACHECK_SESSIZ")' in BUTTON_FOOT and 'globals().get("FEACHECK_YUK_TIPI")' in BUTTON_FOOT


def _sonuc(model, fine, value, gci, defo=None):
    r = {"model": model, "timestamp": "2026-11-18T10:00:00",
         "design_stress": {"fine_mesh_mpa": fine, "value_mpa": value, "gci_pct": gci, "verdict": "güvenilir"},
         "singularity": {"detected": False}, "quantities": {}}
    if defo:
        r["quantities"]["max_deformation"] = {"design_value": defo}
    return r


def test_ozet():
    rows = K.ozet_satirlari([_sonuc("K1_Lame-FreeParts|x", 231.0, 236.0, 1.5, 0.0491),
                             _sonuc("K5_konsol-FreeParts", 285.0, 290.0, 2.0)])
    r1 = {r["ad"]: r for r in rows}
    k1 = r1["K1_Lame"]
    assert k1["hata_pct"] == pytest.approx(-1.0, abs=0.01) and k1["tolerans_ici"] and k1["ihtiyatli"]
    assert k1["bant_ici"] is True  # |231 − 233,3| = 2,33 < 231·%1,5 = 3,47
    assert r1["K5_konsol"]["tolerans_ici"] and not r1["K2_NAFEMS_LE1"]["kosuldu"]
    md = K.ozet_md(rows)
    assert "koşulmadı" in md and "%-1,0" in md


# ---------------------------------------------------------------- geometri (cadquery gerekir)
def _faces(ad):
    if ad.startswith(("nist_", "lug_", "rover_", "FC_")):
        pytest.skip("NIST kör test parçası depoda yok (indirilen dosya, parts/ altında)")
    pytest.importorskip("cadquery")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
    import make_kiyas
    if ad == "delikli_plaka":   # parts/delikli_plaka.step: orijinde ortalanmış 200×50×5, Ø10 delik
        import cadquery as cq
        s = cq.Workplane("XY").box(200, 50, 5).faces(">Z").workplane().hole(10).val()
    elif ad.startswith("L_braket"):
        import make_lbraket
        s = make_lbraket.lbraket(0.0 if ad.endswith("keskin") else 5.0).val()
    else:
        s = make_kiyas.URETICI[ad]().val()
    return s, [((f.Center().x, f.Center().y, f.Center().z), f.Area()) for f in s.Faces()]


@pytest.mark.parametrize("ad", list(K.KIYASLAR))
def test_sinir_sarti_yuzleri_tek_ve_dogru(ad):
    s, faces = _faces(ad)
    for tip, c, area, _, _ in K.SINIR_SARTLARI[ad]:
        cand = [(math.dist(fc, c), fa) for fc, fa in faces if abs(fa - area) <= 0.01 * area]
        cand.sort()
        assert cand and cand[0][0] < 0.01, (tip, c)            # merkez birebir
        assert len(cand) == 1 or cand[1][0] > 1.0, (tip, c)    # ikinci aday açıkça uzak


def test_hacimler_analitik():
    vols = {"K1_Lame": math.pi / 4 * (100 ** 2 - 50 ** 2) * 20,
            "K3_delikli_levha": 150 * 50 * 5 - math.pi / 4 * 15 ** 2 * 5,
            "K5_konsol": 200 * 10 * 20, "K6_Lame_kure": math.pi / 6 * (100 ** 3 - 50 ** 3)}
    for ad, v in vols.items():
        assert _faces(ad)[0].Volume() == pytest.approx(v, rel=1e-6)
    # LE1 elipsler spline ile: çeyrek elips halka alanı × t, %0,01 içinde
    p = K.KIYASLAR["K2_NAFEMS_LE1"]["olcu"]
    v = math.pi / 4 * (p["ao"] * p["bo"] - p["ai"] * p["bi"]) * p["t"]
    assert _faces("K2_NAFEMS_LE1")[0].Volume() == pytest.approx(v, rel=1e-4)
