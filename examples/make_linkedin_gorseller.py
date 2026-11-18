"""LinkedIn / sunum görselleri: yalnız gerçek Ansys koşularından (15–17.11.2026) alınan değerler.

Kullanım:  python examples/make_linkedin_gorseller.py   → docs/gorseller/*.png (1200×1200)
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "docs" / "gorseller"
BLUE, ORANGE = "#2a78d6", "#eb6834"
INK, INK2, GRID, BG = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 15, "axes.edgecolor": GRID,
                     "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": BG,
                     "axes.facecolor": BG})


def _tr(v, d=1):
    return f"{v:.{d}f}".replace(".", ",")


def _baslik(fig, ust, alt):
    fig.text(0.07, 0.94, ust, fontsize=27, fontweight="bold", color=INK, va="top")
    fig.text(0.07, 0.875, alt, fontsize=16, color=INK2, va="top", linespacing=1.4)


def _imza(fig):
    fig.text(0.07, 0.035, "feacheck · Ansys Mechanical 2024 R1 · github.com/enespirlant/feacheck",
             fontsize=12, color=INK2)


def tekillik():
    keskin_h, keskin = [4.35, 2.90, 1.93], [137.2, 159.0, 195.6]
    r5_h, r5 = [1.25, 0.833, 0.556, 0.37], [181.9, 179.8, 182.0, 183.6]
    fig = plt.figure(figsize=(12, 12), dpi=100)
    _baslik(fig, "Sahte tepe mi, gerçek gerilme mi?",
            "Aynı L-braket, aynı 1000 N yük. Mesh inceldikçe keskin köşedeki tepe\n"
            "durmadan artıyor (tekillik); 5 mm radyustaki tepe sabitleniyor (gerçek).")
    ax = fig.add_axes([0.11, 0.14, 0.82, 0.62])
    ax.plot(keskin_h, keskin, color=ORANGE, lw=2.5, marker="o", ms=10, mec=BG, mew=2, zorder=3)
    ax.plot(r5_h, r5, color=BLUE, lw=2.5, marker="o", ms=10, mec=BG, mew=2, zorder=3)
    ax.set_xscale("log")
    ax.invert_xaxis()
    ax.set_xticks([4.35, 2.9, 1.93, 1.25, 0.83, 0.56, 0.37])
    ax.set_xticklabels([_tr(x, 2).rstrip("0").rstrip(",") for x in [4.35, 2.9, 1.93, 1.25, 0.83, 0.56, 0.37]])
    ax.minorticks_off()
    ax.set_xlabel("tepedeki eleman boyu h [mm]  (sağa doğru incelir)")
    ax.set_ylabel("maks. von Mises [MPa]")
    ax.set_ylim(120, 210)
    ax.grid(axis="y", color=GRID, lw=1)
    ax.text(1.93, 199.5, f"keskin köşe: {_tr(keskin[-1])} MPa ve artıyor\n"
            "büyüme üssü q = 0,497 (teori, Williams 1952: 0,455)",
            color=INK, fontsize=14, ha="left", va="bottom")
    ax.text(0.37, 187, f"R5 radyus: {_tr(r5[-1])} MPa\nGCI %8, el hesabı 168–201 MPa içinde",
            color=INK, fontsize=14, ha="right", va="bottom")
    ax.plot([], [], color=ORANGE, lw=2.5, marker="o", label="keskin iç köşe (global mesh)")
    ax.plot([], [], color=BLUE, lw=2.5, marker="o", label="R5 radyus (yalnız radyus yüzü sıklaştırıldı)")
    ax.legend(loc="lower left", frameon=False, fontsize=14)
    _imza(fig)
    fig.savefig(OUT / "1_tekillik.png", facecolor=BG)
    plt.close(fig)


def el_hesabi():
    rows = [("R5", 183.6, 186.1, True), ("R2", 260.6, 255.7, True), ("R1", 365.6, 349.9, False)]
    fig = plt.figure(figsize=(12, 12), dpi=100)
    _baslik(fig, "FEA, bağımsız el hesabıyla tutarlı",
            "L-braket iç köşe radyusu küçüldükçe gerilme artıyor. feacheck'in yakınsamış\n"
            "değeri Winkler eğri kiriş el hesabından %2'den az sapıyor.")
    ax = fig.add_axes([0.11, 0.14, 0.82, 0.62])
    for i, (ad, fea, el, ok) in enumerate(rows):
        ax.plot([i - 0.09, i + 0.09], [el, fea], color=INK2, lw=1.2, zorder=1)
        ax.scatter(i - 0.09, el, s=190, color=ORANGE, zorder=3)
        ax.scatter(i + 0.09, fea, s=190, color=BLUE if ok else BG, edgecolor=BLUE, linewidth=2.5, zorder=4)
        fark = 100 * (fea - el) / el
        ax.text(i + 0.22, fea, f"{'+' if fark > 0 else '−'}%{_tr(abs(fark))}"
                + ("" if ok else "\nyakınsamadı:\nöğrenci lisansı\ndüğüm sınırı"),
                fontsize=16, color=INK, va="top" if not ok else "center", ha="left",
                fontweight="bold" if ok else "normal")
        ax.text(i + 0.09, fea + 9, _tr(fea), fontsize=13, color=INK2, va="bottom", ha="center")
        ax.text(i - 0.09, el - 9, _tr(el), fontsize=13, color=INK2, va="top", ha="center")
    ax.set_xticks(range(3))
    ax.set_xticklabels([f"{r[0]} radyus" for r in rows])
    ax.set_xlim(-0.6, 2.9)
    ax.set_ylim(150, 400)
    ax.set_ylabel("iç köşe tepe gerilmesi [MPa]")
    ax.grid(axis="y", color=GRID, lw=1)
    ax.scatter([], [], s=170, color=BLUE, label="FEA, ince mesh (feacheck)")
    ax.scatter([], [], s=170, color=BG, edgecolor=BLUE, linewidth=2.5, label="FEA, yakınsamadı (gösterge)")
    ax.scatter([], [], s=170, color=ORANGE, label="el hesabı (Winkler-Bach eğri kiriş)")
    ax.legend(loc="upper left", frameon=False, fontsize=14)
    _imza(fig)
    fig.savefig(OUT / "2_el_hesabi.png", facecolor=BG)
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    tekillik()
    el_hesabi()
    print(OUT)
