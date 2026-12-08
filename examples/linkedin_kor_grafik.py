"""LinkedIn / README görseli: 22 kör tam çözümde ham tepe okuması ile feacheck değerinin hatası.

Kullanım: python examples/linkedin_kor_grafik.py [cikti.png]
Veri: ~/feacheck/.feacheck/runs altındaki en son KOR* koşuları (kalibrasyon batch --kor).
feacheck değeri: tasarım değeri (ince mesh); araç tepeye "düşük güven" deyip bölge dışı değeri verdiyse o değer.
"""
import glob
import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from feacheck import kalibrasyon as C  # noqa: E402

ADLAR = {
    "KOR_silindir_dis_basinc": "Silindir, dış basınç",
    "KOR_silindir_ic_dis_basinc": "Silindir, iç + dış basınç",
    "KOR_silindir_kapali_uc": "Silindir, kapalı uç",
    "KOR_kure_dis_basinc": "Küre, dış basınç",
    "KOR2_kure_ic_dis_basinc": "Küre, iç + dış basınç",
    "KOR2_silindir_kapali_kalin": "Kalın silindir, kapalı uç",
    "KOR3_silindir_ince": "İnce cidarlı silindir",
    "KOR_kiris_egilme_kare": "Kiriş eğilme 20×30",
    "KOR_kiris_egilme_yassi": "Kiriş eğilme 40×12",
    "KOR2_yuvarlak_kiris_egilme": "Dolu mil eğilme",
    "KOR2_boru_kiris_egilme": "Boru eğilme",
    "KOR2_kutu_kiris_egilme": "Kutu kesit eğilme",
    "KOR_mil_kare_burulma": "Kare kesit burulma",
    "KOR_mil_dikdortgen_burulma": "2:1 dikdörtgen burulma",
    "KOR2_mil_3e1_burulma": "3:1 dikdörtgen burulma",
    "KOR3_elips_burulma": "Elips kesit burulma",
    "KOR3_ucgen_burulma": "Üçgen kesit burulma",
    "KOR3_yuvarlak_egilme_burulma": "Dolu mil, eğilme + burulma",
    "KOR3_boru_egilme_burulma": "Boru, eğilme + burulma",
    "KOR3_yuvarlak_cekme": "Dolu mil, eksenel çekme",
    "KOR3_egri_cubuk_genis": "Eğri çubuk (b/a = 1,75)",
    "KOR3_egri_cubuk_keskin": "Eğri çubuk (b/a = 2,5)",
}


def veriler(runs):
    son = {}
    for f in glob.glob(os.path.join(runs, "*", "result.json")):
        try:
            r = json.load(open(f, encoding="utf-8"))
        except (ValueError, OSError):
            continue
        ad = str(r.get("model", "")).split("-")[0]
        if ad in ADLAR and r.get("timestamp", "") >= son.get(ad, {}).get("timestamp", ""):
            son[ad] = r
    out = []
    for ad, (aile, p) in C.KOR_VAKALAR.items():
        r = son.get(ad)
        if r is None or not r.get("levels"):
            continue
        ref = C._REF_KOR[aile](p)["gerilme"]
        ham = float(r["levels"][-1]["max_vm"])
        ds = r.get("design_stress") or {}
        oz = ((r.get("quantities") or {}).get("von_mises_outside_zone") or {}).get("values")
        uyardi = ds.get("source") == "max_von_mises" and ds.get("confidence") == "düşük" and oz
        arac = float(oz[-1]) if uyardi else float(ds.get("fine_mesh_mpa") or ds.get("value_mpa"))
        out.append((ADLAR[ad], 100 * (ham / ref - 1), 100 * (arac / ref - 1), bool(uyardi)))
    return out


def ciz(rows, png):
    rows = sorted(rows, key=lambda x: x[1])
    fig, ax = plt.subplots(figsize=(12, 15), dpi=100)
    bg = "#FCFCFB"
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)
    y = list(range(len(rows)))
    for i, (ad, ham, arac, uy) in enumerate(rows):
        ax.plot([ham, arac], [i, i], color="#D9D9D6", lw=2, zorder=1)
    ax.scatter([r[1] for r in rows], y, s=90, facecolor="white", edgecolor="#E8663D", lw=2.2, zorder=3,
               label="Ham en büyük gerilme (renkli haritadaki tepe)")
    ax.scatter([r[2] for r in rows], y, s=90, color="#2A78D6", zorder=4, label="feacheck'in verdiği değer")
    for i, (ad, ham, arac, uy) in enumerate(rows):
        if uy:
            ax.annotate("araç tepeye \"düşük güven\" dedi", (max(ham, arac), i), xytext=(12, -4),
                        textcoords="offset points", fontsize=10.5, color="#666")
    ax.axvline(0, color="#222", lw=1)
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in rows], fontsize=13)
    ax.set_xlabel("Tam (analitik) çözüme göre hata [%]", fontsize=14, color="#444")
    ax.tick_params(axis="x", labelsize=12, colors="#444")
    ax.grid(axis="x", color="#E6E6E3")
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.set_xlim(-5, max(r[1] for r in rows) + 8)
    ax.legend(loc="lower right", fontsize=13, frameon=False)
    n_bir = sum(1 for r in rows if abs(r[2]) <= 1.0)
    fig.text(0.07, 0.965, "Renkli haritadaki tepeye güvenebilir misin?", fontsize=26, weight="bold", color="#111")
    fig.text(0.07, 0.925,
             f"{len(rows)} kör test, tam çözümü bilinen parçalar. Ham tepe %{max(r[1] for r in rows):.0f}'e kadar "
             f"yanılıyor;\n"
             f"feacheck'in verdiği değer {len(rows)} vakanın {n_bir}'inde %1 içinde, en kötü %{str(round(max(abs(r[2]) for r in rows), 1)).replace(".", ",")}.",
             fontsize=15, color="#555", va="top")
    fig.text(0.07, 0.02, "feacheck · Ansys Mechanical 2024 R1 · github.com/enespirlant/feacheck",
             fontsize=11, color="#777")
    fig.subplots_adjust(left=0.30, right=0.96, top=0.86, bottom=0.07)
    fig.savefig(png, facecolor=bg)
    return n_bir


if __name__ == "__main__":
    runs = os.path.join(os.path.expanduser("~"), "feacheck", ".feacheck", "runs")
    png = sys.argv[1] if len(sys.argv) > 1 else "kor_dogrulama.png"
    rows = veriler(runs)
    for r in sorted(rows, key=lambda x: x[1]):
        print("%-30s ham %+7.2f  arac %+6.2f  %s" % (r[0], r[1], r[2], "uyari" if r[3] else ""))
    print(len(rows), "vaka;", ciz(rows, png), "tanesi %1 icinde")
