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


def test_kor_referanslari_el_formulleriyle_ayni():
    # dış basınçlı silindir, iç yüzey: |σθ| = 2 po ro²/(ro² − ri²)
    assert C._ref_lame_genel({"ri": 30.0, "ro": 50.0, "po": 50.0})["gerilme"] == pytest.approx(156.25)
    # yalnız iç basınçta genel formül eski Lamé ile aynı
    assert C._ref_lame_genel({"ri": 30.0, "ro": 60.0, "pi": 100.0})["gerilme"] == pytest.approx(233.333, abs=1e-3)
    # dış basınçlı küre: 1,5 po ro³/(ro³ − ri³)
    assert C._ref_kure_genel({"ri": 30.0, "ro": 50.0, "po": 60.0})["gerilme"] == pytest.approx(
        1.5 * 60 * 50 ** 3 / (50 ** 3 - 30 ** 3))
    # kare burulma: τ = T/(0,208 a³) (Roark, 3 hane)
    v = C._ref_dikdortgen_burulma({"a": 30.0, "b": 30.0, "T": 300000.0})["gerilme"]
    assert v == pytest.approx(math.sqrt(3) * 300000 / (0.208 * 30 ** 3), rel=2e-3)
    # 2:1 dikdörtgen: α = 0,246 (Roark)
    v = C._ref_dikdortgen_burulma({"a": 40.0, "b": 20.0, "T": 200000.0})["gerilme"]
    assert v == pytest.approx(math.sqrt(3) * 200000 / (0.246 * 40 * 20 ** 2), rel=3e-3)


def test_kor_vakalari_kalibrasyon_vakalariyla_cakismaz():
    assert not set(C.KOR_VAKALAR) & set(C.VAKALAR)
    adlar = [a.lower() for a in list(C.KOR_VAKALAR) + list(C.VAKALAR)]
    assert not any(a != b and a in b for a in adlar for b in adlar)   # ad eşleşmesi alt dizgiyle yapılıyor


def test_egri_cubuk_golovin_dengede():
    # Kesitte bileşke kuvvet 0, bileşke moment M/t (işaret yöntemine göre ±); σr iç ve dış yüzde 0
    p = {"ri": 20.0, "ro": 50.0, "t": 10.0, "M": 300000.0}
    n = 4000
    h = (p["ro"] - p["ri"]) / n
    rs = [p["ri"] + h * (i + 0.5) for i in range(n)]
    st = [C._egri_gerilme(p, r)[1] for r in rs]
    assert abs(sum(s * h for s in st)) < 1e-3 * p["M"] / p["t"] / (p["ro"] - p["ri"])
    assert abs(abs(sum(s * r * h for s, r in zip(st, rs))) - p["M"] / p["t"]) < 1e-4 * p["M"] / p["t"]
    assert abs(C._egri_gerilme(p, p["ri"])[0]) < 1e-9 and abs(C._egri_gerilme(p, p["ro"])[0]) < 1e-9
    # Düz çubuğa yakınsar: ri → büyük, kalınlık 30 → σ ≈ 6M/(t h²)
    q = {"ri": 1e5, "ro": 1e5 + 30.0, "t": 10.0, "M": 300000.0}
    assert abs(abs(C._egri_gerilme(q, q["ri"])[1]) / (6 * 300000.0 / (10 * 30 ** 2)) - 1) < 1e-3


def test_kor3_referanslari():
    r = C._ref_elips_burulma({"a": 30.0, "b": 15.0, "T": 200000.0})["gerilme"]
    assert r == pytest.approx(math.sqrt(3) * 2 * 200000.0 / (math.pi * 30 * 15 ** 2))
    # elips a = b: dairesel milin τ = 16T/(πD³) çıkar
    r = C._ref_elips_burulma({"a": 15.0, "b": 15.0, "T": 1e5})["gerilme"]
    assert r == pytest.approx(C._ref_burulma({"D": 30.0, "T": 1e5})["gerilme"])
    assert C._ref_ucgen_burulma({"a": 40.0, "T": 150000.0})["gerilme"] == pytest.approx(math.sqrt(3) * 20 * 150000 / 64000)
    # birleşik: yalnız M → eski değer; yalnız T → burulma; yalnız F → F/A
    assert C._ref_egilme_genel({"D": 30.0, "M": 4e5})["gerilme"] == pytest.approx(4e5 * 15 / (math.pi * 30 ** 4 / 64))
    assert C._ref_egilme_genel({"D": 30.0, "T": 1e5})["gerilme"] == pytest.approx(C._ref_burulma({"D": 30.0, "T": 1e5})["gerilme"])
    assert C._ref_egilme_genel({"D": 20.0, "F": 5e4})["gerilme"] == pytest.approx(5e4 / (math.pi * 100))


def test_kor3_sinir_sartlari():
    pytest.importorskip("cadquery")
    p = C.KOR_VAKALAR["KOR3_egri_cubuk_genis"][1]
    b = C._bcs("egri", p, C._geom("egri", p))
    assert sorted(x[0] for x in b) == ["Fixed", "Frictionless", "Frictionless", "Moment"]
    p = C.KOR_VAKALAR["KOR3_boru_egilme_burulma"][1]
    b = C._bcs("yuvarlak", p, C._geom("yuvarlak", p))
    assert sorted((x[0], x[4]) for x in b if x[0] != "Fixed") == [("Moment", "x"), ("Moment", "z")]
    p = C.KOR_VAKALAR["KOR3_ucgen_burulma"][1]
    b = C._bcs("ucgen", p, C._geom("ucgen", p))
    assert [x[0] for x in b] == ["Fixed", "Moment"] or sorted(x[0] for x in b) == ["Fixed", "Moment"]
    p = C.KOR_VAKALAR["KOR3_elips_burulma"][1]
    b = C._bcs("elips", p, C._geom("elips", p))
    assert sorted(x[0] for x in b) == ["Fixed", "Moment"]


def test_wilson_araligi():
    # 16/19 → %95 Wilson aralığı yaklaşık %62–94 (küçük örneklemde kapsama oranının belirsizliği)
    lo, hi = C.wilson(16, 19)
    assert abs(lo - 0.624) < 0.005 and abs(hi - 0.945) < 0.005
    assert C.wilson(0, 0) == (None, None)
    assert C.wilson(13, 13)[1] == 1.0 and C.wilson(13, 13)[0] < 0.8


def test_inglis_referansi():
    r = C._REF_KOR["inglis"](C.KOR_VAKALAR["KOR4_inglis_kt5"][1])
    assert abs(r["gerilme"] - 100.0) < 1e-9            # σ∞ = 4000/(100·2) = 20 MPa, Kt = 5
    assert abs(C._REF_KOR["inglis"](C.KOR_VAKALAR["KOR4_inglis_kt7"][1])["gerilme"] - 140.0) < 1e-9
    assert abs(C._REF_KOR["inglis"](C.KOR_VAKALAR["KOR4_inglis_kt11"][1])["gerilme"] - 220.0) < 1e-9


def test_inglis_sinir_sartlari():
    pytest.importorskip("cadquery")
    p = C.KOR_VAKALAR["KOR4_inglis_kt5"][1]
    shape = C._geom("inglis", p)
    bc = C._bcs("inglis", p, shape)
    assert sorted(b[0] for b in bc) == ["Force", "Frictionless", "Frictionless", "Frictionless"]
    f = [b for b in bc if b[0] == "Force"][0]
    assert f[1][1] == 100.0 and f[2] == 200.0 and f[4] == "y"
    hacim = shape.val().Volume()
    assert abs(hacim - (100 * 100 - 3.141592653589793 * 10 * 5 / 4) * 2) < 1e-3


def test_blok_kenar_ve_serit_sinir_sartlari():
    pytest.importorskip("cadquery")
    p = C.KOR_VAKALAR["KOR4_kenar_yuku"][1]
    shape = C._geom("blok", p)
    tops = [f for f in shape.val().Faces() if abs(f.Center().z - 100.0) < 1e-6]
    assert len(tops) == 2                                   # üst yüz x = 0'da bölündü (kenar var)
    assert any(abs(e.Center().x) < 1e-6 and abs(e.Center().z - 100) < 1e-6 and abs(e.Length() - 100) < 1e-6
               for e in shape.val().Edges())
    bc = C._bcs("blok", p, shape)
    assert [b for b in bc if b[0] == "ForceEdge"] == [("ForceEdge", (0.0, 50.0, 100.0), 100.0, -1000.0, "z")]
    assert sum(1 for b in bc if b[0] == "Frictionless") == 5 and not any(b[0] == "Fixed" for b in bc)  # alt ve y=0 yüzü de ikiye bölündü
    q = C.KOR_VAKALAR["KOR4_serit_basinc"][1]
    bq = C._bcs("blok", q, C._geom("blok", q))
    pr = [b for b in bq if b[0] == "Pressure"]
    assert len(pr) == 1 and pr[0][2] == 400.0 and pr[0][3] == 2.5   # 4 × 100 mm şerit, 1000 N


def test_serit_duzlem_sd_referansi():
    r = C._REF_KOR["blok"](C.KOR_VAKALAR["KOR4_serit_ds"][1])
    assert abs(r["gerilme"] - 1.471) < 0.002 and r["tol"] == 5.0
    assert C._REF_KOR["blok"](C.KOR_VAKALAR["KOR4_kenar_yuku"][1])["gerilme"] is None
