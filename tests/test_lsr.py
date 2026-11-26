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


# ---------------------------------------------------------------- çapraz kontrol (GCI / LSR / ZZ)
def _cc_res(gci, lsr_u, reliable, k=None, sing=None):
    return {"design_stress": {"source": "max_von_mises", "gci_pct": gci, "fine_mesh_mpa": 127.43},
            "quantities": {"max_von_mises": {"lsr": {"U_pct": lsr_u, "reliable": reliable}}},
            "energy_error": {"rate": k} if k is not None else {}, "singularity": sing or {}}


def test_capraz_kontrol_delikli_plaka_gci_iyimser():
    # Gerçek koşu (25.11): GCI p = 3,8 ile %0,19; LSR %2,45 (Fs 1,25), h→0 125,33 ≈ Peterson 125,32
    from feacheck.analysis import cross_check
    c = cross_check(_cc_res(0.19, 2.45, True, k=2.02))
    assert not c["ok"] and "GCI iyimser" in c["items"][0] and "düzgün" in c["items"][1]
    assert c["gci_optimistic"] and c["lsr_pct"] == 2.45


def test_capraz_kontrol_duzensiz_lsr_uyari_degil():
    from feacheck.analysis import cross_check
    c = cross_check(_cc_res(0.36, 2.08, False, k=0.95, sing={"detected": True}))
    assert c["ok"] and "Fs = 3" in c["items"][0]


def test_capraz_kontrol_zz_tekillik_gosteriyor_arac_gormedi():
    from feacheck.analysis import cross_check
    c = cross_check(_cc_res(1.0, 1.1, True, k=0.6))
    assert not c["ok"] and "tekil" in c["items"][1]


def test_butce_lsr_buyukse_mesh_payi_lsr():
    from feacheck.uncertainty import budget
    b = budget(_cc_res(0.19, 2.45, True), {"load": 0})
    assert b["stress"]["rows"][0][0].startswith("Mesh (LSR") and b["stress"]["total_pct"] == pytest.approx(2.45)
    b2 = budget(_cc_res(0.36, 2.08, False), {"load": 0})
    assert b2["stress"]["rows"][0][0] == "Mesh (GCI)"


def test_gercek_delikli_plaka_guven_duser():
    """GERÇEK arayüzsüz koşu (25.11): GCI %0,19 (p = 3,8), LSR %2,45 güvenilir → güven 'yüksek'ten 'orta'ya."""
    import json
    from pathlib import Path

    from feacheck.analysis import evaluate
    raw = json.loads((Path(__file__).parent / "fixtures" / "delikli_plaka_arayuzsuz.json").read_text(encoding="utf-8"))
    r = evaluate(raw, {"exclusion_mm": raw["settings_used"]["exclusion_mm"], "gci_tol_pct": 5})
    ds = r["design_stress"]
    assert ds["confidence"] == "orta" and ds["lsr_pct"] == pytest.approx(2.45, abs=0.01)
    lsr = r["quantities"][ds["source"]]["lsr"]
    assert lsr["phi0"] == pytest.approx(125.32, abs=0.05)   # Peterson Kt referansı 125,32 MPa
    assert r["energy_error"]["rate"] == pytest.approx(2.02, abs=0.01)


def test_zz_adim_hizlari():
    from feacheck.analysis import energy_error
    h = [4.0, 2.0, 1.0]
    eta = [3 * 4.0 ** 3, 3 * 2.0 ** 2.5, 3 * 1.0 ** 2.5]   # ilk adım hızlı (asimptotik öncesi)
    r = energy_error([{"zz": {"eta_pct": e}} for e in eta], h)
    assert r["step_rates"][0] == pytest.approx(3.5) and r["last_rate"] == pytest.approx(2.5)


def test_radyus_yavas_yakinsama_ek_seviye_kurali():
    """Gerçek R5 serisi (25.11): 179,84 → 181,97 → 183,57 aynı yönde, p ≈ 0,70 < 1 → ek seviye; 185,44 → 185,04
    salınım (gürültü kuralı ayrı) ve K4'ün 154,6 → 152,78 → 152,73'ü hızlı yakınsıyor → ek seviye yok."""
    from feacheck.mech_converge import TEMPLATE
    a, b = TEMPLATE.index("def radius_slow("), TEMPLATE.index("def global_needs_more(")
    ns = {}
    exec(TEMPLATE[a:b], ns)
    assert ns["radius_slow"]([179.84, 181.97, 183.57], 1.5)
    assert not ns["radius_slow"]([183.57, 185.44, 185.04], 1.5)
    assert not ns["radius_slow"]([154.6, 152.78, 152.73], 1.5)


# ---------------------------------------------------------------- düğüm bütçesi planı (sahte mesh ile)
def _plan_ns(nodes_of_h, max_nodes=128000):
    from feacheck.mech_converge import TEMPLATE
    a, b = TEMPLATE.index("def plan_sizes("), TEMPLATE.index("def global_needs_more(")

    class Mesh:
        ElementSize = None
        Nodes = 0

        def GenerateMesh(self):
            self.Nodes = int(nodes_of_h(float(self.ElementSize)))

    ns = {"Quantity": lambda s: float(s.split()[0]), "CFG": {"max_nodes": max_nodes}, "R": {}, "warns": []}
    ns["warn"] = ns["warns"].append
    exec(TEMPLATE[a:b], ns)
    return ns, Mesh()


def test_butce_plani_ince_sac_uc_seviye_sigar():
    # NIST FTC-09 benzeri: N ∝ h^-2 (ince sac), 1,256 mm'de 178 bin düğüm
    ns, m = _plan_ns(lambda h: 178676 * (1.256 / h) ** 2)
    new = ns["plan_sizes"](m, [2.825, 1.883, 1.256], 1.5)
    assert 178676 * (1.256 / new[-1]) ** 2 <= 128000 and new[0] / new[1] == pytest.approx(1.5, rel=0.01)
    assert ns["R"]["budget_plan"]["exponent"] == pytest.approx(2.0, abs=0.05)


def test_butce_plani_sigiyorsa_dokunmaz():
    ns, m = _plan_ns(lambda h: 5000 * (4.15 / h) ** 3)
    assert ns["plan_sizes"](m, [4.15, 2.77, 1.84], 1.5) == [4.15, 2.77, 1.84]
    assert "budget_plan" not in ns["R"] and "coarse_shift" not in ns["R"]


def test_incelmeyen_kaba_seviye_atlanir():
    # NIST FTC-10 benzeri: 7,17 → 4,78 mm'de düğüm neredeyse sabit (özellik boyutu baskın), sonra normal büyür
    ns, m = _plan_ns(lambda h: 30789 if h > 5 else 32854 if h > 4 else 47609 * (3.186 / h) ** 1.32)  # gerçek: 81 189 @ 2,124
    new = ns["plan_sizes"](m, [7.167, 4.778, 3.186], 1.5)
    assert new[0] == 4.778 and ns["R"]["coarse_shift"]["dropped_mm"] == [7.167]


# ---------------------------------------------------------------- kör testten gelen kurallar
def test_mesh_incelmediyse_supheli():
    from feacheck.analysis import evaluate
    # düğüm 30 000 → 31 000 → 32 000: gerçek h oranı ~1,01; tepe değişmiyor ama bu bilgi taşımaz
    lv = [{"element_size_mm": s, "nodes": n, "max_vm": 100.0 + i * 0.01, "max_def": 0.1}
          for i, (s, n) in enumerate([(7.0, 30000), (4.7, 31000), (3.1, 32000)])]
    r = evaluate({"levels": lv}, {"exclusion_mm": 1.0, "gci_tol_pct": 5})
    ds = r.get("design_stress") or {}
    assert ds.get("verdict", "").startswith("şüpheli") and any("gerçekte incelmedi" in f for f in r["findings"])


def test_simetri_onerisi_yalniz_dugum_siniri_ve_genis_belirsizlikte():
    from feacheck.analysis import symmetry_hint
    raw = {"levels": [{"nodes": 1}, {"nodes": 2, "skipped": "dugum limiti (200000 > 128000)"}]}
    assert symmetry_hint(raw, {"design_stress": {"gci_pct": 6.0, "verdict": "güvenilir (geniş belirsizlik)"}})
    assert symmetry_hint(raw, {"design_stress": {"gci_pct": 0.5, "verdict": "güvenilir"}}) is None
    assert symmetry_hint({**raw, "symmetry_bcs": ["F1"]}, {}) is None


def test_bozuk_govde_bastirilir_ve_tek_govdede_dokunulmaz():
    from feacheck.mech_converge import TEMPLATE
    a, b = TEMPLATE.index("def drop_invalid_bodies("), TEMPLATE.index("def read_s1(")

    class B:
        def __init__(self, name, v):
            self.Name, self.Volume, self.Suppressed = name, v, False
    ns = {"q_mm": lambda q: float(q), "ST": {}, "warn": lambda m: None, "geometry_extent_mm": lambda: 100.0}  # (1,5·100)³ = 3,4e6
    exec(TEMPLATE[a:b], ns)
    good, zero, huge = B("parca", 5e5), B("NONE", 0.0), B("bozuk", 5e7)
    assert ns["drop_invalid_bodies"]([good, zero, huge]) == [good]
    assert zero.Suppressed and huge.Suppressed and len(ns["ST"]["suppressed"]) == 2
    only = B("tek", 0.0)
    assert ns["drop_invalid_bodies"]([only]) == [only] and not only.Suppressed


def test_en_kaba_mesh_sigmazsa_aciklayici_hata():
    from feacheck.analysis import evaluate
    r = evaluate({"levels": [{"element_size_mm": 114.49, "nodes": 157794,
                              "skipped": "dugum limiti (157794 > 128000)"}]}, {"exclusion_mm": 1, "gci_tol_pct": 5})
    assert "157.794 düğüm, eleman boyu 114.49 mm" in r["errors"][0] and "defeaturing" in r["errors"][0]


def test_radyus_hedefi_oturmus_tepede_acilmaz():
    """K7 (mil dış yüzeyi, tepe iniyor) → seri yok; CTC-05 (dışbükey radyus, tepe büyüyor) → seri; FTC-09 (global tepe
    düzlemsel ve tekil, bölge dışı tepe radyusta ve büyüyor) → bölge dışı kaynağıyla seri."""
    from feacheck.mech_converge import TEMPLATE
    a, b = TEMPLATE.index("def radius_target("), TEMPLATE.index("def peak_node(")
    ns = {"CFG": {"gci_tol_pct": 5.0}, "CURVED": ("Cylind", "Cone", "Torus")}
    exec(TEMPLATE[a:b], ns)
    cyl = [{"id": 9, "type": "GeoSurfaceCylinder", "radii_mm": [10.0], "convexity": "Convex"}]

    def lv(v, h, faces, out=None):
        return {"max_vm": v, "element_size_mm": h, "max_faces": faces,
                "max_outside_zone": {"value": out[0], "faces": out[1]} if out else None}
    k7 = [lv(114.34, 4.5, cyl), lv(112.43, 3.0, cyl), lv(110.82, 2.0, cyl)]
    assert ns["radius_target"](k7) is None
    ctc5 = [lv(2.27, 27.6, cyl), lv(2.28, 18.4, cyl), lv(2.42, 12.3, cyl)]
    assert ns["radius_target"](ctc5)[4] == "global"
    plane = [{"id": 1, "type": "GeoSurfacePlane", "radii_mm": []}]
    hole = [{"id": 7, "type": "GeoSurfaceCylinder", "radii_mm": [6.35], "convexity": "Concave"}]
    ftc9 = [lv(75.7, 3.54, plane, (57.79, hole)), lv(111.7, 2.36, plane, (62.85, hole)),
            lv(126.0, 1.57, plane, (66.18, hole))]
    assert ns["radius_target"](ftc9)[4] == "bolge_disi"


def test_ince_sac_kalinlik_bir_elemanin_altinda_supheli():
    from feacheck.analysis import evaluate
    lv = [{"element_size_mm": s, "nodes": n, "max_vm": v, "max_def": 0.1}
          for s, n, v in ((6.0, 30000, 199.0), (4.0, 70000, 200.0), (2.8, 160000, 200.5))]
    r = evaluate({"levels": lv, "t_eff_mm": 1.9}, {"exclusion_mm": 1.0, "gci_tol_pct": 5})
    ds = r.get("design_stress") or {}
    assert ds.get("verdict", "").startswith("şüpheli (kalınlık") and any("shell" in f for f in r["findings"])
