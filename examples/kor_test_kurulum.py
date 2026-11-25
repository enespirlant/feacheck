"""Kör test kurulumu: bir STEP parçası için tipik bir sınır şartı seti önerir (cadquery gerekir).

Kural (gerçek kullanımı bilmeden, tekrarlanabilir bir 'mühendis ilk denemesi'):
  - Ankastre: en büyük düz yüz (genellikle montaj tabanı).
  - Yük: merkezi ankastre yüzün merkezinden en uzak olan, alanı ankastre yüzün en az %2'si kadar olan düz yüz.
    Kuvvet ankastre yüz normaline dik (eğilme üretir) ve yük yüzü düzlemi içinde olmayan bir global eksen
    boyunca; büyüklük 1000 N. Doğrusal analizde büyüklük doğrulama sonucunu değiştirmez.
Çıktı kiyas.SINIR_SARTLARI biçimindedir: (tip, merkez, alan, değer, yön).

Kullanım:  python examples/kor_test_kurulum.py PARCA.step [...]
"""
from __future__ import annotations

import math
import sys


def kurulum(path: str, force: float = 1000.0):
    import cadquery as cq
    s = cq.importers.importStep(path)
    planes = []
    for f in s.faces().vals():
        if f.geomType() != "PLANE":
            continue
        c, n = f.Center(), f.normalAt()
        planes.append(((c.x, c.y, c.z), f.Area(), (n.x, n.y, n.z)))
    if len(planes) < 2:
        raise ValueError("en az iki düz yüz gerekli")
    fix = max(planes, key=lambda p: p[1])
    cands = [p for p in planes if p is not fix and p[1] >= 0.02 * fix[1]]
    if not cands:
        cands = [p for p in planes if p is not fix]
    load = max(cands, key=lambda p: math.dist(p[0], fix[0]))
    nf, nl = fix[2], load[2]
    # yön: ankastre normaline dik, yük yüzünün normaline de olabildiğince dik (yüzeye teğet çekiş değil, enine kesme)
    axes = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}
    score = {k: abs(sum(a * b for a, b in zip(v, nf))) for k, v in axes.items()}
    ax = min(score, key=score.get)
    r = lambda v: tuple(round(x, 3) for x in v)  # noqa: E731
    return [("Fixed", r(fix[0]), round(fix[1], 1), None, None),
            ("Force", r(load[0]), round(load[1], 1), -force, ax)]


if __name__ == "__main__":
    for p in sys.argv[1:]:
        try:
            print(p, kurulum(p))
        except Exception as e:  # noqa: BLE001
            print(p, "HATA", e)
