"""En küçük kareler belirsizlik tahmini (Eça & Hoekstra 2014), dört ve daha fazla mesh seviyesi için.

Kaynak: L. Eça, M. Hoekstra, "A procedure for the estimation of the numerical uncertainty of CFD calculations based
on grid refinement studies", J. Comput. Phys. 262 (2014) 104–130; Ek A (yöntem özeti) ve Ek B (en küçük kareler
çözümleri). ITTC 7.5-03-01-01 (2021) §3.2 aynı yöntemi özetler.

GCI (Celik 2008) yalnız son üç seviyeyi kullanır ve verideki saçılmayı ölçmez. Bu yöntem tüm seviyelere
φ_i = φ0 + δ(h_i) eğrisini en küçük kareler anlamında uydurur; uydurmanın standart sapması σ saçılmanın ölçüsüdür:
  - δ_RE = α·h^p (p serbest), δ1 = α·h, δ2 = α·h², δ12 = α1·h + α2·h²; her biri ağırlıksız ve ağırlıklı
    (w_i ∝ 1/h_i: ince mesh daha değerli) çözülür.
  - 0,5 ≤ p ≤ 2 ise ε = δ_RE; p > 2 ise δ1/δ2; p < 0,5 ya da p bulunamazsa δ1/δ2/δ12 arasından en küçük σ seçilir.
  - Veri aralığı Δφ = (φmax − φmin)/(n − 1). Fs = 1,25 yalnız 0,5 ≤ p < 2,1 ve σ < Δφ ise; değilse 3.
  - σ < Δφ: U = Fs·|ε| + σ + |φ_i − φ_fit|;  σ ≥ Δφ: U = 3(σ/Δφ)·(|ε| + σ + |φ_i − φ_fit|).
Düzgün (monoton, beklenen mertebede, saçılmasız) veride yöntem GCI'ye indirgenir; bu yüzden ikisinin farklı
çıkması bilgi taşır: genellikle seviyeler arası saçılmanın GCI'de görünmediğini gösterir.

Not: Ek B'de ağırlıksız çözüm "w_i = 1" yazılır ama normal denklemlerin sol üst terimi 1'dir (Σw = 1 varsayımı).
En küçük kareler çözümü ağırlıkların ölçeğinden bağımsız olduğu için burada ağırlıklar Σw = 1'e normalize edilir;
σ'daki nw_i = n·w_i tanımı (ağırlıksızda 1) makaledeki gibidir.
"""
from __future__ import annotations

import math

P_MIN, P_MAX = 0.5, 2.0        # kabul edilen mertebe aralığı (ikinci mertebe yöntem için, Ek A)
P_FS = 2.1                     # Fs = 1,25 için üst sınır (makale: "değişim için tolerans", dipnot 4)


def _solve(A: list[list[float]], b: list[float]) -> list[float] | None:
    """Küçük doğrusal sistem, kısmi pivotlu Gauss eleme. Tekilse None."""
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[piv][c]) < 1e-300:
            return None
        M[c], M[piv] = M[piv], M[c]
        for r in range(n):
            if r != c:
                f = M[r][c] / M[c][c]
                for k in range(c, n + 1):
                    M[r][k] -= f * M[c][k]
    return [M[i][n] / M[i][i] for i in range(n)]


def _linfit(h, phi, w, exps):
    """φ = φ0 + Σ a_k h^e_k ağırlıklı en küçük kareler. Dönüş: (katsayılar [φ0, a...], artık kareler toplamı)."""
    basis = [[1.0] + [hi ** e for e in exps] for hi in h]
    m = len(exps) + 1
    A = [[sum(w[i] * basis[i][r] * basis[i][c] for i in range(len(h))) for c in range(m)] for r in range(m)]
    b = [sum(w[i] * basis[i][r] * phi[i] for i in range(len(h))) for r in range(m)]
    x = _solve(A, b)
    if x is None:
        return None
    return x


def _sigma(h, phi, nw, coef, exps, k):
    n = len(h)
    if n - k <= 0:
        return None
    s = 0.0
    for i in range(n):
        f = coef[0] + sum(a * h[i] ** e for a, e in zip(coef[1:], exps))
        s += nw[i] * (phi[i] - f) ** 2
    return math.sqrt(s / (n - k))


def _fit_re(h, phi, w):
    """φ0 + α h^p: p için tek boyutlu arama (her p'de φ0, α doğrusal). Artık en küçük olan p."""
    def ssr(p):
        c = _linfit(h, phi, w, [p])
        if c is None:
            return math.inf, None
        r = sum(w[i] * (phi[i] - c[0] - c[1] * h[i] ** p) ** 2 for i in range(len(h)))
        return r, c

    # kaba tarama (p = 0 civarı tekil: h^p sabit terimle aynı olur), sonra altın oran ile inceltme
    grid = [x / 100.0 for x in range(-1000, 1001) if abs(x) >= 2]
    best = min(grid, key=lambda p: ssr(p)[0])
    step = 0.01
    lo, hi = best - step, best + step
    g = (math.sqrt(5) - 1) / 2
    a, b = lo, hi
    c1, c2 = b - g * (b - a), a + g * (b - a)
    for _ in range(60):
        if ssr(c1)[0] < ssr(c2)[0]:
            b = c2
        else:
            a = c1
        c1, c2 = b - g * (b - a), a + g * (b - a)
    p = (a + b) / 2
    if abs(p) < 0.02:
        p = best
    r, c = ssr(p)
    if c is None:
        return None
    return {"p": p, "phi0": c[0], "coef": [c[0], c[1]], "exps": [p]}


def _weights(h, weighted):
    n = len(h)
    if weighted:
        inv = [1.0 / x for x in h]
        s = sum(inv)
        w = [x / s for x in inv]
    else:
        w = [1.0 / n] * n
    nw = [n * x for x in w]
    return w, nw


def estimate(h: list[float], phi: list[float], i: int | None = None) -> dict | None:
    """h: tipik eleman boyları, phi: değerler (sıra önemsiz). i: belirsizliği istenen seviye (varsayılan en ince).

    Dönüş: {"U", "U_pct", "eps", "phi0", "p", "sigma", "delta_phi", "fs", "fit", "weighted", "reliable", ...};
    dörtten az seviye ya da sıfır aralıkta None."""
    if len(h) != len(phi) or len(h) < 4:
        return None
    if min(h) <= 0:
        raise ValueError("h > 0 olmalı")
    n = len(h)
    if i is None:
        i = min(range(n), key=lambda k: h[k])
    dphi = (max(phi) - min(phi)) / (n - 1)
    cands = []
    p_seen = None
    re_ok = []
    for weighted in (False, True):
        w, nw = _weights(h, weighted)
        f = _fit_re(h, phi, w)
        if f is not None:
            f.update({"kind": "RE", "weighted": weighted, "sigma": _sigma(h, phi, nw, f["coef"], f["exps"], 3)})
            cands.append(f)
            if f["p"] > 0:
                re_ok.append(f)
    # Ek A, adım 1: p'si 0,5–2 arasında olan RE uydurmaları; ikisi de uygunsa σ küçük olan
    in_range = [f for f in re_ok if P_MIN <= f["p"] <= P_MAX and f["sigma"] is not None]
    if in_range:
        chosen = min(in_range, key=lambda f: f["sigma"])
        p_obs = chosen["p"]
        family = "RE"
    else:
        # p (pozitif olanlardan σ'sı küçük olan) aralık dışında ya da hiç pozitif p yok (anormal veri)
        p_obs = min(re_ok, key=lambda f: f["sigma"])["p"] if re_ok else None
        kinds = [("1", [1.0], 2), ("2", [2.0], 2)]
        if p_obs is None or p_obs < P_MIN:
            kinds.append(("12", [1.0, 2.0], 3))
        alt = []
        for weighted in (False, True):
            w, nw = _weights(h, weighted)
            for kind, exps, k in kinds:
                c = _linfit(h, phi, w, exps)
                if c is None:
                    continue
                s = _sigma(h, phi, nw, c, exps, k)
                if s is not None:
                    alt.append({"kind": kind, "weighted": weighted, "coef": c, "exps": exps, "sigma": s,
                                "phi0": c[0], "p": None})
        if not alt:
            return None
        chosen = min(alt, key=lambda f: f["sigma"])
        family = "fixed"
    p_seen = p_obs
    coef, exps = chosen["coef"], chosen["exps"]
    fit_i = coef[0] + sum(a * h[i] ** e for a, e in zip(coef[1:], exps))
    eps = fit_i - coef[0]                       # δ(h_i): uydurulan eğrinin bu seviyedeki hatası
    sigma = chosen["sigma"]
    dev = abs(phi[i] - fit_i)
    reliable = p_seen is not None and P_MIN <= p_seen < P_FS and dphi > 0 and sigma < dphi
    fs = 1.25 if reliable else 3.0
    if dphi > 0 and sigma < dphi:
        U = fs * abs(eps) + sigma + dev
        branch = "σ < Δφ"
    elif dphi > 0:
        U = 3.0 * sigma / dphi * (abs(eps) + sigma + dev)
        branch = "σ ≥ Δφ"
    else:
        U = 0.0
        branch = "tüm değerler eşit"
    ref = abs(phi[i]) if phi[i] else 1e-30
    return {"U": U, "U_pct": 100.0 * U / ref, "eps": eps, "phi0": coef[0], "p": p_seen, "fit": chosen["kind"],
            "fit_family": family, "weighted": chosen["weighted"], "sigma": sigma, "delta_phi": dphi, "fs": fs,
            "phi_fit": fit_i, "phi_i": phi[i], "reliable": reliable, "branch": branch, "n": n}
