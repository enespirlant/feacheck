"""Ansys içi giriş penceresi (IronPython + WinForms) ve pencere girdisinin rapora çevrilmesi.

Düğmeye basınca, çözüm başlamadan önce bir form açılır: akma dayanımı, isteğe bağlı el hesabı (hazır şablon ya
da elle değer), belirsizlik toleransları ve yorulma bilgisi. YAML yazmak gerekmez; girilenler model başına
hatırlanır (`pencere_son.txt`). Pencere girdisi ham sonuca (`R["girdi"]`) yazılır, finalize onu elhesap.yaml
girişinin üstüne koyar (pencere > yaml).

Mechanical ASCII betik ister: Türkçe metinler u"..." içinde yazılır, `pencere_kodu()` bunları \\uXXXX'e çevirir.
"""
from __future__ import annotations

import re

from cadfea.script_builder import pylit

from .sablonlar import SABLONLAR, ui_spec

PENCERE = r'''
# ---------------------------------------------------------------- feacheck giris penceresi
PENCERE_SABLON = __SABLON_SPEC__
PENCERE_YUZEY = [["islenmis", u"İşlenmiş / soğuk çekilmiş"], ["taslanmis", u"Taşlanmış"],
                 ["sicak_haddelenmis", u"Sıcak haddelenmiş"], ["dovme", u"Dövme"]]
PENCERE_YORULMA_YUK = [["egilme", u"Eğilme"], ["eksenel", u"Eksenel"], ["burulma", u"Burulma"]]
PENCERE_GUVEN = ["50", "90", "95", "99", "99.9"]


def _pencere_model_adi():
    try:
        bs = [b for b in Model.Geometry.GetChildren(DataModelObjectCategory.Body, True) if not b.Suppressed]
        if bs:
            return bs[0].Name
    except Exception:
        pass
    return "model"


def _pencere_hafiza_oku(path, model):
    out = {}
    try:
        from System.IO import File
        if File.Exists(path):
            for ln in File.ReadAllLines(path):
                p = ln.split("\t")
                if len(p) == 3 and p[0] == model:
                    out[p[1]] = p[2]
    except Exception:
        pass
    return out


def _pencere_hafiza_yaz(path, model, d):
    try:
        from System.IO import File
        keep = []
        if File.Exists(path):
            for ln in File.ReadAllLines(path):
                if not ln.startswith(model + "\t"):
                    keep.append(ln)
        for k in sorted(d.keys()):
            v = d[k]
            if v and "\t" not in v and "\n" not in v:
                keep.append(model + "\t" + k + "\t" + v)
        File.WriteAllLines(path, keep)
    except Exception:
        pass


def _pencere_sayi(s):
    s = (s or "").strip().replace(",", ".")
    if not s:
        return None
    return float(s)


def _pencere_q(qv, moment=False):
    """Quantity -> N ya da N.mm. Moment birimi 'N m' ise 1000 ile carpilir; taninmayan birimde None."""
    v = float(qv.Value)
    if not moment:
        return v if str(getattr(qv, "Unit", "N")).strip() in ("N", "") else None
    u = str(getattr(qv, "Unit", "")).replace("*", " ").replace(".", " ").strip()
    if u in ("N mm", "N  mm"):
        return v
    if u in ("N m", "N  m"):
        return v * 1000.0
    return None


def _pencere_yukler():
    """Secili analizdeki TEK kuvvet ve TEK moment nesnesinin buyuklugu (sablon kutularini doldurmak icin).
    Birden fazla varsa toplamak yaniltir (farkli yerlerde olabilirler); o zaman doldurulmaz."""
    out = {}
    try:
        an = active_analysis()
        if an is None:
            return out
        # Simetri (surtunmesiz mesnet) varsa modeldeki kuvvet parcanin bir kesridir; sablon tam parca ister
        out["_simetri"] = len([c for c in an.Children if type(c).__name__ in SYMMETRY_TYPES and not c.Suppressed])
        for tip, key in (("Force", "F"), ("Moment", "M")):
            objs = [c for c in an.Children if type(c).__name__ == tip and not c.Suppressed]
            if len(objs) != 1:
                continue
            c = objs[0]
            mom = tip == "Moment"
            if "Component" in str(c.DefineBy):
                comp = []
                for ax in ("XComponent", "YComponent", "ZComponent"):
                    comp.append(_pencere_q(list(getattr(c, ax).Output.DiscreteValues)[-1], mom))
                if None in comp:
                    continue
                v = (comp[0] ** 2 + comp[1] ** 2 + comp[2] ** 2) ** 0.5
            else:
                v = _pencere_q(list(c.Magnitude.Output.DiscreteValues)[-1], mom)
            if v:
                out[key] = "%.6g" % abs(v)
    except Exception:
        pass
    return out


def feacheck_pencere():
    """Kullanici girdisi (dict, hepsi metin) ya da iptalde None."""
    import clr
    clr.AddReference("System.Windows.Forms")
    clr.AddReference("System.Drawing")
    from System.Windows.Forms import (Form, Label, TextBox, ComboBox, Button, GroupBox, CheckBox, DialogResult,
                                      FormStartPosition, FormBorderStyle, ComboBoxStyle)
    from System.Drawing import Point, Size, Font, FontStyle, Color
    from System.IO import Path as _P

    model = _pencere_model_adi()
    mem_path = _P.GetDirectoryName(OUTDIR) + "\\pencere_son.txt"
    mem = _pencere_hafiza_oku(mem_path, model)
    mats = material_names()
    yukler = _pencere_yukler()
    akma0, akma_src = "", u""
    try:
        api = read_yield_mpa()
    except Exception:
        api = None
    lib = [YIELD_LIB.get(m) for m in mats]
    if api:
        akma0, akma_src = "%g" % api, u"Engineering Data"
    elif lib and None not in lib:
        akma0, akma_src = "%g" % min(lib), u"Ansys kütüphanesi"
    if mem.get("akma") and mem.get("akma_mat") == ",".join(mats):
        akma0 = mem["akma"]
        if mem["akma"] != (("%g" % api) if api else ""):
            akma_src = u"son girişin"

    f = Form()
    f.Text = u"feacheck: kontrol ayarları"
    f.StartPosition = FormStartPosition.CenterScreen
    f.FormBorderStyle = FormBorderStyle.FixedDialog
    f.MaximizeBox = False
    f.MinimizeBox = False
    f.Font = Font("Segoe UI", 9.0)
    W = 600
    gray = Color.FromArgb(96, 96, 96)

    def lab(parent, text, x, y, w=260, h=20, bold=False, col=None):
        l = Label()
        l.Text = text
        l.Location = Point(x, y)
        l.Size = Size(w, h)
        if bold:
            l.Font = Font("Segoe UI", 9.0, FontStyle.Bold)
        if col is not None:
            l.ForeColor = col
        parent.Controls.Add(l)
        return l

    def box(parent, text, x, y, w=90):
        t = TextBox()
        t.Text = text or ""
        t.Location = Point(x, y - 3)
        t.Size = Size(w, 22)
        parent.Controls.Add(t)
        return t

    def combo(parent, items, x, y, w):
        c = ComboBox()
        c.DropDownStyle = ComboBoxStyle.DropDownList
        c.Location = Point(x, y - 3)
        c.Size = Size(w, 22)
        for it in items:
            c.Items.Add(it)
        parent.Controls.Add(c)
        return c

    def grup(text, y, h):
        g = GroupBox()
        g.Text = text
        g.Location = Point(12, y)
        g.Size = Size(W - 24, h)
        f.Controls.Add(g)
        return g

    y = 10
    lab(f, u"Model: " + model, 14, y, W - 28, 20, True)
    y += 22
    lab(f, u"Malzeme: " + (", ".join(mats) or u"–"), 14, y, W - 28, 20, False, gray)
    y += 28

    # -- malzeme
    g1 = grup(u"Malzeme", y, 84)
    lab(g1, u"Akma dayanımı [MPa]", 12, 26, 170)
    t_akma = box(g1, akma0, 190, 26)
    lab(g1, (u"(" + akma_src + u" değeri; doğru değilse değiştir)") if akma_src else
        u"(boş bırakırsan emniyet katsayısı hesaplanmaz)", 290, 26, 280, 20, False, gray)
    lab(g1, u"Çekme dayanımı Sut [MPa]", 12, 54, 170)
    t_sut = box(g1, mem.get("sut", ""), 190, 54)
    lab(g1, u"(yalnız yorulma için)", 290, 54, 280, 20, False, gray)
    y += 92

    # -- el hesabi
    g2 = grup(u"El hesabı (isteğe bağlı): FEA tepe gerilmesi bağımsız bir çözümle kıyaslanır", y, 250)
    secenek = [u"Yok: el hesabı kontrolü atlanır", u"Referans değeri elle gir"] + [s[1] for s in PENCERE_SABLON]
    lab(g2, u"Tip", 12, 28, 60)
    c_tip = combo(g2, secenek, 80, 28, 380)
    lab(g2, u"Tolerans ±%", 470, 28, 70)
    t_tol = box(g2, mem.get("tol", "5"), 540, 28, 24)
    t_tol.Size = Size(30, 22)
    satirlar = []
    for k in range(5):
        yy = 60 + 28 * k
        l1 = lab(g2, "", 12, yy, 250)
        tb = box(g2, "", 270, yy, 100)
        l2 = lab(g2, "", 378, yy, 190, 20, False, gray)
        satirlar.append((l1, tb, l2))
    l_uygun = lab(g2, "", 12, 202, W - 50, 40, False, gray)
    durum = {"sablon": None}

    def tip_degisti(sender=None, args=None):
        i = c_tip.SelectedIndex
        for l1, tb, l2 in satirlar:
            l1.Visible = tb.Visible = l2.Visible = False
        l_uygun.Text = ""
        durum["sablon"] = None
        durum["simetri_notu"] = False
        if i == 1:
            l1, tb, l2 = satirlar[0]
            l1.Text, l2.Text = u"Referans gerilme (von Mises)", u"MPa"
            tb.Text = mem.get("elle_deger", "")
            l1.Visible = tb.Visible = l2.Visible = True
            l_uygun.Text = u"Kendi hesabın ya da literatür değeri. Kaynağı rapora 'elle girildi' olarak yazılır."
        elif i >= 2:
            sid, ad, girdiler, uygun = PENCERE_SABLON[i - 2]
            durum["sablon"] = sid
            for k, (key, etiket, birim) in enumerate(girdiler[:5]):
                l1, tb, l2 = satirlar[k]
                l1.Text, l2.Text = etiket + " (" + key + ")", birim
                tb.Text = mem.get("g_" + sid + "_" + key, "")
                mk = "M" if key in ("M", "T") else key
                if mk in yukler and not yukler.get("_simetri"):
                    tb.Text = yukler[mk]
                    l2.Text = birim + u"  (modelden; kontrol et)"
                elif mk in yukler:
                    l2.Text = birim + u"  (modelde " + yukler[mk] + u")"
                    durum["simetri_notu"] = True
                l1.Visible = tb.Visible = l2.Visible = True
            l_uygun.Text = u"Ne zaman uygun: " + uygun
            if durum.get("simetri_notu"):
                l_uygun.Text += (u"  Modelde sürtünmesiz mesnet var (simetri olabilir): modeldeki kuvvet parçanın "
                                 u"bir kesri olabilir; şablona TAM parçanın yükünü gir.")
        if "yerlesim" in durum:
            durum["yerlesim"]()

    c_tip.SelectedIndexChanged += tip_degisti
    sec0 = 0
    if mem.get("elhesap") == "elle":
        sec0 = 1
    else:
        for k, s in enumerate(PENCERE_SABLON):
            if s[0] == mem.get("elhesap"):
                sec0 = k + 2
    c_tip.SelectedIndex = sec0
    tip_degisti()
    y += 258

    # -- belirsizlik
    g3 = grup(u"Belirsizlik bütçesi (isteğe bağlı): giriş toleransları ±%", y, 58)
    lab(g3, u"Yük", 12, 26, 40)
    t_yt = box(g3, mem.get("yuk_tol", ""), 56, 26, 50)
    lab(g3, u"Akma", 130, 26, 44)
    t_at = box(g3, mem.get("akma_tol", ""), 178, 26, 50)
    lab(g3, u"E modülü", 252, 26, 64)
    t_et = box(g3, mem.get("e_tol", ""), 320, 26, 50)
    lab(g3, u"(boş = 0)", 390, 26, 160, 20, False, gray)
    y += 66

    # -- yorulma
    g4 = grup(u"Yorulma (isteğe bağlı): yüksek çevrim, Shigley", y, 112)
    ch_y = CheckBox()
    ch_y.Text = u"Yorulma ön değerlendirmesi yap (Sut gerekli)"
    ch_y.Location = Point(12, 22)
    ch_y.Size = Size(400, 22)
    ch_y.Checked = mem.get("yorulma") == "1"
    g4.Controls.Add(ch_y)
    lab(g4, u"Yüzey", 12, 54, 50)
    c_yz = combo(g4, [s[1] for s in PENCERE_YUZEY], 66, 54, 190)
    c_yz.SelectedIndex = [s[0] for s in PENCERE_YUZEY].index(mem["yuzey"]) if mem.get("yuzey") in [s[0] for s in PENCERE_YUZEY] else 0
    lab(g4, u"Yük", 272, 54, 34)
    c_yk = combo(g4, [s[1] for s in PENCERE_YORULMA_YUK], 308, 54, 100)
    c_yk.SelectedIndex = [s[0] for s in PENCERE_YORULMA_YUK].index(mem["yyuk"]) if mem.get("yyuk") in [s[0] for s in PENCERE_YORULMA_YUK] else 0
    lab(g4, u"Güvenilirlik %", 420, 54, 90)
    c_gv = combo(g4, PENCERE_GUVEN, 512, 54, 56)
    c_gv.SelectedIndex = PENCERE_GUVEN.index(mem["guven"]) if mem.get("guven") in PENCERE_GUVEN else 0
    lab(g4, u"R = σmin/σmax", 12, 84, 100)
    t_R = box(g4, mem.get("R", "-1"), 116, 84, 50)
    lab(g4, u"Çap (boyut katsayısı) [mm]", 190, 84, 170)
    t_cap = box(g4, mem.get("cap", ""), 362, 84, 60)
    lab(g4, u"(boş: kb = 1)", 430, 84, 130, 20, False, gray)
    y += 120

    l_hata = lab(f, "", 14, y, W - 28, 36, False, Color.FromArgb(180, 30, 30))
    y += 40
    b_ok = Button()
    b_ok.Text = u"Kontrolü başlat"
    b_ok.Location = Point(W - 250, y)
    b_ok.Size = Size(130, 30)
    f.Controls.Add(b_ok)
    b_no = Button()
    b_no.Text = u"İptal"
    b_no.Location = Point(W - 110, y)
    b_no.Size = Size(96, 30)
    b_no.DialogResult = DialogResult.Cancel
    f.Controls.Add(b_no)
    f.AcceptButton = b_ok
    f.CancelButton = b_no
    f.ClientSize = Size(W, y + 44)

    def yerlesim():
        # "Yok" seciliyken el hesabi kutusu daralir, alttakiler yukari kayar
        g2.Height = 250 if c_tip.SelectedIndex > 0 else 62
        yy = g2.Top + g2.Height + 8
        g3.Top = yy
        yy += 66
        g4.Top = yy
        yy += 120
        l_hata.Top = yy
        yy += 40
        b_ok.Top = yy
        b_no.Top = yy
        f.ClientSize = Size(W, yy + 44)

    durum["yerlesim"] = yerlesim
    yerlesim()
    sonuc = {}

    def tamam(sender, args):
        d = {"akma": t_akma.Text.strip(), "sut": t_sut.Text.strip(), "tol": t_tol.Text.strip(),
             "yuk_tol": t_yt.Text.strip(), "akma_tol": t_at.Text.strip(), "e_tol": t_et.Text.strip(),
             "yorulma": "1" if ch_y.Checked else "", "yuzey": PENCERE_YUZEY[c_yz.SelectedIndex][0],
             "yyuk": PENCERE_YORULMA_YUK[c_yk.SelectedIndex][0], "guven": PENCERE_GUVEN[c_gv.SelectedIndex],
             "R": t_R.Text.strip(), "cap": t_cap.Text.strip(), "akma_mat": ",".join(mats)}
        if akma_src and d["akma"] == akma0 and akma_src != u"son girişin":
            d["akma_kaynak"] = akma_src + u" değeri (pencerede onaylandı)"
        else:
            d["akma_kaynak"] = u"kullanıcı girişi (pencere)"
        i = c_tip.SelectedIndex
        hata = []
        try:
            for k in ("akma", "sut", "tol", "yuk_tol", "akma_tol", "e_tol", "R", "cap"):
                _pencere_sayi(d[k])
        except Exception:
            hata.append(u"Sayı alanlarında geçersiz değer var.")
        if i == 1:
            d["elhesap"] = "elle"
            d["elle_deger"] = satirlar[0][1].Text.strip()
            if not d["elle_deger"]:
                hata.append(u"Referans gerilmeyi gir ya da el hesabı tipini 'Yok' seç.")
        elif i >= 2:
            sid, ad, girdiler, uygun = PENCERE_SABLON[i - 2]
            d["elhesap"] = sid
            for k, (key, etiket, birim) in enumerate(girdiler[:5]):
                v = satirlar[k][1].Text.strip()
                d["g_" + sid + "_" + key] = v
                if not v:
                    hata.append(etiket + u" boş.")
        else:
            d["elhesap"] = ""
        if d["yorulma"] and not d["sut"]:
            hata.append(u"Yorulma için çekme dayanımı Sut gerekli.")
        if hata:
            l_hata.Text = " ".join(hata[:3])
            return
        sonuc.update(d)
        f.DialogResult = DialogResult.OK
        f.Close()

    b_ok.Click += tamam
    r = f.ShowDialog()
    if r != DialogResult.OK or not sonuc:
        return None
    _pencere_hafiza_yaz(mem_path, model, dict(mem, **sonuc))
    return sonuc

'''

CAGRI = r'''_GIRDI = None
if not globals().get("FEACHECK_SESSIZ"):
    _GIRDI = feacheck_pencere()
    if _GIRDI is None:
        _trace_restore()
        raise Exception("feacheck iptal edildi; modelde degisiklik yapilmadi.")
R["girdi"] = _GIRDI
_T0 = DateTime.Now   # sure olcumu pencere kapandiktan sonra baslar
'''


def _escape_non_ascii(src: str) -> str:
    """u"..." içindeki Türkçe karakterleri \\uXXXX yap (Mechanical ASCII betik ister)."""
    return re.sub(r"[^\x00-\x7f]", lambda m: "\\u%04x" % ord(m.group(0)), src)


def pencere_kodu() -> str:
    return _escape_non_ascii(PENCERE.replace("__SABLON_SPEC__", pylit(ui_spec())) + CAGRI)


# ------------------------------------------------------------------ CPython tarafı: girdi → elhesap girişi
def _num(v):
    if v is None:
        return None
    s = str(v).strip().replace(",", ".")
    return float(s) if s else None


def girdi_to_hc(g: dict | None, hc: dict | None) -> dict | None:
    """Pencere girdisini elhesap.yaml girişi biçimine çevirir; yaml girişinin üstüne yazar (pencere önceliklidir)."""
    if not g:
        return hc
    out = dict(hc or {})
    out.setdefault("key", "pencere girişi")
    tip = g.get("elhesap") or ""
    tol = _num(g.get("tol"))
    if tip:
        for k in ("deger", "alt", "ust", "sablon", "girdiler", "aciklama"):
            out.pop(k, None)
        out["key"] = "pencere girişi"
        if tol is not None:
            out["tolerans"] = tol
    if tip == "elle":
        out["deger"] = _num(g.get("elle_deger"))
        out["aciklama"] = "Referans değer Ansys penceresinde elle girildi."
    elif tip in SABLONLAR:
        out["sablon"] = tip
        out["girdiler"] = {key: g.get(f"g_{tip}_{key}") for key, _l, _u in SABLONLAR[tip]["girdiler"]}
    for src, dst in (("yuk_tol", "yuk_toleransi"), ("akma_tol", "akma_toleransi"), ("e_tol", "e_toleransi")):
        v = _num(g.get(src))
        if v:
            out[dst] = v
    if g.get("yorulma") == "1" and _num(g.get("sut")):
        out["yorulma"] = {"sut": _num(g["sut"]), "yuzey": g.get("yuzey") or "islenmis",
                          "yuk": g.get("yyuk") or "egilme", "R": _num(g.get("R")) if _num(g.get("R")) is not None else -1,
                          "guvenilirlik": _num(g.get("guven")) or 50, "cap": _num(g.get("cap"))}
    return out
