import math
import copy

import pytest

from feacheck.analysis import evaluate
from feacheck.converge import auto_sizes
from feacheck.gci import gci3, rep_h
from feacheck.report import write
from feacheck.store import Store


def test_gci_recovers_order_and_exact_value():
    h = [1.0, 1.5, 2.25]
    phi = [10 + 0.3 * x ** 2 for x in h]           # p = 2, gerçek değer 10
    g = gci3(phi, h)
    assert g["status"] == "converging"
    assert g["p"] == pytest.approx(2.0, abs=1e-6)
    assert g["extrapolated"] == pytest.approx(10.0, abs=1e-9)


def test_gci_variable_ratio():
    h = [1.0, 1.4, 2.3]
    phi = [5 + 0.2 * x ** 1.5 for x in h]
    g = gci3(phi, h)
    assert g["p"] == pytest.approx(1.5, abs=1e-5) and g["extrapolated"] == pytest.approx(5, abs=1e-6)


def test_gci_flags_divergence():
    assert gci3([169.45, 138.87, 125.04], [1, 2, 4])["status"] == "diverging"   # gerçek aks verisi


def _aks_raw():
    """Aksın gerçekçi taklidi: tepe mesnette büyüyor, 20 mm ötesi kiriş teorisine yakınsıyor."""
    lv = []
    for size, n, vm, vmo, d, pr in [(4.97, 6100, 126.0, 113.2, 0.85030, 113.3),
                                    (3.31, 19800, 141.0, 114.1, 0.85055, 113.85),
                                    (2.21, 63000, 162.0, 114.45, 0.85068, 114.0)]:
        lv.append({"element_size_mm": size, "nodes": n, "elements": n // 4, "quality_min": 0.4, "quality_avg": 0.8,
                   "skewness_max": 0.6, "state": "Solved", "max_vm": vm, "max_def": d,
                   "max_location": {"value": vm, "xyz_mm": [0, 10, 0], "dist_to_bc_mm": 0.0},
                   "max_outside_zone": {"value": vmo, "xyz_mm": [0, 10, 20.1], "dist_to_bc_mm": 20.1},
                   "reaction_n": [0.0, 500.0, 0.0], "probe": {"value": pr, "dist_mm": 0.3}})
    return {"ok": True, "analysis": "CADFEA Static", "levels": lv, "probe_xyz_mm": [0, 10, 20.9], "warnings": [], "errors": [],
            "applied_force_n": [0.0, -500.0, 0.0]}


def test_aks_verdict():
    r = evaluate(_aks_raw(), {"exclusion_mm": 20, "gci_tol_pct": 5, "yield_mpa": 250, "model_size_mm": 39.7})
    assert r["singularity"]["detected"]
    ds = r["design_stress"]
    assert ds["source"] == "von_mises_probe"
    assert ds["value_mpa"] == pytest.approx(114.0, abs=0.3)       # el hesabı z=20.9 mm: 114.0 MPa
    assert ds["verdict"] == "güvenilir"
    assert r["quantities"]["max_deformation"]["verdict"] == "güvenilir"
    assert r["equilibrium"]["ok"]


def test_auto_sizes_aks():
    sizes, ex = auto_sizes(math.pi * 10 ** 2 * 200)
    assert sizes[0] == pytest.approx(4.97, abs=0.01) and ex == pytest.approx(19.9, abs=0.1)


def test_report_and_store(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    r = evaluate(_aks_raw(), {"exclusion_mm": 20, "gci_tol_pct": 5, "yield_mpa": 250, "model_size_mm": 39.7})
    r.update({"model": "aks.mechdb", "timestamp": "2026-11-14T08:00:00", "duration_s": 1,
              "settings": {"exclusion_mm": 20, "max_nodes": 128000, "gci_tol_pct": 5}})
    st = Store.find_or_here()
    st.init()
    rid, folder = st.save(r)
    html = write(r, folder / "report.html").read_text(encoding="utf-8")
    assert "Tekillik ayrıldı" in html and "<svg" in html
    assert st.log()[0]["id"] == rid


def test_oscillatory_small_spread_is_reliable():
    from feacheck.analysis import _quantity
    lv = [{"x": v} for v in (112.3, 114.6, 113.8)]       # gerçek aks bölge dışı değerleri
    q = _quantity("x", "MPa", lv, 5.0, [0.2, 0.13, 0.09])
    assert q["gci"]["status"] == "oscillatory" and q["verdict"] == "güvenilir (salınımlı)"


def test_singularity_with_oscillating_max():
    """Gerçek aks verisi: maks 125.9 -> 124.9 -> 138 (salınımlı ama sonunda büyüyor)."""
    from test_feacheck import _aks_raw
    raw = _aks_raw()
    for lv, v in zip(raw["levels"], (125.9, 124.9, 138.0)):
        lv["max_vm"] = v
    r = evaluate(raw, {"exclusion_mm": 20, "gci_tol_pct": 5, "yield_mpa": 250, "model_size_mm": 39.7})
    assert r["singularity"]["detected"] and r["design_stress"]["source"] == "von_mises_probe"


def test_setup_and_finalize(tmp_path):
    import ast
    from feacheck.app import finalize, setup
    r = setup(home=tmp_path / "fc", desktop=tmp_path / "desk", pyexe=r"C:\env\python.exe")
    loader = r["button"].read_text(encoding="ascii")
    ast.parse(loader)
    assert "build-button" in loader
    src = (tmp_path / "fc" / "feacheck_button_full.py").read_text(encoding="ascii")
    ast.parse(src)
    assert '"__ACTIVE__"' in src and "Process.Start" in src and "except Exception as _e" in src
    assert r["bat"].exists()
    raw = _aks_raw()
    raw.update({"volume_mm3": 62831.85, "duration_s": 24.0,
                "settings_used": {"sizes_mm": [4.97, 3.31, 2.21], "exclusion_mm": 19.9, "max_nodes": 128000}})
    rid, html, res = finalize(raw, yield_mpa=250, store=Store(tmp_path / "st"), open_browser=False, tol=5.0)
    assert res["singularity"]["detected"] and html.exists()


def _lbracket_raw(peak, away, sharp=True):
    """L-braket taklidi: keskin köşede tepe büyür (q≈0.46), köşeden uzakta yakınsar."""
    lv = []
    for (size, n), pk, aw in zip([(4.35, 6000), (2.9, 18000), (1.93, 56000)], peak, away):
        lv.append({"element_size_mm": size, "h_eff_mm": size, "nodes": n, "max_vm": pk, "max_def": 0.20,
                   "quality_min": 0.4, "quality_avg": 0.8, "skewness_max": 0.6, "aspect_max": 3.0,
                   "max_location": {"value": pk, "xyz_mm": [10, 15, 10], "dist_to_bc_mm": 55.0},
                   "max_outside_zone": {"value": pk, "xyz_mm": [10, 15, 10], "dist_to_bc_mm": 55.0},
                   "max_away_from_peak": {"value": aw, "xyz_mm": [40, 15, 0], "dist_to_bc_mm": 40.0},
                   "probe": {"value": pk}, "reaction_n": [1000.0, 0, 0]})
    return {"ok": True, "levels": lv, "warnings": [], "errors": [], "applied_force_n": [0, 0, 0],
            "applied_force_vector_mag_n": 1000.0, "applied_force_vector_count": 1, "probe_xyz_mm": [10, 15, 10]}


def test_geometric_singularity_sharp_corner():
    peak = [100 * (4.35 / h) ** 0.456 for h in (4.35, 2.9, 1.93)]           # 100, 120, 145
    r = evaluate(_lbracket_raw(peak, [60.0, 61.0, 61.3]),
                 {"exclusion_mm": 17, "gci_tol_pct": 5, "yield_mpa": 250, "model_size_mm": 35})
    assert r["singularity"]["detected"] and r["singularity"]["kind"] == "geometrik"
    assert r["design_stress"]["source"] == "von_mises_away_from_peak"
    assert r["equilibrium"]["ok"] and r["equilibrium"]["applied_n"] is None   # vektörle tanımlı kuvvet


def test_filleted_corner_converges():
    r = evaluate(_lbracket_raw([88.0, 92.0, 93.3], [60.0, 61.0, 61.3]),
                 {"exclusion_mm": 17, "gci_tol_pct": 5, "yield_mpa": 250, "model_size_mm": 35})
    assert not r["singularity"]["detected"]
    assert r["design_stress"]["source"] == "max_von_mises" and r["design_stress"]["verdict"].startswith("güvenilir")


def test_local_mode_uses_local_size():
    raw = _lbracket_raw([88.0, 92.0, 93.3], [60, 61, 61.3])
    raw["mode"] = "local"
    for lv, n in zip(raw["levels"], (6000, 7000, 9000)):    # yerel incelmede düğüm az artar
        lv["nodes"] = n
    r = evaluate(raw, {"exclusion_mm": 17, "gci_tol_pct": 5, "yield_mpa": 250, "model_size_mm": 35})
    assert r["mode"] == "local" and r["quantities"]["max_von_mises"]["gci"]["r21"] == pytest.approx(1.503, abs=0.01)


def test_matml_yield(tmp_path):
    from feacheck.matml import read_yields
    xml = """<?xml version="1.0"?><EngineeringData><Materials><MatML_Doc>
<Material><BulkDetails><Name>Structural Steel</Name>
 <PropertyData property="pr1"><Data format="string">-</Data>
  <ParameterValue parameter="pa1" format="float"><Data>250000000</Data></ParameterValue></PropertyData>
</BulkDetails></Material>
<Metadata><ParameterDetails id="pa1"><Name>Tensile Yield Strength</Name><Units><Unit><Name>Pa</Name></Unit></Units></ParameterDetails></Metadata>
</MatML_Doc></Materials></EngineeringData>"""
    f = tmp_path / "m.xml"
    f.write_text(xml)
    assert read_yields(f) == {"Structural Steel": pytest.approx(250.0)}


def test_settings_file(tmp_path):
    from feacheck.app import load_settings
    s = load_settings(tmp_path)
    assert s["max_nodes"] == 128000 and s["local_refine"] is False and (tmp_path / "ayarlar.yaml").exists()


def test_bc_locations_in_report(tmp_path):
    raw = _aks_raw()
    raw["tree"] = [{"type": "FixedSupport", "name": "Fixed Support", "state": "FullyDefined", "suppressed": False,
                    "faces": [{"id": 12, "c": [80.0, 15.0, 5.0], "area_mm2": 300.0}]},
                   {"type": "Force", "name": "Force", "state": "FullyDefined", "suppressed": False,
                    "faces": [{"id": 30, "c": [5.0, 15.0, 70.0], "area_mm2": 300.0}]},
                   {"type": "AnalysisSettings", "name": "Analysis Settings", "state": "FullyDefined"}]
    r = evaluate(raw, {"exclusion_mm": 20, "gci_tol_pct": 5})
    assert [b["name"] for b in r["bcs"]] == ["Fixed Support", "Force"]
    html = write(r, tmp_path / "r.html").read_text(encoding="utf-8")
    assert "Sınır şartları" in html and "(80; 15; 5)" in html and "(5; 15; 70)" in html


# ---- Faz 0: kenar durumları
from feacheck.gci import gci3 as _g3


def test_gci_guards():
    assert _g3([1.0, 1.1, 1.2], [1.0, 1.0, 1.5])["status"] == "invalid"        # r21 = 1
    assert _g3([1.0, 1.0, 1.0], [1.0, 1.5, 2.25])["status"] == "exact"
    assert _g3([1.0, 1.1, 0.95], [1.0, 1.5, 2.25])["status"] == "oscillatory"
    # oran ~1 -> p ~ 0: sıfıra bölme olmamalı, asimptotik değil işaretlenmeli
    g = _g3([1.0, 1.01, 1.0201], [1.0, 1.5, 2.25])
    assert g["status"] in ("converging", "diverging")
    if g["status"] == "converging":
        assert g.get("non_asymptotic") and g["fs"] == 3.0


def test_gci_non_asymptotic_uses_fs3():
    g = _g3([100.0, 100.5, 110.0], [1.0, 1.5, 2.25])     # p çok büyük
    assert g["non_asymptotic"] and g["fs"] == 3.0 and g["p"] <= 4.0


def test_quantity_missing_middle_level():
    from feacheck.analysis import _quantity
    levels = [{"probe": {"value": 100.0}}, {"probe": None}, {"probe": {"value": 101.0}}, {"probe": {"value": 101.2}}]
    q = _quantity("probe.value", "MPa", levels, 5, [4.0, 3.0, 2.0, 1.0])
    assert q["values"] == [100.0, 101.0, 101.2]
    assert q["gci"]["r21"] == 2.0 and q["gci"]["r32"] == 2.0    # h=[4,2,1], ortadaki 3 atıldı
    assert q["missing_levels"] == 1


def test_bc_singularity_rejects_unreliable_probe():
    raw = _aks_raw()
    for lv, v in zip(raw["levels"], (100.0, 120.0, 150.0)):      # probe ıraksıyor
        lv["probe"]["value"] = v
    r = evaluate(raw, {"exclusion_mm": 20, "gci_tol_pct": 5, "yield_mpa": 250})
    assert r["singularity"]["kind"] == "sınır şartı"
    probe = next(t for t in r["decision_trace"] if t["source"] == "von_mises_probe")
    assert not probe["accepted"]
    assert r.get("design_stress", {}).get("source") != "von_mises_probe"


def test_finalize_user_yield_wins(tmp_path):
    from feacheck.app import finalize
    from feacheck.store import Store
    raw = _aks_raw()
    raw["yield_mpa"] = 999.0
    _, _, res = finalize(raw, yield_mpa=250, store=Store(tmp_path / "st"), open_browser=False, tol=5.0)
    assert res["settings"]["yield_mpa"] == 250 and res["yield_source"] == "kullanıcı girişi"


def test_store_same_second_no_crash(tmp_path):
    from feacheck.store import Store
    st = Store(tmp_path / "st")
    a, _ = st.save({"model": "x"})
    b, _ = st.save({"model": "x"})
    assert a != b


def test_cli_comma_number():
    from feacheck.cli import _num
    assert _num("250,5") == 250.5


# ---- dışlama mesafesi (√A kuralı)
from feacheck.analysis import exclusion_distance  # noqa: E402


def test_dislama_kompakt_parca_eski_kuralla_ayni():
    # L-braket: mesnet ve yük yüzü 30×10 = 300 mm² → √A = 17,3; Lc/2 = 17,4
    ex, rule = exclusion_distance({"F": [{"area_mm2": 300.0}], "S": [{"area_mm2": 300.0}]}, 34.76, 4.345)
    assert ex == 17.32 and rule.startswith("√A")


def test_dislama_ince_parca_kuculur():
    # 500×40×3 mm şerit: uç yüzü 120 mm² → √A ≈ 11,0 (eski kural Lc/2 ≈ 19,6 mm idi)
    lc = (500 * 40 * 3) ** (1 / 3)
    ex, _ = exclusion_distance({"Fix": [{"area_mm2": 120.0}], "F": [{"area_mm2": 120.0}]}, lc, 2.8)
    assert 10.5 < ex < 11.5 and ex < lc / 2


def test_dislama_sinirlar():
    assert exclusion_distance({"F": [{"area_mm2": 1.0}]}, 40.0, 3.0)[0] == 6.0      # alt sınır 2·h0
    assert exclusion_distance({"F": [{"area_mm2": 1e5}]}, 40.0, 3.0)[0] == 20.0     # üst sınır Lc/2
    assert exclusion_distance({}, 40.0, 3.0) == (20.0, "Lc/2 (yüz alanı okunamadı)")


def test_dislama_sablonla_ayni_kural():
    """Mechanical şablonu aynı kuralı IronPython'da tekrarlıyor; şablon kodunu çalıştırıp karşılaştır."""
    from feacheck.mech_converge import TEMPLATE
    start = TEMPLATE.index('    if CFG.get("exclusion_mm") is None:')
    end = TEMPLATE.index('        R["exclusion_rule"] = rule') + len('        R["exclusion_rule"] = rule')
    block = "\n".join(l[4:] for l in TEMPLATE[start:end].splitlines())
    for bcl, lc, h0 in [({"a": [{"area_mm2": 300.0}], "b": [{"area_mm2": 300.0}]}, 34.76, 4.345),
                        ({"a": [{"area_mm2": 1.0}]}, 40.0, 3.0), ({"a": [{"area_mm2": 1e5}]}, 40.0, 3.0),
                        ({"a": [{"area_mm2": 120.0}, {"area_mm2": 80.0}]}, 39.1, 2.8),
                        ({"a": [{"area_mm2": 800.0, "span_mm": 44.7}]}, 49.3, 3.0)]:
        for sym, smooth in (([], []), (["a"], []), ([], ["a"])):
            for ext in (None, 150.0, 300.0):
                env = {"CFG": {"exclusion_mm": None, "sizes_mm": [h0]},
                       "R": {"bc_locations": bcl, "symmetry_bcs": sym, "smooth_bcs": smooth}, "lc": lc, "ext": ext}
                exec(block, env)
                assert env["CFG"]["exclusion_mm"] == exclusion_distance(bcl, lc, h0, skip=sym + smooth, ext_mm=ext)[0]


def test_dislama_ust_siniri_uzun_cubukta_l4():
    # 40×20×150 burulma çubuğu: yüz köşegeni 44,7 mm; Lc/2 = 24,7 kırpıyordu, L/4 = 37,5
    bcl = {"Fix": [{"area_mm2": 800.0, "span_mm": 44.72}]}
    assert exclusion_distance(bcl, 49.3, 3.0, ext_mm=150.0) == (37.5, "max(Lc/2, L/4) (üst sınır)")
    assert exclusion_distance(bcl, 71.1, 3.0, ext_mm=300.0)[0] == 44.72


def test_simetri_duzlemi_dislama_disinda():
    bcl = {"Sim": [{"area_mm2": 1e4}], "F": [{"area_mm2": 100.0}]}
    assert exclusion_distance(bcl, 100.0, 2.0, skip=["Sim"]) == (10.0, "√A (en büyük mesnet/yük yüzü)")


def test_converge_yolu_buton_ile_ayni_ayarlari_kullanir(monkeypatch, tmp_path):
    """`feacheck converge` boyutları kendisi hesaplamamalı (kalınlık sınırı şablonda) ve ayarlar.yaml'ı uygulamalı."""
    import json as _json
    from pathlib import Path as _P
    import feacheck.converge as cv
    from feacheck.app import template_cfg
    seen = {}
    monkeypatch.setattr(cv, "pylit", lambda c: seen.setdefault("cfg", dict(c)) and "{}")
    raw = _json.loads((_P(__file__).parent / "fixtures" / "lbraket_keskin_yuzbilgili.json").read_text(encoding="utf-8"))
    raw.setdefault("settings_used", {}).update({"sizes_mm": [4.345, 2.897, 1.931], "exclusion_mm": 17.38})

    class FakeSession:
        def run(self, code):
            if "names = [a.Name" in code:
                return "100000.0|1|Static Structural"
            if code.startswith("ExtAPI.DataModel.Project.Open"):
                return ""
            return _json.dumps(raw)

    st = {"max_nodes": 90000, "gci_tol_pct": 3.0, "levels": 4, "ratio": 1.4,
          "local_refine": False, "radius_refine": True}
    res = cv.run_converge(tmp_path / "m.mechdb", version=241, session=FakeSession(), settings=st, log=lambda *_: None)
    c = seen["cfg"]
    assert c["sizes_mm"] == [] and c["exclusion_mm"] is None          # şablon hesaplasın
    assert c["levels"] == 4 and c["ratio"] == 1.4 and c["max_nodes"] == 90000 and c["radius_refine"] is True
    assert c == template_cfg(st, analysis=None)                         # butonla aynı kural
    assert res["settings"]["gci_tol_pct"] == 3.0
    assert res["settings"]["sizes_mm"] == [4.345, 2.897, 1.931]       # raporda gerçekten kullanılan boyutlar


def _template_func(name):
    import ast
    from feacheck.mech_converge import TEMPLATE
    tree = ast.parse(TEMPLATE.replace("__CFG_LITERAL__", "{}"))
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    ns = {}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), "<tpl>", "exec"), ns)
    return ns[name]


def test_radyus_ek_seviye_karari():
    f = _template_func("radius_needs_more")
    assert f([179.8, 180.9, 182.4], 5.0)        # küçük, son adım büyüyor → yön belirsiz, bir seviye daha
    assert f([180.0, 181.0, 180.5], 5.0)        # küçük salınım → bir seviye daha
    assert not f([170.0, 178.0, 181.0], 5.0)    # adım > eşik/2 → normal GCI kararına bırak
    assert not f([180.0, 181.0, 181.3], 5.0)    # küçük ve azalan → yeterli
    assert not f([180.0, 181.0], 5.0)


def test_radyus_dort_seviye_son_ucten_gci(tmp_path):
    """4 seviyeli yerel seride GCI son üç seviyeden; ek seviye raporda belirtilir."""
    import json as _json
    from pathlib import Path as _P
    raw = _json.loads((_P(__file__).parent / "fixtures" / "lbraket_r5_radyus_serisi.json").read_text(encoding="utf-8"))
    rs = raw["radius_series"]
    last = dict(rs["levels"][-1])
    v = [x["max_vm"] for x in rs["levels"] if "max_vm" in x]
    last.update({"element_size_mm": round(rs["sizes_mm"][-1] / 1.5, 4), "max_vm": v[-1] + 0.3 * (v[-1] - v[-2])})
    rs["levels"].append(last)
    rs["sizes_mm"] = rs["sizes_mm"] + [last["element_size_mm"]]
    rs["extra_level"] = "test"
    r = evaluate(raw, {"exclusion_mm": 17.38, "gci_tol_pct": 5})
    q = r["quantities"]["radius_peak"]
    assert len(q["values"]) == 4 and q["verdict"].startswith("güvenilir")
    assert r["radius_series"]["extra_level"]
    out = write(r, tmp_path / "r.html").read_text(encoding="utf-8")
    assert "bir seviye daha çözüldü" in out


def test_global_ek_seviye_karari():
    f = _template_func("global_needs_more")
    ns = f.__globals__
    ns["radius_needs_more"] = _template_func("radius_needs_more")
    def lv(n, vm, out):
        return {"nodes": n, "max_vm": vm, "max_def": 1.0, "max_outside_zone": {"value": out}}
    belirsiz = [lv(4000, 130.0, 130.0), lv(11000, 131.0, 131.0), lv(30000, 132.5, 132.5)]
    assert f(belirsiz, 5.0, 128000)
    assert not f(belirsiz, 5.0, 60000)              # bir sonraki seviye (~82k düğüm) limite sığmaz
    tekil = [lv(4000, 137.2, 133.0), lv(11000, 159.0, 133.6), lv(30000, 195.6, 133.7)]
    assert not f(tekil, 5.0, 128000)                # tekil tepe kuralı tetiklemez, aday azalarak yakınsıyor
    assert not f(belirsiz[:2], 5.0, 128000)


def test_global_dort_seviye_degerlendirme(tmp_path):
    import json as _json
    from pathlib import Path as _P
    raw = _json.loads((_P(__file__).parent / "fixtures" / "plaka_basinc.json").read_text(encoding="utf-8"))
    solved = [x for x in raw["levels"] if "max_vm" in x]
    last = _json.loads(_json.dumps(solved[-1]))
    last["element_size_mm"] = round(last["element_size_mm"] / 1.5, 3)
    last["nodes"] = int(last["nodes"] * 2.8)
    raw["levels"].append(last)
    raw["extra_level"] = "test"
    r = evaluate(raw, {"exclusion_mm": 5.0, "gci_tol_pct": 5})
    assert r["extra_level"] and len(r["quantities"]["max_von_mises"]["values"]) == 4
    assert "bir global seviye daha çözüldü" in write(r, tmp_path / "r.html").read_text(encoding="utf-8")


def test_gci_celik_2008_cozulmus_ornek():
    """Celik vd. (2008) J. Fluids Eng. 130, 078001, Tablo 1, durum 1 (yeniden bağlanma uzunluğu):
    N = 18000/8000/4500 hücre, r21 = 1,5, r32 = 1,333, φ = 6,063 / 5,972 / 5,863.
    Makalenin sonuçları: p = 1,53, φ_ext = 6,1685, e_a = %1,5, e_ext = %1,7, GCI_ince = %2,2."""
    from feacheck.gci import gci3
    g = gci3([6.063, 5.972, 5.863], [1.0, 1.5, 1.5 * 1.333])
    assert g["status"] == "converging" and not g.get("non_asymptotic")
    assert abs(g["p"] - 1.53) < 0.01
    assert abs(g["extrapolated"] - 6.1685) < 0.001
    assert round(g["rel_change_pct"], 1) == 1.5
    assert round(g["ext_rel_error_pct"], 1) == 1.7
    assert round(g["gci_fine_pct"], 1) == 2.2


def test_metinlerde_turkce_sayi():
    from feacheck.report_viz import tr_text
    assert tr_text("boyut [1.25, 0.8333] mm") == "boyut (1,25; 0,833) mm"
    assert tr_text("konum (61.08, 1.875, 10) mm") == "konum (61,08; 1,875; 10) mm"     # ayırıcı ';', karışmaz
    assert tr_text("GCI %3.351, 178.4 → 179.5") == "GCI %3,351, 178,4 → 179,5"
    assert tr_text("elhesap.yaml › L_braket_R5, Roache 1998") == "elhesap.yaml › L_braket_R5, Roache 1998"


def test_oz_test_scripti_uretilir(tmp_path):
    """Öz test scripti ASCII, Python olarak ayrıştırılabilir, tüm vakaları ve geri almayı içerir."""
    import ast
    from feacheck.app import build_selftest
    full = build_selftest(home=tmp_path, pyexe="python")
    src = full.read_text(encoding="ascii")
    ast.parse(src)
    for case in ("kat_lineer", "kat_yuk_x5", "kat_ikinci_fixed", "kat_egri_yuze_fixed", "kat_mesnetsiz"):
        assert f"def {case}()" in src and f'"{case[4:]}"' in src
    assert "finally:" in src and "_undo()" in src          # her vakada model geri alınır
    assert src.count('R["ok"] = bool(main())') == 1          # şablonun tek seferlik çağrısı döngüyle değişti


def test_oz_test_degerlendirme(tmp_path):
    """SENTETİK katalog klasörü: gerçek L-braket koşusundan türetilen 6 vaka, beklenen davranışlar."""
    import copy
    import json as _json
    from pathlib import Path as _P
    from feacheck.selftest import run_catalog
    fx = _P(__file__).parent / "fixtures"
    base = _json.loads((fx / "lbraket_keskin_yuzbilgili.json").read_text(encoding="utf-8"))
    base["ok"] = True
    base["yield_lib_mpa"] = 250.0

    def put(cid, raw, change):
        raw = copy.deepcopy(raw)
        raw["catalog_case"] = {"id": cid, "change": change}
        (tmp_path / f"raw_{cid}.json").write_text(_json.dumps(raw), encoding="utf-8")

    put("temel", base, "yok")
    lin = copy.deepcopy(base); lin["element_order"] = "Linear"; put("lineer", lin, "Linear")
    x5 = copy.deepcopy(base)
    for lv in x5["levels"]:
        for k in ("max_vm",):
            if k in lv:
                lv[k] *= 5
        for k in ("max_outside_zone", "probe", "max_away_from_peak"):
            if (lv.get(k) or {}).get("value") is not None:
                lv[k]["value"] *= 5
    put("yuk_x5", x5, "x5")
    fx2 = copy.deepcopy(base)  # gerçek 17.11 koşusundaki gibi: ikinci Fixed yükün neredeyse tamamını alır
    fx2["levels"][-1]["reactions_by_support"] = [{"name": "Fixed Support", "r_n": [-0.65, 0.0, -0.63]},
                                                 {"name": "FEACHECK_KATALOG_Fixed2", "r_n": [1000.65, 0.0, 0.63]}]
    put("ikinci_fixed", fx2, "ikinci Fixed")
    cyl = copy.deepcopy(base)
    cyl["tree"].append({"type": "FixedSupport", "name": "FEACHECK_KATALOG_EgriFixed", "state": "Solved",
                        "suppressed": False, "faces": [{"id": 9, "c": [15, 15, 15], "area_mm2": 236.0,
                                                        "surface": "GeoSurfaceCylinder", "edge_radii_mm": [5.0]}]})
    put("egri_yuze_fixed", cyl, "eğri yüze Fixed")
    put("mesnetsiz", {"ok": False, "errors": ["'Static Structural' analizinde mesnet yok (Fixed Support vb.); model serbest."],
                      "warnings": [], "levels": []}, "mesnetler bastırıldı")
    out = run_catalog(tmp_path, open_browser=False)
    page = out.read_text(encoding="utf-8")
    assert "6 geçti, 0 kaldı" in page, page[page.find("<h1>"):page.find("</h1>")]
    assert (tmp_path / "rapor_lineer.html").exists()


def test_oz_test_vakalar_ayari_paylasmaz(tmp_path):
    """Temel vaka CFG['sizes_mm'] listesine ekleme yapsa bile sonraki vakaların ayarı değişmemeli."""
    from feacheck.app import build_selftest
    src = build_selftest(home=tmp_path, pyexe="python").read_text(encoding="ascii")
    i = src.index("def _kat_clone(o):")
    ns = {}
    exec(src[i:src.index("\n\n\n", i)], ns)
    cfg0 = {"sizes_mm": [4.0, 2.7], "x": {"y": [1]}}
    snap = ns["_kat_clone"](cfg0)
    cfg0["sizes_mm"].append(1.8); cfg0["x"]["y"].append(2)
    assert snap == {"sizes_mm": [4.0, 2.7], "x": {"y": [1]}}


def test_surtunmesiz_teget_tepki_dengeden_cikarilir():
    """K3 kıyası (24.11): taban simetri düzlemi kenar düğümleri yüzünden 418,9 N teğet tepki raporladı,
    denge %3,35 hatalı göründü. Normal izdüşümüyle düzeltilir."""
    from feacheck.analysis import frictionless_normal_reaction
    per = [{"name": "F1", "type": "FrictionlessSupport", "r_n": [-12500.0, 0.0, 0.0]},
           {"name": "F2", "type": "FrictionlessSupport", "r_n": [0.0, 0.44, 0.0]},
           {"name": "F3", "type": "FrictionlessSupport", "r_n": [-418.9, 0.0, 0.0]}]
    locs = {"F1": [{"normal": [1.0, 0, 0]}], "F2": [{"normal": [0, -1.0, 0]}], "F3": [{"normal": [0, 0, 1.0]}]}
    raw = {"bc_locations": locs}
    tot, tang = frictionless_normal_reaction(raw, {"reactions_by_support": per}, [-12918.9, 0.44, 0.0])
    assert tot == pytest.approx([-12500.0, 0.44, 0.0]) and tang == pytest.approx(418.9)
    # normal bilinmiyorsa dokunulmaz
    raw2 = {"bc_locations": {"F1": [{}], "F2": [{}], "F3": [{}]}}
    assert frictionless_normal_reaction(raw2, {"reactions_by_support": per}, [1, 2, 3]) == ([1, 2, 3], 0.0)
    # Fixed mesnetin tepkisi olduğu gibi kalır
    per2 = [{"name": "X", "type": "FixedSupport", "r_n": [5.0, 6.0, 7.0]}] + per[:1]
    tot2, _ = frictionless_normal_reaction(raw, {"reactions_by_support": per2}, [0, 0, 0])
    assert tot2 == pytest.approx([-12495.0, 6.0, 7.0])


def test_buyuk_deformasyon_narin_parcada_boyla_olculur():
    """K5 konsol (24.11): ∛V = 34 mm ile δ = 2 mm "%5'i aştı" sanılıyordu; boy 200 mm, oran %1."""
    from feacheck.analysis import span_mm
    raw = {"bc_locations": {"Fix": [{"c": [0, 5, 10]}], "F": [{"c": [200, 5, 10]}]}}
    assert span_mm(raw) == pytest.approx(200.0)
    assert span_mm({}) == 0.0


def test_sinir_sarti_tekilliginde_0455_kiyas_degil():
    from feacheck.report_viz import growth_gauge
    assert "bu tepe için kıyas değil" in growth_gauge(0.37, [0.36, 0.38, 0.37], True)
    assert "kıyas değil" not in growth_gauge(0.47, [0.47], False)


def test_izgara_en_yakin_tam_taramayla_ayni():
    """Izgara aramasi (hiz duzeltmesi) 'h icinde nokta var mi' sorusuna tam taramayla ayni cevabi verir."""
    import random
    from feacheck.mech_converge import TEMPLATE
    start = TEMPLATE.index("def min_dist(p, pts):")
    end = TEMPLATE.index("def length_scale(")
    ns = {}
    exec(TEMPLATE[start:end], ns)
    rnd = random.Random(1)
    pts = [(rnd.uniform(-50, 50), rnd.uniform(-50, 50), rnd.uniform(-5, 5)) for _ in range(700)]
    for h in (0.7, 3.0, 12.5):
        g = ns["grid_make"](pts, h)
        for _ in range(300):
            p = (rnd.uniform(-60, 60), rnd.uniform(-60, 60), rnd.uniform(-10, 10))
            exact = ns["min_dist"](p, pts)
            assert ns["grid_any"](g, h, p) == (exact <= h)


def test_dislama_yuz_acikligini_kullanir():
    # 20×30 kiriş ucu: √A = 24,5 mm ama yüzün en büyük boyutu (köşegen) 36 mm; eğilme sönüm boyu kesit derinliği mertebesi
    ex, rule = exclusion_distance({"F": [{"area_mm2": 600.0, "span_mm": 36.06}]}, 200.0, 3.0)
    assert ex == 36.06 and rule.startswith("yüz açıklığı")
    # açıklık yoksa (dairesel yüz, eski koşu) eski kural
    assert exclusion_distance({"F": [{"area_mm2": 600.0}]}, 200.0, 3.0)[0] == round(600 ** 0.5, 2)


def test_pivot_hatasi_bagsiz_govdeyi_soyler():
    from feacheck.analysis import pivot_hint
    out = {"findings": []}
    pivot_hint({"errors": ["Error: Solver pivot warnings or errors have been encountered"],
                "connections": {"bodies": 3, "contacts": [], "joints": []}}, out)
    assert "en az 2" in out["findings"][0]
    out = {"findings": []}
    pivot_hint({"errors": ["pivot"], "connections": {"bodies": 1}}, out)
    assert "altı" in out["findings"][0]
    out = {"findings": []}
    pivot_hint({"errors": ["başka hata"]}, out)
    assert out["findings"] == []


def _yakin_tepe_raw(oz):
    lv = []
    for size, n, vm, o in [(6.0, 5000, 232.0, oz[0]), (4.0, 16000, 232.6, oz[1]), (2.67, 52000, 232.8, oz[2])]:
        lv.append({"element_size_mm": size, "nodes": n, "elements": n // 4, "quality_min": 0.5, "quality_avg": 0.8,
                   "skewness_max": 0.5, "state": "Solved", "max_vm": vm, "max_def": 0.1,
                   "max_location": {"value": vm, "xyz_mm": [35, 0, 19], "dist_to_bc_mm": 1.0},
                   "max_outside_zone": {"value": o, "xyz_mm": [35, 0, 2], "dist_to_bc_mm": 18.0},
                   "reaction_n": [0.0, 0.0, 0.0]})
    return {"ok": True, "analysis": "Static", "levels": lv, "warnings": [], "errors": []}


def test_mesnet_bolgesindeki_tepe_bolge_disiyla_ayniysa_guven_dusmez():
    cfg = {"exclusion_mm": 15, "gci_tol_pct": 5, "yield_mpa": 250, "model_size_mm": 30.5}
    r = evaluate(_yakin_tepe_raw([231.9, 232.5, 232.75]), cfg)
    assert r["design_stress"]["source"] == "max_von_mises" and r["design_stress"]["confidence"] != "düşük"
    assert any("güven düşürülmedi" in f for f in r["findings"])
    r = evaluate(_yakin_tepe_raw([190.0, 191.0, 191.2]), cfg)   # tepe sınır şartıyla büyümüş
    assert r["design_stress"]["confidence"] == "düşük"


def test_kirpilmis_etki_bolgesi_raporda_soylenir():
    # 2:1 burulma (kör set 1, 05.12): Saint-Venant boyu 44,7 mm, L/4 = 37,5 mm ile kırpıldı; bölge dışı %+2,1
    cfg = {"exclusion_mm": 15, "gci_tol_pct": 5, "yield_mpa": 250, "model_size_mm": 30.5}
    raw = _yakin_tepe_raw([190.0, 191.0, 191.2])
    raw["exclusion_rule"] = "max(Lc/2, L/4)"   # mech_converge şablonunun yazdığı biçim
    raw["bc_locations"] = {"F": [{"area_mm2": 400.0, "span_mm": 25.0}]}
    r = evaluate(raw, cfg)
    f = [x for x in r["findings"] if "kırpıldı" in x]
    assert f and "25" in f[0] and "15" in f[0] and "%+2,1" in f[0]
    raw.pop("exclusion_rule")                                    # kırpılmadıysa uyarı yok
    assert not any("kırpıldı" in x for x in evaluate(raw, cfg)["findings"])


def test_bolge_genisletilince_degisim_raporlanir():
    # Elips burulma (kör set 3): bölge dışı 33,22 MPa sınırda okundu, tam çözüm 32,67 (%+1,7). Bölge 1,25 kat
    # genişletildiğinde okunan değer uç etkisi kalıntısını gösterir.
    cfg = {"exclusion_mm": 15, "gci_tol_pct": 5, "yield_mpa": 250, "model_size_mm": 30.5}
    raw = _yakin_tepe_raw([190.0, 191.0, 191.2])
    for lv, v in zip(raw["levels"], (188.0, 188.6, 188.8)):
        lv["max_outside_zone_125"] = {"value": v, "xyz_mm": [35, 0, 0], "dist_to_bc_mm": 19.0}
    r = evaluate(raw, cfg)
    oz = r["quantities"]["von_mises_outside_zone"]
    assert abs(oz["zone_125"]["diff_pct"] - (191.2 - 188.8) / 191.2 * 100) < 1e-3
    assert any("1,25 kat" in f and "188.8" in f for f in r["findings"])
    for lv in raw["levels"]:                                     # eski koşu: alan yok, çökmez
        lv.pop("max_outside_zone_125")
    assert "zone_125" not in evaluate(raw, cfg)["quantities"]["von_mises_outside_zone"]


def _bspline_raw(vals, faces=("GeoSurfacePlane", "GeoSurfaceBSpline", "GeoSurfacePlane")):
    lv = []
    for size, n, vm in zip((2.2141, 1.4753, 0.985), (15254, 33419, 116893), vals):   # gerçek Kt 7 koşusu
        lv.append({"element_size_mm": size, "nodes": n, "elements": n // 4, "quality_min": 0.5, "quality_avg": 0.8,
                   "skewness_max": 0.5, "state": "Solved", "max_vm": vm, "max_def": 0.1,
                   "max_location": {"value": vm, "xyz_mm": [10, 0, 1], "dist_to_bc_mm": 9.0},
                   "max_faces": [{"type": t, "radii_mm": [], "id": i} for i, t in enumerate(faces)],
                   "max_away_from_peak": {"value": 22.5, "xyz_mm": [60, 60, 1], "dist_to_bc_mm": 40.0},
                   "reaction_n": [0.0, 0.0, 0.0]})
    return {"ok": True, "analysis": "Static", "levels": lv, "warnings": [], "errors": []}


def test_bspline_yaricap_tekillik_sayilmaz():
    # KOR4 Inglis Kt 7 (25.12): elips yüzü GeoSurfaceBSpline; azalan hızla büyüyen tepe (113,5 → 127 → 133, tam
    # çözüm 140) "geometrik tekillik" sanılıp tepe dışı 22,5 MPa tasarım değeri verilmişti (%−84, emniyetsiz).
    cfg = {"exclusion_mm": 5, "gci_tol_pct": 5, "yield_mpa": 250, "model_size_mm": 100}
    r = evaluate(_bspline_raw([113.5, 127.0, 133.0]), cfg)
    assert r["singularity"]["kind"] == "çözülmemiş radyus"
    assert (r.get("design_stress") or {}).get("source") != "von_mises_away_from_peak"
    # Kt 11: salınımlı seri (155 → 146 → 172) da tekillik imzası değil
    assert evaluate(_bspline_raw([155.2, 146.4, 171.8]), cfg)["singularity"].get("kind") != "geometrik"
    # B-spline yüzde ama sürekli ve azalmayan büyüme: tekillik imzası, geometrik kalır
    assert evaluate(_bspline_raw([100.0, 114.0, 143.5]), cfg)["singularity"]["kind"] == "geometrik"
    # yalnız düzlemsel yüzler: eskisi gibi geometrik
    raw = _bspline_raw([113.5, 127.0, 133.0], faces=("GeoSurfacePlane", "GeoSurfacePlane"))
    assert evaluate(raw, cfg)["singularity"]["kind"] == "geometrik"


def test_kucuk_degisimde_dar_bant_orta_guven():
    from feacheck.analysis import _quantity
    lv = [{"x": v} for v in (200.318, 200.320, 200.319)]   # ince cidarlı silindir: mesh'ten bağımsız
    q = _quantity("x", "MPa", lv, 5.0, [3.0, 2.0, 1.33])
    assert q["verdict"].startswith("güvenilir") and q["confidence"] == "orta"
    lv = [{"x": v} for v in (100.0, 101.5, 100.6)]           # gürültü ama bant geniş
    q = _quantity("x", "MPa", lv, 5.0, [3.0, 2.0, 1.33])
    assert q["confidence"] == "düşük"


def test_gecmis_bozuk_satiri_atlar(tmp_path):
    st = Store(tmp_path / ".feacheck")
    st.dir.mkdir(parents=True)
    (st.dir / "log.jsonl").write_text('{"id": "a"}\n' + "\x00" * 40 + '\n{"id": "b"}\n', encoding="utf-8")
    assert [x["id"] for x in st.log()] == ["b", "a"]


def test_gci_cok_buyuk_mertebede_tasmaz():
    # Gerçek elips mil verisi (05.12): mesh incelmedi, düğüm 1199 → 4569 → 5923
    from feacheck.gci import rep_h
    h = [rep_h(n) for n in (5923, 4569, 1199)]
    g = gci3([0.06167472928374569, 0.06170206585364288, 0.06221188334835627], h)
    assert g["status"] == "converging" or g["status"] in ("oscillatory", "diverging")


def test_ozet_denge_atlanmissa_cokmez(capsys):
    from feacheck.cli import _print_summary
    _print_summary("abc", {"design_stress": None, "equilibrium": {"skipped": True, "note": "yalnız moment"}}, None)
    assert "atlandı" in capsys.readouterr().out


def test_ayni_duzlemde_bolunmus_mesnet_denge_bulgusu():
    # KOR4 kenar yükü (25.12): taban x = 0'da ikiye bölünmüş; ortak kenar tepkisi iki mesnette sayıldı (%1,79).
    from feacheck.analysis import coplanar_supports
    raw = {"bc_locations": {
        "A": [{"normal": [0, 0, -1], "c": [-50, 50, 0]}], "B": [{"normal": [0, 0, -1], "c": [50, 50, 0]}],
        "C": [{"normal": [0, 0, 1], "c": [0, 50, 100]}],            # karşı yüz: aynı düzlem değil
        "D": [{"normal": [0, 0, 1], "c": [0, 50, 0]}]}}             # ters normal, aynı düzlem
    last = {"reactions_by_support": [{"name": n} for n in "ABCD"]}
    assert coplanar_supports(raw, last) == [["A", "B", "D"]]
    raw2 = {"bc_locations": {"E": [{"normal": [0, 0, 1], "c": [0, 0, 5]}], "F": [{"normal": [0, 0, -1], "c": [0, 0, -5]}]}}
    assert coplanar_supports(raw2, {"reactions_by_support": [{"name": "E"}, {"name": "F"}]}) == []


def test_tepe_disi_orani_dusukse_tasarim_degeri_verilmez():
    # Ön kayıt 25.12-2, kural A. Yalnız düzlemsel yüzler → "geometrik"; tepe dışı 22,5 / tepe 133 = 0,17.
    cfg = {"exclusion_mm": 5, "gci_tol_pct": 5, "yield_mpa": 250, "model_size_mm": 100}
    raw = _bspline_raw([100.0, 114.0, 143.5], faces=("GeoSurfacePlane", "GeoSurfacePlane"))
    r = evaluate(raw, cfg)
    assert r["singularity"]["kind"] == "geometrik"
    assert not r.get("design_stress")
    assert r["indicative_stress"]["source"] == "von_mises_away_from_peak"
    assert any("Tepe dışı değer tepenin yalnız" in f for f in r["findings"])
    for lv in raw["levels"]:                       # oran 0,7: gerçek keskin köşe gibi, değer verilir
        lv["max_away_from_peak"]["value"] = 100.0
    assert evaluate(raw, cfg)["design_stress"]["source"] == "von_mises_away_from_peak"


def _rho_funcs():
    ns = {}
    for nm in ("_jacobi3", "_solve", "fit_rho"):
        ns[nm] = _template_func(nm)
    ns["fit_rho"].__globals__.update(ns)
    return ns["fit_rho"]


def test_egrilik_uydurma_silindir_elips_duzlem():
    import math
    fit = _rho_funcs()
    # R = 5 silindir, düğüm aralığı 0,5 mm (açı) ve 0,5 mm (eksen), tepe (5, 0, 0)
    pts = [(5 * math.cos(t), 5 * math.sin(t), z) for t in [i * 0.1 for i in range(-3, 4)] for z in (-0.5, 0, 0.5)]
    rho, rms = fit(pts, (5.0, 0.0, 0.0))
    assert abs(rho - 5.0) / 5.0 < 0.05 and rms < 0.01
    # Inglis Kt 7 elipsi (a = 10, b = 10/3, ρ = 1,111 mm), uç çevresi ~ ±1 mm yay, eğik eksenlerde
    a, b = 10.0, 10.0 / 3.0
    ts = [i * 0.03 for i in range(-5, 6)]
    pts = [(a * math.cos(t), b * math.sin(t), z) for t in ts for z in (0.0, 0.5, 1.0)]
    rho, _ = fit(pts, (a, 0.0, 0.5))
    assert abs(rho - b * b / a) / (b * b / a) < 0.2
    # düzlem: sonsuz yarıçap
    rho, rms = fit([(x, y, 0.0) for x in range(4) for y in range(4)], (0.0, 0.0, 0.0))
    assert rho > 1e6


def test_uydurulan_egrilik_radyus_sayilir():
    # Ön kayıt 25.12-2, kural B: sürekli büyüyen seri (tekillik imzası) olsa bile uydurulmuş ρ < 20·h ise radyus.
    cfg = {"exclusion_mm": 5, "gci_tol_pct": 5, "yield_mpa": 250, "model_size_mm": 100}
    raw = _bspline_raw([100.0, 114.0, 143.5])
    raw["levels"][-1]["max_faces"][1].update({"rho_fit_mm": 1.1, "rho_fit_rms": 0.004})
    r = evaluate(raw, cfg)
    assert r["singularity"]["kind"] == "çözülmemiş radyus" and r["singularity"]["radius_mm"] == 1.1
    raw["levels"][-1]["max_faces"][1].update({"rho_fit_mm": 50.0})       # neredeyse düz: kural tetiklenmez
    assert evaluate(raw, cfg)["singularity"]["kind"] == "geometrik"


def test_yerel_seri_global_bandin_ustundeyse_tercih_edilir():
    # KOR4 Inglis Kt 7 (25.12): global 113,5 → 127 → 133,1 "güvenilir" (GCI %3,2) ama tam çözüm 140;
    # yerel radyus serisi 140,1 → 139,3 → 142,2 → 140,0.
    cfg = {"exclusion_mm": 5, "gci_tol_pct": 5, "yield_mpa": 250, "model_size_mm": 100}
    raw = _bspline_raw([113.5, 127.0, 133.1])
    for lv, n in zip(raw["levels"], (15375, 33247, 116524)):
        lv["nodes"] = n
    sizes = [0.6213, 0.4142, 0.2761, 0.1841]
    raw["radius_series"] = {"radius_mm": 2.49, "sizes_mm": sizes, "levels": [
        {"element_size_mm": s, "max_vm": v, "nodes": 74000 + i, "state": "Solved", "on_target": True,
         "max_location": {"value": v, "xyz_mm": [10, 0, 1], "dist_to_bc_mm": 9.0}}
        for i, (s, v) in enumerate(zip(sizes, (140.1, 139.3, 142.2, 140.0)))]}
    r = evaluate(raw, cfg)
    assert r["quantities"]["max_von_mises"]["verdict"].startswith("güvenilir")
    assert r["design_stress"]["source"] == "radius_peak"
    assert abs(r["design_stress"]["fine_mesh_mpa"] - 140.0) < 0.01


def test_ortalamasiz_fark_bulgusu():
    # Ön kayıt 25.12-4: D > %5 ve tasarım değeri global tepeden → bulgu; karar değişmez.
    cfg = {"exclusion_mm": 5, "gci_tol_pct": 5, "yield_mpa": 250, "model_size_mm": 100}
    raw = _bspline_raw([113.5, 127.0, 133.1], faces=("GeoSurfacePlane",))
    for lv, n in zip(raw["levels"], (15375, 33247, 116524)):
        lv["nodes"] = n
    base = evaluate(copy.deepcopy(raw), cfg)
    for lv, d in zip(raw["levels"], (0.108, 0.147, 0.198)):
        lv["max_vm_unavg"] = lv["max_vm"] * (1 + d)
    r = evaluate(raw, cfg)
    assert r["unaveraged_diff_pct"][-1] == 19.8
    assert any("ortalamasız gerilme ortalamalıdan %19.8 yüksek ve fark mesh" in f for f in r["findings"])
    assert r["design_stress"] == base["design_stress"]


def test_ortalamasiz_fark_egilimi():
    cfg = {"exclusion_mm": 5, "gci_tol_pct": 5, "yield_mpa": 250, "model_size_mm": 100}
    raw = _bspline_raw([113.5, 127.0, 133.1], faces=("GeoSurfacePlane",))
    for lv, n in zip(raw["levels"], (15375, 33247, 116524)):
        lv["nodes"] = n
    for lv, d in zip(raw["levels"], (0.147, 0.181, 0.198)):     # şerit ds son üç seviye: artan
        lv["max_vm_unavg"] = lv["max_vm"] * (1 + d)
    t = evaluate(copy.deepcopy(raw), cfg)["unaveraged_trend"]
    assert t["label"] == "artan" and -0.45 < t["q_d"] < -0.25
    for lv in raw["levels"]:                                     # L köşe gibi sabit ~%52
        lv["max_vm_unavg"] = lv["max_vm"] * 1.52
    assert evaluate(raw, cfg)["unaveraged_trend"]["label"] == "kalıcı"


def _kademeli_raw(peaks, away, sizes=(5.0, 3.33, 2.0), nodes=(1682, 5678, 26286)):
    """Haftalık zorlama testi 26.12 (Python FEM taklidi): kademeli çekme çubuğu, 15° radyussuz geçiş, dar bölüm
    20×10×60 mm, 20 kN (F/A = 100 MPa). Köşe tepesi büyüyor; dışlama bölgeleri (37,4 mm) dar bölümü yutuyor ve
    tepe dışı okuma geniş bölüme kayıyor."""
    lv = []
    for size, n, vm in zip(sizes, nodes, peaks):
        lv.append({"element_size_mm": size, "nodes": n, "elements": n // 4, "quality_min": 0.5, "quality_avg": 0.8,
                   "skewness_max": 0.5, "state": "Solved", "max_vm": vm, "max_def": 0.1,
                   "max_location": {"value": vm, "xyz_mm": [60, 10, 5], "dist_to_bc_mm": 60.0},
                   "max_faces": [{"type": "GeoSurfacePlane", "radii_mm": [], "id": 1},
                                 {"type": "GeoSurfacePlane", "radii_mm": [], "id": 2}],
                   "max_away_from_peak": {"value": away, "xyz_mm": [100, 0, 5], "dist_to_bc_mm": 60.0},
                   "reaction_n": [-20000.0, 0.0, 0.0],
                   "reactions_by_support": [{"name": "Sabit", "r_n": [-20000.0, 0.0, 0.0], "type": "FixedSupport"}]})
    return {"ok": True, "analysis": "Static", "levels": lv, "warnings": [], "errors": [],
            "applied_force_n": [20000.0, 0.0, 0.0],
            "tree": [{"type": "Force", "name": "Kuvvet", "suppressed": False},
                     {"type": "FixedSupport", "name": "Sabit", "suppressed": False}],
            "bc_locations": {"Kuvvet": [{"area_mm2": 200.0, "normal": [1, 0, 0], "c": [0, 0, 5], "span_mm": 22.4}],
                             "Sabit": [{"area_mm2": 1200.0, "normal": [-1, 0, 0], "c": [160, 0, 5], "span_mm": 41.2}]}}


def test_tepe_disi_deger_yuk_yuzu_nominalinin_altindaysa_verilmez():
    # Zorlama 26.12 hata 1: "parçanın geri kalanı için 61,47 MPa kullan" (dar bölüm 100 MPa, %−38,5).
    cfg = {"exclusion_mm": 37.4, "gci_tol_pct": 5, "yield_mpa": 250, "model_size_mm": 160}
    r = evaluate(_kademeli_raw([124.7, 132.0, 142.0], 61.5), cfg)
    assert r["singularity"]["kind"] == "geometrik"
    assert not r.get("design_stress")
    assert any("100 MPa" in f and "taranmayan" in f for f in r["findings"])
    # dar bölüm uzunken okuma dar bölümde: 100,0 MPa, değer verilir
    assert evaluate(_kademeli_raw([124.7, 132.0, 142.0], 100.0), cfg)["design_stress"]["fine_mesh_mpa"] == 100.0


def test_sig_kosede_sabit_kucuk_us_tekillik_sayilir():
    # Zorlama 26.12 hata 2: 10° köşe (Williams q = 0,100), adım üsleri sabit ~0,1 → tekillik adı konmuyordu.
    import math
    cfg = {"exclusion_mm": 37.4, "gci_tol_pct": 5, "yield_mpa": 250, "model_size_mm": 160}
    sizes = (5.0, 3.33, 2.22, 1.48)
    nodes = (1682, 5678, 19200, 64800)
    peaks = [125.2 * (5.0 / s) ** 0.08 for s in sizes]   # q = 0,08 (≈ 8°), eşik 0,1 altında
    r = evaluate(_kademeli_raw(peaks, 100.0, sizes, nodes), cfg)
    assert r["singularity"]["kind"] == "geometrik", r["singularity"]
    assert any("GEOMETRİK TEKİLLİK" in f for f in r["findings"])
    # yakınsayan seri (adım üsleri azalıyor) tekillik sayılmaz
    conv = [150.0 - 20.0 * (s / 5.0) ** 2 for s in sizes]
    assert evaluate(_kademeli_raw(conv, 100.0, sizes, nodes), cfg)["singularity"].get("kind") != "geometrik"
