"""Kıyas (benchmark) parçaları: yayınlanmış ya da kapalı form çözümü olan beş model.

Ölçüler, sınır şartları ve referans değerler feacheck/kiyas.py içinde; burada yalnız geometri üretilir.
Kullanım:  python examples/make_kiyas.py [--out KLASOR]
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from feacheck import kiyas as K  # noqa: E402


def _quarter_ring(ri, ro, t):
    import cadquery as cq
    return (cq.Workplane("XY").moveTo(ri, 0).lineTo(ro, 0)
            .threePointArc((ro / math.sqrt(2), ro / math.sqrt(2)), (0, ro)).lineTo(0, ri)
            .threePointArc((ri / math.sqrt(2), ri / math.sqrt(2)), (ri, 0)).close().extrude(t))


def lame():
    p = K.KIYASLAR["K1_Lame"]["olcu"]
    return _quarter_ring(p["ri"], p["ro"], p["L"])


def nafems_le1():
    import cadquery as cq
    p = K.KIYASLAR["K2_NAFEMS_LE1"]["olcu"]

    def ell(a, b, n=60):  # çeyrek elips noktaları, (a,0) → (0,b)
        return [(a * math.cos(t), b * math.sin(t)) for t in (i * math.pi / 2 / n for i in range(n + 1))]
    outer, inner = ell(p["ao"], p["bo"]), ell(p["ai"], p["bi"])
    w = (cq.Workplane("XY").moveTo(p["ai"], 0).lineTo(p["ao"], 0).spline(outer[1:], includeCurrent=True)
         .lineTo(0, p["bi"]).spline(list(reversed(inner))[1:], includeCurrent=True).close())
    return w.extrude(p["t"])


def delikli_levha():
    import cadquery as cq
    p = K.KIYASLAR["K3_delikli_levha"]["olcu"]
    box = cq.Workplane("XY").box(p["L"] / 2, p["W"] / 2, p["t"] / 2, centered=False)
    return box.cut(cq.Workplane("XY").circle(p["d"] / 2).extrude(p["t"]))


def kademeli_mil():
    import cadquery as cq
    p = K.KIYASLAR["K4_kademeli_mil"]["olcu"]
    D, d, r, L1, L2 = p["D"], p["d"], p["r"], p["L1"], p["L2"]
    c = r / math.sqrt(2)  # iç köşe radyusu profilde: merkez (d/2 + r, L1 + r)
    prof = (cq.Workplane("XZ").moveTo(0, 0).lineTo(D / 2, 0).lineTo(D / 2, L1).lineTo(d / 2 + r, L1)
            .threePointArc((d / 2 + r - c, L1 + r - c), (d / 2, L1 + r))
            .lineTo(d / 2, L1 + L2).lineTo(0, L1 + L2).close())
    mil = prof.revolve(360, (0, 0, 0), (0, 1, 0))
    kutu = cq.Workplane("XY").box(D, D, L1 + L2 + 2, centered=False).translate((0, 0, -1))
    return mil.intersect(kutu)


def konsol():
    import cadquery as cq
    p = K.KIYASLAR["K5_konsol"]["olcu"]
    return cq.Workplane("XY").box(p["L"], p["b"], p["h"], centered=False)


def lame_kure():
    import cadquery as cq
    p = K.KIYASLAR["K6_Lame_kure"]["olcu"]
    ri, ro = p["ri"], p["ro"]
    return (cq.Workplane("XY").sphere(ro).cut(cq.Workplane("XY").sphere(ri))
            .intersect(cq.Workplane("XY").box(ro, ro, ro, centered=False)))


def burulma():
    import cadquery as cq
    p = K.KIYASLAR["K7_burulma"]["olcu"]
    return cq.Workplane("XY").circle(p["d"] / 2).extrude(p["L"])


URETICI = {"K1_Lame": lame, "K2_NAFEMS_LE1": nafems_le1, "K3_delikli_levha": delikli_levha,
           "K4_kademeli_mil": kademeli_mil, "K5_konsol": konsol, "K6_Lame_kure": lame_kure,
           "K7_burulma": burulma}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=Path.home() / "feacheck" / "parts")
    a = ap.parse_args(argv)
    import cadquery as cq
    a.out.mkdir(parents=True, exist_ok=True)
    for ad, f in URETICI.items():
        s = f()
        p = a.out / f"{ad}.step"
        cq.exporters.export(s, str(p))
        print(f"{p}  V = {s.val().Volume():.1f} mm3, yuz = {len(s.val().Faces())}")


if __name__ == "__main__":
    main()
