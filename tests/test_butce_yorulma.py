"""Belirsizlik bütçesi, yorulma ön değerlendirmesi ve varsayılan malzeme uyarısı."""
import json
import math
from pathlib import Path

import pytest

from feacheck import fatigue as F
from feacheck import uncertainty as U
from feacheck.app import check_default_material, finalize
from feacheck.store import Store

FIX = Path(__file__).parent / "fixtures"


# ---------------------------------------------------------------- belirsizlik bütçesi
def _res(fine=200.0, gci=3.0, sy=250.0, dgci=None, dval=None):
    r = {"design_stress": {"fine_mesh_mpa": fine, "gci_pct": gci}, "settings": {"yield_mpa": sy}, "quantities": {}}
    if dgci is not None:
        r["quantities"]["max_deformation"] = {"values": [dval * 0.9, dval], "gci": {"gci_fine_pct": dgci}}
    return r


def test_butce_rss():
    b = U.budget(_res(), {"load": 4.0, "yield": 0})
    assert b["stress"]["total_pct"] == pytest.approx(5.0)          # √(3² + 4²)
    assert b["stress"]["high_mpa"] == pytest.approx(210.0) and b["dominant"] == "Yük toleransı"
    sf = U.budget(_res(), {"load": 4.0, "yield": 12.0})["safety_factor"]
    assert sf["nominal"] == 1.25 and sf["total_pct"] == pytest.approx(13.0)   # √(5² + 12²)
    assert sf["low"] == pytest.approx(1.25 * 0.87, abs=1e-3)


def test_butce_E_yalniz_deformasyona():
    b = U.budget(_res(dgci=1.0, dval=2.0), {"load": 0, "E": 3.0})
    assert b["stress"]["total_pct"] == pytest.approx(3.0)            # E gerilmeye girmez
    assert b["deformation"]["total_pct"] == pytest.approx(math.sqrt(1 + 9), abs=1e-3)


def test_butce_tasarim_gerilmesi_yoksa_yok():
    assert U.budget({"design_stress": None}, {"load": 5}) is None
    r = _res(); U.attach(r, {"key": "x"})                           # tolerans yok → bölüm yok
    assert "uncertainty_budget" not in r
    U.attach(r, {"key": "x", "yuk_toleransi": "abc"})
    assert "tolerans girişi okunamadı" in r["warnings"][0]


# ---------------------------------------------------------------- yorulma
def test_marin_katsayilari_elle():
    e = F.endurance(770, "islenmis", 25, "egilme", 90)
    # ka = 4,51·770^−0,265 = 0,7749; kb = 1,24·25^−0,107 = 0,8787; ke(90) = 0,897; Se' = 385
    assert e["factors"]["ka"] == pytest.approx(0.7749, abs=1e-4)
    assert e["factors"]["kb"] == pytest.approx(0.8787, abs=1e-4)
    assert e["se"] == pytest.approx(0.7749 * 0.8787 * 0.897 * 385, rel=1e-3)
    assert F.endurance(1600)["se_prime"] == 700.0                   # Sut > 1400 → 700 MPa
    assert F.endurance(500, load="eksenel", d_mm=30)["factors"]["kb"] == 1.0


def test_sn_egrisi_uc_noktalar():
    # 10³ çevrimde f·Sut, 10⁶ çevrimde Se: Basquin sabitleri bu iki noktadan geçer
    sut, se = 770.0, 262.0
    f = F.f_fraction(sut)
    assert F.life(f * sut * 0.999999, sut, se)["N"] == pytest.approx(1e3, rel=1e-3)
    assert F.life(se * 1.000001, sut, se)["N"] == pytest.approx(1e6, rel=1e-3)
    assert F.life(se * 0.99, sut, se)["N"] is None                  # sonsuz ömür
    assert F.f_fraction(400) == 0.9


def test_goodman_ortalama_gerilme():
    r = F.life(300, 600, 250, R=0.0)                                # σa = σm = 150
    assert r["sa"] == 150 and r["sm"] == 150
    assert r["n_goodman"] == pytest.approx(1 / (150 / 250 + 150 / 600))
    assert r["sar"] == pytest.approx(150 / (1 - 150 / 600))
    with pytest.raises(ValueError):
        F.life(100, 600, 250, R=1.0)


def test_mesh_belirsizligi_omurde_buyur():
    a = F.assess(300, 5.0, 770, surface="islenmis", d_mm=25)
    lo, hi, n = a["band"]["high"]["N"], a["band"]["low"]["N"], a["nominal"]["N"]
    assert lo < n < hi
    assert (hi / n - 1) > 0.3 and (1 - lo / n) > 0.25                # %5 gerilme → ömürde %30 civarı


def test_yorulma_girdisi_hatali_ve_tekil():
    r = {"design_stress": None}
    F.attach(r, {"key": "x", "yorulma": {"sut": 600}})
    assert "güvenilir tasarım gerilmesi yok" in r["warnings"][0]
    r = _res()
    F.attach(r, {"key": "x", "yorulma": {"sut": 600, "yuzey": "parlak"}})
    assert "yorulma girişi okunamadı" in r["warnings"][0]


# ---------------------------------------------------------------- malzeme ve uçtan uca
def test_varsayilan_malzeme_uyarisi():
    r = {"materials": ["Structural Steel"]}
    check_default_material(r)
    assert "varsayılanı" in r["warnings"][0]
    r = {"materials": ["Aluminum Alloy"]}
    check_default_material(r)
    assert "warnings" not in r


def test_finalize_butce_ve_yorulma_raporda(tmp_path):
    raw = json.loads((FIX / "lbraket_r5_buyume_12.json").read_text(encoding="utf-8"))
    st = Store(tmp_path / "st")
    st.root.mkdir(parents=True, exist_ok=True)
    (st.root / "elhesap.yaml").write_text(
        "braket:\n  yuk_toleransi: 5\n  akma_toleransi: 8\n"
        "  yorulma: {sut: 460, yuzey: islenmis, cap: 20, R: 0}\n", encoding="utf-8")
    _, html, res = finalize(raw, model_name="L_braket_R5", yield_mpa=250, store=st, open_browser=False, tol=5.0)
    assert "hand_calc" not in res                                   # yalnız tolerans/yorulma girişi
    assert res["uncertainty_budget"]["safety_factor"]["low"] < res["uncertainty_budget"]["safety_factor"]["nominal"]
    assert "fatigue" in res
    t = html.read_text(encoding="utf-8")
    assert "Belirsizlik bütçesi" in t and "Yorulma ön değerlendirmesi" in t and 'href="#butce"' in t
