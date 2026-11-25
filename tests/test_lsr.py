"""Eça & Hoekstra (2014) en küçük kareler belirsizliği."""
import pytest

from feacheck.lsr import estimate

H5 = [1.0, 1.175, 1.396, 1.660, 1.956]


def test_ittc_ornegi_cfm():
    # ITTC 7.5-03-01-01 (2024) Tablo 1/3, JBC CFM: p 1,717, φ0 3,2240, U 0,0118 (%0,37), Fs 1,25.
    # σ tanımı farkı (ITTC tablosu σ/√n ile tutarlı) yüzünden birkaç yüzde fark beklenir.
    r = estimate(H5, [3.2148, 3.2116, 3.2075, 3.2021, 3.1945])
    assert r["fit"] == "RE" and r["fs"] == 1.25 and r["reliable"]
    assert r["phi0"] == pytest.approx(3.2240, abs=5e-4)
    assert r["p"] == pytest.approx(1.717, abs=0.08)
    assert r["U"] == pytest.approx(0.0118, rel=0.05)


def test_ittc_ornegi_ctm():
    r = estimate(H5, [4.0957, 4.0991, 4.1015, 4.1060, 4.1099])
    assert r["fs"] == 1.25 and r["p"] == pytest.approx(0.7216, abs=0.05)
    assert r["U"] == pytest.approx(0.0286, rel=0.06)


def test_tam_kuvvet_yasasi_gci_ye_iner():
    # φ = 10 + 2h^1,5: saçılma yok → σ ≈ 0, U = 1,25·|ε| (GCI biçimi)
    h = [1.0, 1.5, 2.25, 3.375]
    r = estimate(h, [10 + 2 * x ** 1.5 for x in h])
    assert r["p"] == pytest.approx(1.5, abs=1e-3) and r["phi0"] == pytest.approx(10, abs=1e-4)
    assert r["sigma"] < 1e-6 and r["U"] == pytest.approx(1.25 * 2.0, rel=1e-3)


def test_yuksek_mertebe_sabit_us_uydurmasina_gecer():
    h = [1.0, 1.5, 2.25, 3.375]
    r = estimate(h, [5 + 0.01 * x ** 4 for x in h])
    assert r["fit_family"] == "fixed" and r["fit"] in ("1", "2") and r["fs"] == 3.0


def test_salinimli_veri_anormal():
    r = estimate([1.0, 1.5, 2.25, 3.375], [100.0, 101.0, 99.5, 100.8])
    assert r["fit_family"] == "fixed" and not r["reliable"] and r["fs"] == 3.0
    assert r["U"] > 0


def test_dortten_az_seviye_yok():
    assert estimate([1, 2, 3], [1, 2, 3]) is None


# ---------------------------------------------------------------- ZZ enerji normu hatası
def test_zz_hizi_duzgun_ve_tekil():
    from feacheck.analysis import energy_error
    h = [4.0, 2.0, 1.0]
    duz = energy_error([{"zz": {"eta_pct": 3 * x ** 2}} for x in h], h)
    assert duz["rate"] == pytest.approx(2.0) and duz["regime"].startswith("düzgün")
    tek = energy_error([{"zz": {"eta_pct": 3 * x ** 0.545}} for x in h], h)
    assert tek["rate"] == pytest.approx(0.545) and tek["regime"].startswith("tekillik")
    assert tek["fine_eta_pct"] == pytest.approx(3.0)


def test_zz_yoksa_none_ve_rapor_bos():
    from feacheck.analysis import energy_error
    from feacheck.report import _zz_text
    assert energy_error([{}, {"zz": None}], [2.0, 1.0]) is None
    assert _zz_text(None) == ""
    assert "Zienkiewicz" in _zz_text({"fine_eta_pct": 1.2, "rate": 1.9, "regime": "düzgün"})


def test_sablon_zz_kodu_derlenir():
    import ast

    from feacheck.mech_converge import TEMPLATE
    assert "AddStructuralError" in TEMPLATE and "def zz_level" in TEMPLATE
    a = TEMPLATE.index("def _plot_sum(res):")
    b = TEMPLATE.index("def read_nodes(")
    ast.parse(TEMPLATE[a:b])


def test_zz_yalniz_serr_ile_hiz():
    # gerinim enerjisi yoksa ΣSERR ∝ h^2k: k = eğim/2
    from feacheck.analysis import energy_error
    h = [4.0, 2.0, 1.0]
    r = energy_error([{"zz": {"serr_sum": 7 * x ** 4}} for x in h], h)
    assert r["rate"] == pytest.approx(2.0) and "fine_eta_pct" not in r and r["fine_serr"] == pytest.approx(7.0)
