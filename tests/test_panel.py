"""Masaüstü paneli: koşu satırları ve sayfa üretimi."""
import json
import shutil
from pathlib import Path

from feacheck.panel import collect, row, write_panel
from feacheck.store import Store

FIX = Path(__file__).parent / "fixtures"


def _res(model="K3|x", v=174.1, gci=2.85):
    return {"model": model, "timestamp": "2026-11-25T14:07:19", "analysis": "Static",
            "design_stress": {"value_mpa": v, "fine_mesh_mpa": 169.2, "gci_pct": gci, "safety_factor": 1.44,
                              "source": "von_mises_max", "verdict": "güvenilir"},
            "quantities": {"von_mises_max": {"lsr": {"U_pct": 1.01, "reliable": True}},
                           "max_deformation": {"values": [0.04, 0.0406]}},
            "hand_calc": {"diff_pct": 0.97, "ok": True}, "levels": [{"nodes": 5000}, {"nodes": 116265}],
            "settings": {"yield_mpa": 250}, "duration_s": 34.0, "warnings": ["a"], "errors": []}


def test_satir_alanlari():
    r = row("abc", _res())
    assert r["model"] == "K3" and r["state"] == "ok" and r["design"] == 174.1
    assert r["lsr"] == 1.01 and r["nodes"] == 116265 and r["levels"] == 2 and r["deform"] == 0.0406
    assert r["report"] == ".feacheck/runs/abc/report.html"


def test_panel_yazilir_ve_veri_gomulur(tmp_path):
    st = Store(tmp_path)
    for rid, v in (("a1", 174.1), ("b2", 175.0)):
        d = st.dir / "runs" / rid
        d.mkdir(parents=True)
        (d / "result.json").write_text(json.dumps(_res(v=v), ensure_ascii=False), encoding="utf-8")
    (st.dir / "runs" / "bozuk").mkdir()
    (st.dir / "runs" / "bozuk" / "result.json").write_text("{", encoding="utf-8")
    assert [r["id"] for r in collect(st)] and len(collect(st)) == 2
    html = write_panel(st).read_text(encoding="utf-8")
    assert "feacheck paneli" in html and '"design": 175.0' in html and "</script>" in html
    assert "%(" not in html  # renk şablonu tamamen dolduruldu


def test_bos_depo(tmp_path):
    assert collect(Store(tmp_path)) == []
    assert "feacheck paneli" in write_panel(Store(tmp_path)).read_text(encoding="utf-8")


def test_kiyas_batch_surucu_ve_sonuc(tmp_path, monkeypatch):
    """Toplu koşu: sürücü betiği ASCII ve derlenir; günlükteki ok=True başarı sayılır; STEP yoksa atlanır."""
    import ast
    import subprocess

    from feacheck import kiyas as K
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "K1_Lame.step").write_text("x", encoding="ascii")
    exe = tmp_path / "AnsysWBU.exe"
    exe.write_text("", encoding="ascii")
    monkeypatch.setattr(K, "build_kiyas", lambda home, button: tmp_path / "feacheck_kiyas.py")

    def fake_run(cmd, timeout, capture_output):
        drv = Path(cmd[-1])
        src = drv.read_text(encoding="ascii")
        ast.parse(src)
        assert "-b" in cmd and "K1_Lame.step" in src
        (tmp_path / "batch" / "K1_Lame.log").write_text("hazir: [K1]\nok=True\nhatalar=[]", encoding="utf-8")
    monkeypatch.setattr(subprocess, "run", fake_run)
    out = K.batch(tmp_path, ["K1_Lame", "K2_NAFEMS_LE1"], exe=exe)
    assert out[0]["ok"] and not out[1]["ok"] and "STEP yok" in out[1]["log"]


def test_oztest_batch_surucusu_derlenir(tmp_path, monkeypatch):
    import ast
    import subprocess

    from feacheck import kiyas as K
    (tmp_path / "parts").mkdir()
    exe = tmp_path / "AnsysWBU.exe"
    exe.write_text("", encoding="ascii")
    monkeypatch.setattr(K, "build_kiyas", lambda home, button: tmp_path / "feacheck_kiyas.py")
    seen = {}

    def fake_run(cmd, timeout, capture_output):
        src = Path(cmd[-1]).read_text(encoding="ascii")
        ast.parse(src)
        seen["src"] = src
        (tmp_path / "batch" / "oztest_K3_delikli_levha.log").write_text("ok=True\nlineer: tamam", encoding="utf-8")
    monkeypatch.setattr(subprocess, "run", fake_run)
    out = K.batch_oztest(tmp_path, ["K3_delikli_levha"], exe=exe)
    assert out[0]["ok"] and "FEACHECK_SADECE_KURULUM = True" in seen["src"]
    assert seen["src"].index("FEACHECK_SADECE_KURULUM") < seen["src"].index("feacheck_oztest.py")
