import math

import pytest

from feacheck import kalibrasyon as C


def test_lame_referansi_k1_ile_ayni():
    # K1 (ri 30, ro 60, p 100): iç yüzey von Mises 233,33 MPa
    assert C._ref_lame({"ri": 30.0, "ro": 60.0, "p": 100.0})["gerilme"] == pytest.approx(233.333, abs=1e-3)


def test_kure_ve_burulma_referanslari():
    assert C._ref_kure({"ri": 25.0, "ro": 75.0, "p": 100.0})["gerilme"] == pytest.approx(155.769, abs=1e-3)
    tau = 16 * 500000.0 / (math.pi * 40.0 ** 3)
    assert C._ref_burulma({"D": 40.0, "T": 500000.0})["gerilme"] == pytest.approx(math.sqrt(3) * tau)


def _res(model, fine, gci, lsr=None, ts="2026-11-26T10:00:00"):
    return {"model": model, "timestamp": ts,
            "design_stress": {"fine_mesh_mpa": fine, "value_mpa": fine * (1 + gci / 100), "gci_pct": gci,
                              "source": "max_eqv"},
            "quantities": {"max_eqv": {"lsr": lsr} if lsr else {}}}


def test_kapsama_sayar_ve_guvenilir_lsr_kullanir(monkeypatch):
    import feacheck.kiyas as K
    monkeypatch.setitem(K.KIYASLAR, "KAL_a", {"olcu": {}, "aciklama": "", "ref": lambda p: {"gerilme": 100.0}})
    monkeypatch.setitem(K.KIYASLAR, "KAL_b", {"olcu": {}, "aciklama": "", "ref": lambda p: {"gerilme": 100.0}})
    res = [_res("KAL_a.mechdb", 101.0, 2.0),                                  # hata %1 ≤ U %2 → kapsar
           _res("KAL_b.mechdb", 97.0, 1.0, {"U_pct": 4.0, "reliable": True}),  # LSR U %4 ≥ |hata| %3
           _res("KAL_b.mechdb", 90.0, 1.0, ts="2026-01-01")]                   # eski koşu, yok sayılır
    k = C.kapsama(res, names=["KAL_a", "KAL_b"])
    assert k["n"] == 2 and k["kapsanan"] == 2
    assert k["max_hata_pct"] == pytest.approx(3.0)
    assert [x["ihtiyatli"] for x in k["rows"]] == [True, False]


def test_kapsama_guvenilmez_lsr_yok_sayilir(monkeypatch):
    import feacheck.kiyas as K
    monkeypatch.setitem(K.KIYASLAR, "KAL_c", {"olcu": {}, "aciklama": "", "ref": lambda p: {"gerilme": 100.0}})
    k = C.kapsama([_res("KAL_c", 97.0, 1.0, {"U_pct": 4.0, "reliable": False})], names=["KAL_c"])
    assert k["kapsanan"] == 0


def test_bcs_silindir_ust_uc_serbest():
    pytest.importorskip("cadquery")
    aile, p = C.VAKALAR["KAL_silindir_ince"]
    bcs = C._bcs(aile, p, C._geom(aile, p))
    assert [b[0] for b in bcs].count("Pressure") == 1
    assert all(abs(b[1][2] - p["L"]) > 1e-6 for b in bcs if b[0] == "Frictionless")


def test_rapor_farki_sayisal_ve_model_bicimi_diye_ayirir():
    from feacheck import report as R
    assert "model biçimi" in R._split_text({"kind": "value", "diff_pct": 4.08}, 2.45)
    assert "mesh hatasıyla açıklanabiliyor" in R._split_text({"kind": "value", "diff_pct": -0.5}, 1.0)
    assert R._split_text({"kind": "range", "diff_pct": None}, 1.0) == ""
