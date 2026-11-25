"""El hesabı şablonları: kıyas setinin bağımsız referanslarını yeniden üretmeli."""
import pytest

from feacheck.app import attach_handcalc
from feacheck.sablonlar import SABLONLAR, hesapla, ui_spec


def test_lame_k1():
    assert hesapla("kalin_cidarli_silindir", {"p": 100, "ri": 50, "ro": 100})["value"] == pytest.approx(233.3, abs=0.05)


def test_delikli_levha_k3():
    r = hesapla("delikli_levha", {"F": 50000, "W": 100, "d": 30, "t": 10})
    assert r["value"] == pytest.approx(167.6, abs=0.05)


def test_kademeli_mil_k4():
    assert hesapla("kademeli_mil_cekme", {"F": 100000, "D": 60, "d": 40, "r": 4})["value"] == pytest.approx(148.0, abs=0.1)


def test_konsol_k5_kok():
    assert hesapla("konsol_dikdortgen", {"F": 1000, "L": 200, "b": 10, "h": 20, "x": 0})["value"] == pytest.approx(300.0)


def test_burulma_von_mises():
    # τ = 16T/(πd³) = 16·1e5/(π·8000) = 63,66; σvM = √3·τ
    assert hesapla("mil_burulma", {"T": 1e5, "d": 20})["value"] == pytest.approx(110.27, abs=0.01)


def test_eksik_ve_aralik_disi_giris():
    with pytest.raises(ValueError, match="girilmedi"):
        hesapla("delikli_levha", {"F": 1, "W": 100, "d": 30})
    with pytest.raises(ValueError, match="geçerlilik"):
        hesapla("delikli_levha", {"F": 1, "W": 100, "d": 90, "t": 1})
    with pytest.raises(ValueError, match="bilinmiyor"):
        hesapla("yok", {})


def test_virgullu_sayi_kabul():
    assert hesapla("cekme_cubugu", {"F": "1000", "A": "12,5"})["value"] == pytest.approx(80.0)


def test_ui_spec_tum_sablonlar():
    spec = ui_spec()
    assert [s[0] for s in spec] == list(SABLONLAR)
    assert all(len(s[2]) >= 2 for s in spec)


def test_attach_sablonla_karsilastirir():
    res = {"design_stress": {"fine_mesh_mpa": 169.2}}
    attach_handcalc(res, {"sablon": "delikli_levha", "girdiler": {"F": 50000, "W": 100, "d": 30, "t": 10},
                          "tolerans": 5})
    hc = res["hand_calc"]
    assert hc["ok"] and hc["sablon"]["id"] == "delikli_levha"
    assert "Kt" in hc["note"]


def test_attach_sablon_hatasi_uyari_olur():
    res = {"design_stress": {"fine_mesh_mpa": 169.2}}
    attach_handcalc(res, {"sablon": "delikli_levha", "girdiler": {"F": 50000}})
    assert "hand_calc" not in res and "hesaplanamadı" in res["warnings"][0]


# ---------------------------------------------------------------- Ansys penceresi
def test_pencere_kodu_ascii_ve_derlenir(tmp_path):
    import ast

    from feacheck.app import build_button
    src = build_button(home=tmp_path, pyexe="python").read_bytes().decode("ascii")
    ast.parse(src)
    assert "def feacheck_pencere" in src and "R[\"girdi\"] = _GIRDI" in src
    # pencere, ana koşudan önce çağrılır; kıyas (sessiz) kipinde atlanır
    assert src.index("_GIRDI = feacheck_pencere()") < src.index('R["ok"] = bool(main())')
    assert 'globals().get("FEACHECK_SESSIZ")' in src
    assert chr(92) + "u0131" in src  # Türkçe metin kaçışlı


def test_girdi_sablon_hc_ye_cevrilir():
    from feacheck.pencere import girdi_to_hc
    g = {"elhesap": "delikli_levha", "tol": "5", "g_delikli_levha_F": "50000", "g_delikli_levha_W": "100",
         "g_delikli_levha_d": "30", "g_delikli_levha_t": "10", "yuk_tol": "3", "akma_tol": "", "e_tol": "2,5",
         "yorulma": "1", "sut": "400", "yuzey": "islenmis", "yyuk": "eksenel", "guven": "90", "R": "0", "cap": ""}
    hc = girdi_to_hc(g, {"key": "K3", "deger": 1.0, "yuk_toleransi": 9})
    assert hc["sablon"] == "delikli_levha" and "deger" not in hc and hc["tolerans"] == 5
    assert hc["girdiler"] == {"F": "50000", "W": "100", "d": "30", "t": "10"}
    assert hc["yuk_toleransi"] == 3 and hc["e_toleransi"] == 2.5 and "akma_toleransi" not in hc
    assert hc["yorulma"] == {"sut": 400.0, "yuzey": "islenmis", "yuk": "eksenel", "R": 0.0, "guvenilirlik": 90.0,
                             "cap": None}
    res = {"design_stress": {"fine_mesh_mpa": 169.2, "gci_pct": 2.85}}
    attach_handcalc(res, hc)
    assert res["hand_calc"]["ok"]


def test_girdi_yok_secilince_yaml_korunur():
    from feacheck.pencere import girdi_to_hc
    hc = girdi_to_hc({"elhesap": "", "tol": "5"}, {"key": "K3", "deger": 167.6})
    assert hc["deger"] == 167.6 and hc["key"] == "K3"
    assert girdi_to_hc(None, {"a": 1}) == {"a": 1}


def test_girdi_elle_deger():
    from feacheck.pencere import girdi_to_hc
    hc = girdi_to_hc({"elhesap": "elle", "elle_deger": "150,5", "tol": "10"}, None)
    assert hc["deger"] == 150.5 and hc["tolerans"] == 10
