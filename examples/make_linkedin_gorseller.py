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


def _kutu(ax, x, y, w, h, baslik, alt, renk=BLUE, dolu=False):
    from matplotlib.patches import FancyBboxPatch
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.012",
                                fc=renk if dolu else BG, ec=renk, lw=2))
    c = BG if dolu else INK
    ax.text(x + 0.025, y + h - 0.022, baslik, fontsize=16, fontweight="bold", color=c, va="top")
    ax.text(x + 0.025, y + h - 0.062, alt, fontsize=12.5, color=BG if dolu else INK2, va="top", linespacing=1.35)


def _ok(ax, x1, y1, x2, y2):
    ax.annotate("", (x2, y2), (x1, y1), arrowprops=dict(arrowstyle="-|>", color=INK2, lw=1.6, mutation_scale=16))


def surec():
    fig = plt.figure(figsize=(12, 12), dpi=100)
    _baslik(fig, "Butona bir kez bas, gerisini araç yapar",
            "feacheck, Ansys Mechanical içinde modeli birkaç kez çözer ve sonucun\n"
            "neden güvenilir olduğunu (ya da olmadığını) açıklayan bir rapor yazar.")
    ax = fig.add_axes([0.05, 0.07, 0.9, 0.71])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    W, H, X = 0.72, 0.125, 0.14
    adim = [
        ("1  Modeli oku", "malzeme, mesnetler, yükler, mesh ayarları; kurulum hatası varsa dur"),
        ("2  En az 3 mesh seviyesinde çöz", "her seviyede eleman boyu ≈ 1,5 kat küçülür"),
        ("3  Sahte tepe mi, gerçek gerilme mi?", "tepe mesh inceldikçe artıyor mu? (σ ∝ h^−q)\n"
                                                 "keskin köşe → dışla · radyus → yalnız o yüzü sıklaştır"),
        ("4  Sayısal belirsizlik (GCI)", "Richardson ekstrapolasyonu: mesh sonsuz ince olsaydı değer ne olurdu,\n"
                                          "en ince mesh'teki hata payı yüzde kaç?"),
        ("5  Bağımsız kontroller", "kuvvet dengesi · mesnet tepkileri · mesh kalitesi · el hesabı · araç yükü"),
    ]
    ys = [0.875 - i * 0.17 for i in range(len(adim))]
    for (b, a), y in zip(adim, ys):
        _kutu(ax, X, y, W, H, b, a)
    for y1, y2 in zip(ys[:-1], ys[1:]):
        _ok(ax, 0.5, y1, 0.5, y2 + H)
    _kutu(ax, X, 0.0, W, 0.1, "Rapor: tasarım gerilmesi + gerekçesi",
          "ihtiyatlı değer, emniyet katsayısı, her kontrolün sonucu", dolu=True)
    _ok(ax, 0.5, ys[-1], 0.5, 0.1)
    _imza(fig)
    fig.savefig(OUT / "4_surec.png", facecolor=BG)
    plt.close(fig)


def tekillik_nedir():
    import numpy as np
    fig = plt.figure(figsize=(12, 12), dpi=100)
    _baslik(fig, "Tekillik nedir, neden tehlikeli?",
            "Keskin iç köşede elastisite teorisi sonsuz gerilme verir. Ansys sonlu bir sayı\n"
            "gösterir ama o sayı parçaya değil mesh'e bağlıdır: mesh inceldikçe büyür.")
    for i, (ad, r) in enumerate([("keskin iç köşe", 0.0), ("R5 radyus", 5.0)]):
        ax = fig.add_axes([0.08 + i * 0.47, 0.50, 0.38, 0.28])
        ax.set_aspect("equal")
        ax.axis("off")
        t = 10
        th = np.linspace(0, np.pi / 2, 30)
        kose = [(t, t)] if r == 0 else [(t + r - r * np.sin(a), t + r - r * np.cos(a)) for a in th]
        pts = [(0, 0), (80, 0), (80, t)] + kose + [(t, 50), (0, 50)]
        ax.fill(*zip(*pts), fc="#eef3fb", ec=INK2, lw=1.5)
        renk = ORANGE if r == 0 else BLUE
        ax.scatter([t + (r * (1 - np.cos(np.pi / 4)) if r else 0)], [t + (r * (1 - np.sin(np.pi / 4)) if r else 0)],
                   s=260, color=renk, zorder=3, edgecolor=BG, linewidth=2)
        ax.text(40, -9, ad, ha="center", fontsize=16, fontweight="bold", color=INK)
        ax.set_xlim(-5, 85)
        ax.set_ylim(-14, 52)
    ax = fig.add_axes([0.11, 0.12, 0.82, 0.30])
    rr = np.geomspace(0.004, 10, 600)
    ax.plot(rr, np.minimum(1 + 0.45 * rr ** -0.455, 6), color=ORANGE, lw=2.5)
    ax.plot(rr, 1 + 0.9 * np.exp(-rr / 1.5), color=BLUE, lw=2.5)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6.2)
    ax.set_yticks([])
    ax.set_xticks([])
    ax.set_xlabel("köşeden uzaklık r →", fontsize=14)
    ax.set_ylabel("gerilme", fontsize=14)
    ax.text(0.45, 5.2, "keskin köşe: σ ∝ r^−0,455 → r → 0 iken sonsuz", color=INK, fontsize=14)
    ax.text(1.6, 1.9, "radyus: sonlu tepe (gerçek gerilme yığılması)", color=INK, fontsize=14)
    ax.text(10, 6.4, "şematik · Williams (1952)", fontsize=11, color=INK2, ha="right")
    _imza(fig)
    fig.savefig(OUT / "5_tekillik_nedir.png", facecolor=BG)
    plt.close(fig)


def gci():
    h, f = [1.25, 0.833, 0.556, 0.37], [181.9, 179.8, 182.0, 183.6]
    f_ext, tasarim = 188.5, 198.3
    fig = plt.figure(figsize=(12, 12), dpi=100)
    _baslik(fig, "Tek bir sayı değil: değer + hata payı",
            "R5 radyusu dört yerel mesh seviyesinde çözüldü. Richardson ekstrapolasyonu\n"
            "mesh sonsuz ince olsaydı 188,5 MPa diyor; GCI hata payı %8.")
    ax = fig.add_axes([0.11, 0.14, 0.82, 0.62])
    ax.axhspan(168, 201, color="#e4efe6", zorder=0)
    ax.text(0.385, 169.5, "el hesabı aralığı 168–201 MPa (Peterson Kt · Winkler)", fontsize=13, color=INK2,
            ha="right", va="bottom")
    ax.plot(h, f, color=BLUE, lw=2.5, marker="o", ms=10, mec=BG, mew=2, zorder=3)
    ax.errorbar([0.37], [f[-1]], yerr=[[0], [tasarim - f[-1]]], color=BLUE, lw=0, elinewidth=2.5, capsize=10,
                capthick=2.5, zorder=2)
    ax.scatter([0.3], [f_ext], s=180, marker="D", color=BG, edgecolor=INK, linewidth=2, zorder=4)
    ax.plot([0.37, 0.3], [f[-1], f_ext], color=INK2, lw=1.4, ls="--")
    ax.set_xscale("log")
    ax.invert_xaxis()
    ax.set_xticks([1.25, 0.833, 0.556, 0.37, 0.3])
    ax.set_xticklabels(["1,25", "0,83", "0,56", "0,37", "h → 0"])
    ax.minorticks_off()
    ax.set_ylim(160, 205)
    ax.set_xlabel("radyus yüzündeki eleman boyu h [mm]")
    ax.set_ylabel("radyus tepe gerilmesi [MPa]")
    ax.grid(axis="y", color=GRID, lw=1)
    ax.text(0.40, tasarim, "ihtiyatlı tasarım değeri 198,3 MPa\n= en ince mesh × (1 + GCI)", fontsize=14,
            color=INK, va="center", ha="right")
    ax.text(0.37, f[-1] - 1.5, "en ince mesh\n183,6 MPa", fontsize=13, color=INK2, va="top", ha="center")
    ax.text(0.3, f_ext + 1.2, "h → 0\n188,5", fontsize=13, color=INK, va="bottom", ha="center")
    _imza(fig)
    fig.savefig(OUT / "6_gci.png", facecolor=BG)
    plt.close(fig)


def oz_test():
    vakalar = [("Mesnet silindi", "Hata: mesnet yok, model serbest; çözüm yapılmadı"),
               ("İkinci bir Fixed eklendi", "Yüksüz mesnet uyarısı: yükün %99,9'u yeni Fixed'de"),
               ("Deliğe/eğri yüze Fixed", "Fixed silindirik yüzde: yapay gerilme yığılması uyarısı"),
               ("Eleman derecesi Linear", "Eleman derecesi LINEAR: eğilmede aşırı rijit uyarısı"),
               ("Yük 5 katına çıkarıldı", "Gerilme tam 5 katı (183 → 915 MPa): doğrusallık tutuyor")]
    fig = plt.figure(figsize=(12, 12), dpi=100)
    _baslik(fig, "Kendi kendini sınayan araç",
            "Öz test, doğru kurulmuş modeli bilerek bozup her seferinde yeniden çözer.\n"
            "Ansys'te gerçek koşu (L-braket R5): 6 vakanın 6'sı doğru sonuç verdi.")
    ax = fig.add_axes([0.07, 0.10, 0.86, 0.70])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.text(0.0, 0.97, "BİLEREK YAPILAN HATA", fontsize=13, color=INK2, fontweight="bold")
    ax.text(0.42, 0.97, "FEACHECK'İN TEPKİSİ", fontsize=13, color=INK2, fontweight="bold")
    for i, (hata, tepki) in enumerate(vakalar):
        y = 0.86 - i * 0.165
        ax.plot([0, 1], [y + 0.075, y + 0.075], color=GRID, lw=1)
        ax.text(0.0, y, hata, fontsize=17, color=INK, va="center", fontweight="bold")
        ax.scatter([0.405], [y], s=420, color="#0ca30c", zorder=3)
        ax.text(0.405, y, "✓", fontsize=15, color="white", ha="center", va="center", fontweight="bold")
        ax.text(0.44, y, tepki, fontsize=14.5, color=INK, va="center", wrap=True)
    ax.text(0.0, 0.0, "Bozulmamış referans koşu: 183,6 MPa, uyarı yok.", fontsize=14, color=INK2)
    _imza(fig)
    fig.savefig(OUT / "7_oz_test.png", facecolor=BG)
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    tekillik()
    el_hesabi()
    surec()
    tekillik_nedir()
    gci()
    oz_test()
    print(OUT)
