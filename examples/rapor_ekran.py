"""feacheck HTML raporunun teknik rapor biçiminde (serif, siyah-beyaz) ekran görüntüsü ve şekil yazısı.

Kullanım: python examples/rapor_ekran.py <report.html>  → docs/gorseller/ss3_rapor.png
Edge'i yerelde arayüzsüz çalıştırır; ağ kullanılmaz.
"""
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.image as mpimg  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "docs" / "gorseller" / "ss3_rapor.png"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
CSS = """<style>
:root{--ink:#000;--mute:#333;--rule:#000;--paper:#fff;--blue:#000;--st:#000}
html,body{background:#fff!important;color:#000!important}
*{font-family:"Times New Roman",Georgia,serif!important;color:#000!important;border-color:#000!important;
  box-shadow:none!important;text-shadow:none!important}
body *{background-color:transparent!important}
a{text-decoration:none!important}
svg *{stroke:#000!important}
svg text{fill:#000!important;stroke:none!important}
svg rect,svg circle,svg path{fill:#bbb!important}
img,svg{filter:grayscale(1)}
</style>"""
YAZI = ("Şekil 3. feacheck'in K3 delikli levha modeli için Ansys Mechanical koşusundan sonra ürettiği doğrulama "
        "raporu (ilk sayfa). Dört seviyeli mesh serisinde en ince mesh 116 265 düğüm; sayısal belirsizlik "
        "%2,8 (GCI); tasarım gerilmesi 174,1 MPa. FEA en büyük asal gerilme 171,3 MPa, Peterson el hesabı "
        "167,6 MPa (fark %2,2); tepki–yük farkı %0.")


def main(html):
    src = Path(html).read_text(encoding="utf-8")
    tmp = Path(tempfile.mkdtemp())
    page = tmp / "rapor.html"
    page.write_text(src + CSS, encoding="utf-8")
    shot = tmp / "ham.png"
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--window-size=1200,1300",
                    f"--screenshot={shot}", page.as_uri()], check=True, capture_output=True)
    img = mpimg.imread(shot)
    h, w = img.shape[:2]
    H = 12 * h / w * 0.92 + 1.5
    fig = plt.figure(figsize=(12, H), dpi=100)
    ax = fig.add_axes([0.04, 1.3 / H, 0.92, (H - 1.4) / H])
    ax.imshow(img)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_linewidth(0.8)
    fig.text(0.05, 1.1 / H, textwrap.fill(YAZI, width=100), fontsize=13, va="top",
             family="DejaVu Serif", linespacing=1.45)
    fig.savefig(OUT, facecolor="white")
    print(OUT)


if __name__ == "__main__":
    main(sys.argv[1])
