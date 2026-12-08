"""Teknik rapor biçiminde şekiller (LinkedIn ve sunum için): beyaz zemin, serif yazı, çerçeveli eksen,
siyah-gri işaretler, altta numaralı şekil yazısı. Değerler gerçek Ansys koşularından.

Kullanım: python examples/rapor_sekilleri.py  → docs/gorseller/sekil1_tekillik.png, sekil2_kor_dogrulama.png
"""
import os
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, os.path.dirname(__file__))
from linkedin_kor_grafik import veriler  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "docs" / "gorseller"
plt.rcParams.update({
    "font.family": "DejaVu Serif", "font.size": 14, "axes.edgecolor": "black", "axes.linewidth": 0.8,
    "axes.labelcolor": "black", "xtick.color": "black", "ytick.color": "black", "xtick.direction": "in",
    "ytick.direction": "in", "xtick.top": True, "ytick.right": True, "figure.facecolor": "white",
    "axes.facecolor": "white", "legend.frameon": True, "legend.edgecolor": "black", "legend.fancybox": False,
    "legend.framealpha": 1.0, "mathtext.fontset": "dejavuserif",
})


def _tr(v, d=1):
    return f"{v:.{d}f}".replace(".", ",")


def _yazi(fig, no, metin, y=0.13):
    import textwrap
    govde = textwrap.fill(f"Şekil {no}. " + " ".join(metin.split()), width=100)
    fig.text(0.08, y, govde, fontsize=13, va="top", linespacing=1.45)


def sekil1():
    keskin_h, keskin = [4.35, 2.90, 1.93], [137.2, 159.0, 195.6]
    r5_h, r5 = [1.25, 0.833, 0.556, 0.37], [181.9, 179.8, 182.0, 183.6]
    fig = plt.figure(figsize=(12, 9), dpi=100)
    ax = fig.add_axes([0.10, 0.22, 0.85, 0.72])
    ax.plot(keskin_h, keskin, color="black", lw=1.2, ls="--", marker="o", ms=8, mfc="white", mew=1.4,
            label="Keskin iç köşe (global inceltme)")
    ax.plot(r5_h, r5, color="black", lw=1.2, marker="s", ms=7, label="R5 radyus (yerel inceltme)")
    ax.axhspan(168, 201, color="0.88", zorder=0, label="El hesabı aralığı, R5 (168–201 MPa)")
    ax.set_xscale("log")
    ax.invert_xaxis()
    tic = [4.35, 2.9, 1.93, 1.25, 0.83, 0.56, 0.37]
    ax.set_xticks(tic)
    ax.set_xticklabels([_tr(x, 2).rstrip("0").rstrip(",") for x in tic])
    ax.minorticks_off()
    ax.set_xlabel("Tepedeki eleman boyu, $h$ [mm]")
    ax.set_ylabel("En büyük von Mises gerilmesi [MPa]")
    ax.set_ylim(120, 210)
    ax.grid(color="0.85", lw=0.6)
    ax.annotate(f"{_tr(keskin[-1])} MPa, artıyor\n($q$ = 0,497; kuram 0,455)", (1.93, 195.6), xytext=(1.6, 150),
                fontsize=12.5, arrowprops={"arrowstyle": "-", "lw": 0.8, "color": "black"})
    ax.annotate(f"{_tr(r5[-1])} MPa, yakınsadı\n(GCI %8)", (0.37, 183.6), xytext=(0.62, 135),
                fontsize=12.5, arrowprops={"arrowstyle": "-", "lw": 0.8, "color": "black"})
    ax.legend(loc="upper left", fontsize=12.5)
    _yazi(fig, 1, "L-braket, 1000 N. Mesh inceldikçe keskin köşedeki tepe sınırsız büyür (geometrik tekillik,\n"
                  "Williams 1952); 5 mm radyustaki tepe sabit bir değere yakınsar ve el hesabı aralığında kalır.\n"
                  "feacheck bu iki durumu büyüme üssünden ayırt eder. Ansys Mechanical 2024 R1.")
    fig.savefig(OUT / "sekil1_tekillik.png")
    plt.close(fig)


def sekil2():
    runs = os.path.join(os.path.expanduser("~"), "feacheck", ".feacheck", "runs")
    rows = sorted(veriler(runs), key=lambda x: x[1])
    n = len(rows)
    fig = plt.figure(figsize=(12, 13), dpi=100)
    ax = fig.add_axes([0.31, 0.15, 0.64, 0.82])
    y = list(range(n))
    for i, (_, ham, arac, _) in enumerate(rows):
        ax.plot([ham, arac], [i, i], color="0.75", lw=0.8, zorder=1)
    ax.scatter([r[1] for r in rows], y, s=55, facecolor="white", edgecolor="black", lw=1.2, zorder=3,
               label="Ham en büyük gerilme")
    ax.scatter([r[2] for r in rows], y, s=45, color="black", zorder=4, label="feacheck değeri")
    for i, r in enumerate(rows):
        if r[3]:
            ax.text(max(r[1], r[2]) + 1.5, i, "*", va="center", fontsize=15)
    ax.axvline(0, color="black", lw=0.8)
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in rows], fontsize=12.5)
    ax.set_ylim(-0.8, n - 0.2)
    ax.set_xlim(-5, max(r[1] for r in rows) + 8)
    ax.set_xlabel("Tam çözüme göre hata [%]")
    ax.grid(axis="x", color="0.85", lw=0.6)
    ax.legend(loc="lower right", fontsize=12.5)
    icinde = sum(1 for r in rows if abs(r[2]) <= 1.0)
    enkotu = max(abs(r[2]) for r in rows)
    _yazi(fig, 2, f"{n} kör doğrulama vakası (analitik tam çözüm: Lamé, Saint-Venant, Golovin). Vakalar kural\n"
                  f"ayarlandıktan sonra, sonuçlara bakılmadan tanımlandı. Ham tepe %{max(r[1] for r in rows):.0f}'e "
                  f"kadar sapıyor; feacheck değeri {n} vakanın {icinde}'inde\n"
                  f"%1 içinde, en büyük sapma %{_tr(enkotu)}. * Araç tepeye \"düşük güven\" dedi ve mesnet etki "
                  "bölgesi dışındaki değeri verdi.", y=0.085)
    fig.savefig(OUT / "sekil2_kor_dogrulama.png")
    plt.close(fig)
    return n, icinde, enkotu


if __name__ == "__main__":
    sekil1()
    print(sekil2())
