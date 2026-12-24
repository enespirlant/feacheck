"""Kıyas (benchmark) seti: feacheck'in tasarım gerilmesini yayınlanmış ya da kapalı form çözümlerle karşılaştırır.

Her vaka: ölçüler (mm), sınır şartları (yüz merkezine göre seçilir) ve referans değer + kaynak.
Malzeme Ansys varsayılanı Structural Steel (E = 200 GPa, ν = 0,3); gerilme referansları E'den bağımsızdır,
deformasyon referansları E = 200 GPa ile hesaplanır.
"""
from __future__ import annotations

import math

from .handcalc import kt_plate_central_hole_tension, kt_shaft_shoulder

E, NU = 200000.0, 0.3


def _lame(p):
    ri, ro, P = p["ri"], p["ro"], p["p"]
    s_t = P * (ro ** 2 + ri ** 2) / (ro ** 2 - ri ** 2)
    s_r = -P
    vm = math.sqrt(s_t ** 2 + s_r ** 2 - s_t * s_r)       # açık uç: σz = 0
    u_r = ri * P / E * ((ro ** 2 + ri ** 2) / (ro ** 2 - ri ** 2) + NU)
    u_z = NU * (2 * P * ri ** 2 / (ro ** 2 - ri ** 2)) / E * p["L"]
    return {"gerilme": vm, "deformasyon": math.hypot(u_r, u_z),
            "formul": "σθ = p(ro²+ri²)/(ro²−ri²), σr = −p, σz = 0 (açık uç); σvM = √(σθ²+σr²−σθσr)",
            "kaynak": "Lamé kalın cidarlı silindir (Timoshenko & Goodier, Theory of Elasticity, §33) — tam çözüm",
            "tol": 3.0}


def _le1(p):
    return {"gerilme": 92.7, "deformasyon": None,
            "formul": "NAFEMS hedef değeri: D noktasında (x = 2000, y = 0) σyy = 92,7 MPa; serbest kenarda σvM = σyy",
            "kaynak": "NAFEMS LE1 eliptik membran (Davies, Fenner & Lewis, Background to Benchmarks, NAFEMS 1993)",
            "tol": 5.0}


def _levha(p):
    kt = kt_plate_central_hole_tension(p["d"], p["W"])["value"]
    s_nom = p["F"] / ((p["W"] - p["d"]) * p["t"])
    return {"gerilme": kt * s_nom, "deformasyon": None, "kt": kt,
            "formul": f"σmax = Kt·F/((W−d)t), Kt = {kt:.3f} (d/W = {p['d'] / p['W']:.2f}, net kesit)",
            "kaynak": "Heywood; Pilkey & Pilkey, Peterson's Stress Concentration Factors, Chart 4.1",
            "tol": 5.0, "buyukluk": "S1"}


def _mil(p):
    kt = kt_shaft_shoulder(p["D"], p["d"], p["r"], "tension")["value"]
    s_nom = p["F"] / (math.pi * p["d"] ** 2 / 4)
    return {"gerilme": kt * s_nom, "deformasyon": None, "kt": kt,
            "formul": f"σmax = Kt·4F/(πd²), Kt = {kt:.3f} (D/d = {p['D'] / p['d']:.2f}, r/d = {p['r'] / p['d']:.2f})",
            "kaynak": "Roark (Young & Budynas) Tablo 17.1; Pilkey & Pilkey, Peterson's SCF (kademeli mil, çekme)",
            "tol": 5.0, "buyukluk": "S1",
            # 25.11: FEA S1 radyus serisinde 168,3 MPa'da yakınsadı (yaydaki 6 → 32 eleman, ±0,1 %), Kt_FEA = 2,12.
            # Fark %+13,7. Tipton, Sorem & Schmidt (Tulsa Üniv.; Machine Design, 2009) klasik Peterson mil omzu
            # değerlerinin FEA'ya göre %24'e kadar düşük kalabildiğini raporlar; bu vakanın yükleme/aralığı için
            # o çalışmanın sayısı doğrulanmadı.
            "referans_notu": "Klasik Peterson/Roark mil omzu Kt eğrisi. FEA değeri mesh'ten bağımsız ve bağımsız bir "
                             "2B eksenel simetrik modelle ±%0,1 doğrulandı (S1 168,2 MPa). Literatürde bu eğrilerle "
                             "sonlu eleman arasında %5 (DAAAM 2011) ile %24 (Tipton vd.) arasında farklar raporlanmış; "
                             "farkın kaynağı kesinleştirilemedi."}


def _konsol(p):
    F, L, b, h = p["F"], p["L"], p["b"], p["h"]
    I = b * h ** 3 / 12
    G = E / (2 * (1 + NU))
    d_eb = F * L ** 3 / (3 * E * I)
    d_s = F * L / (5 / 6 * G * b * h)
    s0 = 6 * F * L / (b * h ** 2)
    # dışlama bölgesi: aracın kuralı max(√A, yüz açıklığı) = kök yüzünün köşegeni (04.12'ye kadar √A idi; kural
    # değişince sonda kökten uzaklaştı ve FEA 266,8 MPa eski alt sınırın altında kaldı; o noktadaki kiriş
    # teorisi 6F(L − x)/(bh²) = 266,5 MPa, yani fark %+0,1)
    zone = max(math.sqrt(b * h), math.hypot(b, h))
    # Alt sınır: dışlama sınırındaki kiriş gerilmesinin %97'si (sınır hâlâ ankastrenin 3B bölgesine yakın).
    return {"gerilme": None, "alt": 0.97 * s0 * (1 - zone / L), "ust": s0, "deformasyon": d_eb + d_s,
            "formul": "σ(x) = 6F(L−x)/(bh²); δ = FL³/(3EI) + FL/(κGA), κ = 5/6",
            "kaynak": "Euler-Bernoulli + Timoshenko kayma düzeltmesi; ankastre köşe tekilliği (Williams 1952)",
            "tol": 3.0, "tekillik_beklenir": True}


def _lb_keskin(p):
    # Dikey kolun ucundaki yatay F, yatay kolda moment kolu = üst yük yüzü ile yatay kolun orta düzlemi arası
    F, H, t, w = p["F"], p["H"], p["t"], p["w"]
    arm = H - t / 2
    s = 6 * F * arm / (w * t ** 2) + F / (w * t)
    return {"gerilme": s, "alt": None, "ust": None, "deformasyon": None,
            "formul": f"σ = 6F(H − t/2)/(w t²) + F/(w t), yatay kol, köşeden uzakta (moment kolu {arm:g} mm)",
            "kaynak": "kiriş teorisi; iç köşe tekilliği (Williams 1952, 90° → q ≈ 0,455)", "tol": 3.0,
            "tekillik_beklenir": True}


def _lb_r5(p):
    # İki bağımsız idealleştirme (bkz. DOGRULAMA §4.1): alt sınır kademeli düz çubuk omuz radyusu Kt (Peterson),
    # üst sınır Winkler eğri kiriş iç lifi + F/A.
    return {"gerilme": None, "alt": 168.0, "ust": 201.0, "deformasyon": None,
            "formul": "alt: omuz radyusu Kt ≈ 1,27 (Peterson); üst: Winkler eğri kiriş iç lifi 198 + F/A 3,3",
            "kaynak": "Pilkey & Pilkey, Peterson's SCF; Winkler-Bach eğri kiriş", "tol": None, "buyukluk": "S1",
            "tekillik_beklenir": False}


def _lame_kure(p):
    # Kalın cidarlı küre, iç basınç (Lamé; Timoshenko & Goodier, Theory of Elasticity, küresel kabuk):
    # σθ = σφ = p(ro³ + 2ri³) / (2(ro³ − ri³)) iç yüzeyde, σr = −p  →  σvM = σθ − σr (iki eşit asal gerilme)
    # u(r) = p ri³ / (E(ro³ − ri³)) · [(1 − 2ν) r + (1 + ν) ro³ / (2 r²)]
    ri, ro, P = p["ri"], p["ro"], p["p"]
    s_t = P * (ro ** 3 + 2 * ri ** 3) / (2 * (ro ** 3 - ri ** 3))
    u = P * ri ** 3 / (E * (ro ** 3 - ri ** 3)) * ((1 - 2 * NU) * ri + (1 + NU) * ro ** 3 / (2 * ri ** 2))
    return {"gerilme": s_t + P, "deformasyon": u,
            "formul": "σθ = p(ro³+2ri³)/(2(ro³−ri³)), σr = −p (iç yüzey); σvM = σθ − σr",
            "kaynak": "Lamé kalın cidarlı küre (Timoshenko & Goodier, Theory of Elasticity) — tam çözüm",
            "tol": 3.0}


def _burulma(p):
    # Dolu dairesel mil, uçta burulma momenti (Saint-Venant burulması dairesel kesitte tam çözüm; çarpılma yok,
    # bu yüzden ankastre uç çözümü bozmaz): τ = 16T/(πd³), σvM = √3·τ; uç dönmesi θ = TL/(GJ), dış yüzde u = θ·d/2
    d, L, T = p["d"], p["L"], p["T"]
    tau = 16 * T / (math.pi * d ** 3)
    G = E / (2 * (1 + NU))
    J = math.pi * d ** 4 / 32
    return {"gerilme": math.sqrt(3) * tau, "deformasyon": T * L / (G * J) * d / 2,
            "formul": "τ = 16T/(πd³), σvM = √3·τ; u = TL/(GJ)·d/2",
            "kaynak": "Saint-Venant burulması, dairesel kesit (Timoshenko & Goodier) — tam çözüm", "tol": 3.0}


def _kor(p):
    # Kör test: analitik referans yok; aracın gerçek geometride davranışı (tekillik ayrımı, kurulum uyarıları,
    # GCI/LSR/ZZ tutarlılığı, denge) değerlendirilir.
    return {"gerilme": None, "alt": None, "ust": None, "deformasyon": None, "kor": True,
            "formul": "referans yok (kör test)", "kaynak": p.get("kaynak", ""), "tol": None}


KIYASLAR = {
    "K1_Lame": {
        "olcu": {"ri": 50.0, "ro": 100.0, "L": 20.0, "p": 100.0},
        "aciklama": "Çeyrek kalın cidarlı silindir, iç basınç 100 MPa, açık uç",
        "ref": _lame,
    },
    "K2_NAFEMS_LE1": {
        "olcu": {"ai": 2000.0, "bi": 1000.0, "ao": 3250.0, "bo": 2750.0, "t": 100.0, "p": 10.0},
        "aciklama": "NAFEMS LE1 eliptik membran (çeyrek), dış kenarda 10 MPa çekme",
        "ref": _le1,
    },
    "K3_delikli_levha": {
        "olcu": {"L": 300.0, "W": 100.0, "t": 10.0, "d": 30.0, "F": 50000.0},
        "aciklama": "Merkezi delikli levha çekme (1/8 model), F = 50 kN",
        "ref": _levha,
    },
    "K4_kademeli_mil": {
        "olcu": {"D": 60.0, "d": 40.0, "r": 4.0, "L1": 60.0, "L2": 80.0, "F": 100000.0},
        "aciklama": "Kademeli mil omuz radyusu, eksenel çekme (çeyrek model), F = 100 kN",
        "ref": _mil,
    },
    "K6_Lame_kure": {
        "olcu": {"ri": 50.0, "ro": 100.0, "p": 100.0},
        "aciklama": "Kalın cidarlı küre (sekizde bir), iç basınç 100 MPa; üç simetri düzlemi",
        "ref": _lame_kure,
    },
    "K7_burulma": {
        "olcu": {"d": 20.0, "L": 150.0, "T": 100000.0},
        "aciklama": "Dolu mil Ø20×150, bir uç ankastre, diğer uçta 100 N·m burulma momenti",
        "ref": _burulma,
    },
    "K5_konsol": {
        "olcu": {"L": 200.0, "b": 10.0, "h": 20.0, "F": 1000.0},
        "aciklama": "Ankastre konsol kiriş, uçta 1000 N (tam model, kökte tekillik beklenir)",
        "ref": _konsol,
    },
    # L-braket: geometrik tekillik ve radyus çözümü (STEP: examples/make_lbraket.py)
    "L_braket_keskin": {
        "olcu": {"F": 1000.0, "H": 70.0, "t": 10.0, "w": 30.0},
        "aciklama": "L-braket, keskin iç köşe (geometrik tekillik beklenir), dikey kol ucunda 1000 N",
        "ref": _lb_keskin,
    },
    "L_braket_R5": {
        "olcu": {"F": 1000.0, "r": 5.0},
        "aciklama": "L-braket, R5 iç köşe radyusu (yerel sıklaştırma ile çözülmeli), dikey kol ucunda 1000 N",
        "ref": _lb_r5,
    },
    # Simetrisiz tam model: bir ucu ankastre, diğer ucu çekme (ankastre Poisson daralmasını engeller; delik
    # 100 mm uzakta, Saint-Venant etkisi küçük)
    # Kör test: NIST MBE PMI test parçaları (https://www.nist.gov, "can be used without any restrictions").
    # STEP: parts/nist_ftc_09.step, parts/nist_ftc_10.step (AP203 geometry only). Sınır şartları uydurma değil,
    # tipik bir kurulum: bir uç/taban ankastre, karşı yüzden yük.
    "nist_ftc_09": {
        "olcu": {"kaynak": "NIST FTC-09 (190,5×279,4×3 mm delikli sac)"},
        "aciklama": "Kör test: NIST FTC-09 ince delikli sac, alt kısa kenar ankastre, üst kenarda 5 kN çekme",
        "ref": _kor,
    },
    "nist_ftc_10": {
        "olcu": {"kaynak": "NIST FTC-10 (158×31×75 mm braket)"},
        "aciklama": "Kör test: NIST FTC-10 braket, taban yüzü ankastre, uç yüzde 2 kN düşey yük",
        "ref": _kor,
    },
    # Otomatik kurulumlu kör testler (examples/kor_test_kurulum.py): en büyük düz yüz ankastre, en uzak düz
    # yüzde 1 kN enine yük. CTC-03 yüz eşleşmesi belirsiz olduğu için alınmadı.
    "nist_ftc_06": {"olcu": {"kaynak": "NIST FTC-06 blok (305×107×248 mm)"}, "ref": _kor,
                    "aciklama": "Kör test (otomatik kurulum): NIST FTC-06 blok (305×107×248 mm), en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "nist_ftc_07": {"olcu": {"kaynak": "NIST FTC-07 gövde (312×136×223 mm)"}, "ref": _kor,
                    "aciklama": "Kör test (otomatik kurulum): NIST FTC-07 gövde (312×136×223 mm), en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "nist_ftc_08": {"olcu": {"kaynak": "NIST FTC-08 plaka (312×223×48 mm)"}, "ref": _kor,
                    "aciklama": "Kör test (otomatik kurulum): NIST FTC-08 plaka (312×223×48 mm), en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "nist_ftc_11": {"olcu": {"kaynak": "NIST FTC-11 disk (63×63×3 mm)"}, "ref": _kor,
                    "aciklama": "Kör test (otomatik kurulum): NIST FTC-11 disk (63×63×3 mm), en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "nist_ctc_01": {"olcu": {"kaynak": "NIST CTC-01 plaka (1170×650×150 mm)"}, "ref": _kor,
                    "aciklama": "Kör test (otomatik kurulum): NIST CTC-01 plaka (1170×650×150 mm), en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "nist_ctc_02": {"olcu": {"kaynak": "NIST CTC-02 gövde (680×860×400 mm)"}, "ref": _kor,
                    "aciklama": "Kör test (otomatik kurulum): NIST CTC-02 gövde (680×860×400 mm), en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "nist_ctc_04": {"olcu": {"kaynak": "NIST CTC-04 plaka (500×780×131 mm)"}, "ref": _kor,
                    "aciklama": "Kör test (otomatik kurulum): NIST CTC-04 plaka (500×780×131 mm), en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "nist_ctc_05": {"olcu": {"kaynak": "NIST CTC-05 gövde (527×559×483 mm)"}, "ref": _kor,
                    "aciklama": "Kör test (otomatik kurulum): NIST CTC-05 gövde (527×559×483 mm), en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    # Kendi üretilen kör test: kulak (lug), 80 mm gövde + R20 baş, t = 10, Ø20 pim deliği. (a) doğru kurulum,
    # (b) tipik öğrenci hatası: delik ankastre (araç 'Fixed Support silindirik yüze' demeli).
    "nist_ctc_03": {"olcu": {"kaynak": "NIST CTC-03 sac kutu (419×550×163 mm, t = 1,91)"}, "ref": _kor,
                    "aciklama": "Kör test (elle kurulum): NIST CTC-03 bükülmüş sac kutu, alt iki flanş ankastre, üst yüze 1 kN"},
    # 30.11: FreeCAD-library (github.com/FreeCAD/FreeCAD-library, CC-BY 3.0) parçaları, otomatik kurulum
    "FC_L_plaka": {"olcu": {"kaynak": "FreeCAD-library L bağlantı plakası, 5 delik (60×60×4)"}, "ref": _kor,
        "aciklama": "Kör test (otomatik kurulum, internet parçası, CC-BY 3.0): FreeCAD-library L bağlantı plakası, 5 delik (60×60×4), en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "FC_T_plaka": {"olcu": {"kaynak": "FreeCAD-library T bağlantı plakası, 5 delik (55×60×4)"}, "ref": _kor,
        "aciklama": "Kör test (otomatik kurulum, internet parçası, CC-BY 3.0): FreeCAD-library T bağlantı plakası, 5 delik (55×60×4), en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "FC_kose_braketi_2020": {"olcu": {"kaynak": "FreeCAD-library 2020 profil köşe braketi (17×21×21)"}, "ref": _kor,
        "aciklama": "Kör test (otomatik kurulum, internet parçası, CC-BY 3.0): FreeCAD-library 2020 profil köşe braketi (17×21×21), en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "FC_T8_braket": {"olcu": {"kaynak": "FreeCAD-library T8 vida yatak braketi (34×30×30)"}, "ref": _kor,
        "aciklama": "Kör test (otomatik kurulum, internet parçası, CC-BY 3.0): FreeCAD-library T8 vida yatak braketi (34×30×30), en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "FC_SK08_mil_destegi": {"olcu": {"kaynak": "FreeCAD-library SK08 Ø8 mil desteği (42×14×33)"}, "ref": _kor,
        "aciklama": "Kör test (otomatik kurulum, internet parçası, CC-BY 3.0): FreeCAD-library SK08 Ø8 mil desteği (42×14×33), en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "FC_SHF08_flans": {"olcu": {"kaynak": "FreeCAD-library SHF08 Ø8 mil flanşı (43×10×24)"}, "ref": _kor,
        "aciklama": "Kör test (otomatik kurulum, internet parçası, CC-BY 3.0): FreeCAD-library SHF08 Ø8 mil flanşı (43×10×24), en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "FC_makerbeam_90": {"olcu": {"kaynak": "FreeCAD-library MakerBeam 90° braket, sac t = 2 (30×20)"}, "ref": _kor,
        "aciklama": "Kör test (otomatik kurulum, internet parçası, CC-BY 3.0): FreeCAD-library MakerBeam 90° braket, sac t = 2 (30×20), en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "FC_makerbeam_T": {"olcu": {"kaynak": "FreeCAD-library MakerBeam T braket, sac t = 2 (50×40)"}, "ref": _kor,
        "aciklama": "Kör test (otomatik kurulum, internet parçası, CC-BY 3.0): FreeCAD-library MakerBeam T braket, sac t = 2 (50×40), en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "FC_nema17_braket": {"olcu": {"kaynak": "FreeCAD-library NEMA-17 motor braketi (50×50×50)"}, "ref": _kor,
        "aciklama": "Kör test (otomatik kurulum, internet parçası, CC-BY 3.0): FreeCAD-library NEMA-17 motor braketi (50×50×50), en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "FC_altigen_kaplin": {"olcu": {"kaynak": "FreeCAD-library 12 mm altıgen kaplin, Ø6 delik (14×12×18)"}, "ref": _kor,
        "aciklama": "Kör test (otomatik kurulum, internet parçası, CC-BY 3.0): FreeCAD-library 12 mm altıgen kaplin, Ø6 delik (14×12×18), en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "FC_kosebent_L50x50x5": {"olcu": {"kaynak": "FreeCAD-library EN 10056 köşebent L50×50×5, 50 mm boy"}, "ref": _kor,
        "aciklama": "Kör test (otomatik kurulum, internet parçası, CC-BY 3.0): FreeCAD-library EN 10056 köşebent L50×50×5, 50 mm boy, en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "FC_kosebent_80x40x6": {"olcu": {"kaynak": "FreeCAD-library EN 10056 eşit olmayan köşebent 80×40×6, 50 mm boy"}, "ref": _kor,
        "aciklama": "Kör test (otomatik kurulum, internet parçası, CC-BY 3.0): FreeCAD-library EN 10056 eşit olmayan köşebent 80×40×6, 50 mm boy, en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "FC_mentese_200": {"olcu": {"kaynak": "FreeCAD-library 200 mm rustik menteşe, 3 gövdeli montaj (temas tanımsız)"}, "ref": _kor,
        "aciklama": "Kör test (otomatik kurulum, internet parçası, CC-BY 3.0): FreeCAD-library 200 mm rustik menteşe, 3 gövdeli montaj (temas tanımsız), en büyük düz yüz ankastre, en uzak düz yüzde 1 kN enine"},
    "rover_braket": {"olcu": {"kaynak": "nervürlü L braket 120×60×88, t = 8, R5, Ø12 pim, 4×Ø8,5"}, "ref": _kor,
                     "aciklama": "Kör test: kendi çizdiğim nervürlü rover braketi, taban ankastre, pime +x 3 kN"},
    "lug_parca": {"olcu": {"kaynak": "kulak, taban ankastre, delikten 10 kN çekme"}, "ref": _kor,
                  "aciklama": "Kör test: kulak, taban ankastre, pim deliğine +x 10 kN"},
    "lug_hatali": {"olcu": {"kaynak": "kulak, delik ankastre (hatalı kurulum)"}, "ref": _kor,
                   "aciklama": "Kör test (bilerek hatalı): kulak, pim deliği ankastre, tabandan −x 10 kN"},
    "delikli_plaka": {
        "olcu": {"L": 200.0, "W": 50.0, "t": 5.0, "d": 10.0, "F": 10000.0},
        "aciklama": "Delikli plaka 200×50×5, Ø10, tam model, bir uç ankastre, diğer uçta 10 kN çekme",
        "ref": _levha,
    },
}


def referans(ad: str) -> dict:
    k = KIYASLAR[ad]
    return k["ref"](k["olcu"])


def elhesap_girisleri() -> dict:
    """elhesap.yaml'a eklenecek girişler (model adı → değer/aralık)."""
    out = {}
    for ad in KIYASLAR:
        r = referans(ad)
        if r.get("kor"):
            continue
        e = ({"deger": round(r["gerilme"], 1), "tolerans": r["tol"]} if r["gerilme"] is not None
             else {"alt": round(r["alt"], 1), "ust": round(r["ust"], 1)})
        e["aciklama"] = f"{r['formul']}. Kaynak: {r['kaynak']}." + (
            f" Not: {r['referans_notu']}" if r.get("referans_notu") else "")
        if r.get("buyukluk"):
            e["buyukluk"] = r["buyukluk"]
        out[ad] = e
    return out


# ------------------------------------------------------------------ Mechanical kurulumu
# Yüzler alan (±%1) ve en yakın merkezle seçilir; merkezler examples/make_kiyas.py geometrisinden ölçüldü
# (tests/test_kiyas.py cadquery ile doğrular). tip: Fixed / Frictionless / Pressure (MPa) / Force (N, yön ekseni).
SINIR_SARTLARI = {
    "K1_Lame": [
        ("Pressure", (31.831, 31.831, 10.0), 1570.8, 100.0, None),
        ("Frictionless", (75.0, 0.0, 10.0), 1000.0, None, None),
        ("Frictionless", (0.0, 75.0, 10.0), 1000.0, None, None),
        ("Frictionless", (49.515, 49.515, 0.0), 5890.5, None, None),
    ],
    "K2_NAFEMS_LE1": [
        ("Pressure", (2011.926, 1799.414, 50.0), 472057.4, -10.0, None),  # negatif basınç = dışa çekme
        ("Frictionless", (2625.0, 0.0, 50.0), 125000.0, None, None),
        ("Frictionless", (0.0, 1875.0, 50.0), 175000.0, None, None),
        ("Frictionless", (1532.285, 1381.255, 0.0), 5448699.6, None, None),
    ],
    "K3_delikli_levha": [
        ("Frictionless", (0.0, 32.5, 2.5), 175.0, None, None),
        ("Frictionless", (82.5, 0.0, 2.5), 675.0, None, None),
        ("Frictionless", (76.656, 25.45, 0.0), 7323.3, None, None),
        ("Force", (150.0, 25.0, 2.5), 250.0, 12500.0, "x"),          # F/4 (yarım genişlik × yarım kalınlık)
    ],
    "K4_kademeli_mil": [
        ("Frictionless", (12.732, 12.732, 0.0), 706.9, None, None),
        ("Frictionless", (0.0, 12.655, 62.939), 3403.4, None, None),
        ("Frictionless", (12.655, 0.0, 62.939), 3403.4, None, None),
        ("Force", (8.488, 8.488, 140.0), 314.2, 25000.0, "z"),         # F/4 (çeyrek model)
    ],
    "K6_Lame_kure": [
        ("Pressure", (25.0, 25.0, 25.0), 3927.0, 100.0, None),
        ("Frictionless", (0.0, 49.515, 49.515), 5890.5, None, None),
        ("Frictionless", (49.515, 0.0, 49.515), 5890.5, None, None),
        ("Frictionless", (49.515, 49.515, 0.0), 5890.5, None, None),
    ],
    "K7_burulma": [
        ("Fixed", (0.0, 0.0, 0.0), 314.16, None, None),
        ("Moment", (0.0, 0.0, 150.0), 314.16, 100000.0, "z"),
    ],
    "K5_konsol": [
        ("Fixed", (0.0, 5.0, 10.0), 200.0, None, None),
        ("Force", (200.0, 5.0, 10.0), 200.0, -1000.0, "z"),
    ],
    # yatay kolun ucu ankastre, dikey kolun üst yüzüne -x yönünde 1000 N (lbraket_keskin_yuzbilgili.json ile aynı)
    "L_braket_keskin": [
        ("Fixed", (80.0, 15.0, 5.0), 300.0, None, None),
        ("Force", (5.0, 15.0, 70.0), 300.0, -1000.0, "x"),
    ],
    "L_braket_R5": [
        ("Fixed", (80.0, 15.0, 5.0), 300.0, None, None),
        ("Force", (5.0, 15.0, 70.0), 300.0, -1000.0, "x"),
    ],
    "nist_ftc_09": [
        ("Fixed", (0.0, 1.52, -139.7), 376.2, None, None),
        ("Force", (0.0, 1.52, 139.7), 376.2, 5000.0, "z"),
    ],
    "nist_ftc_10": [
        ("Fixed", (10.39, 0.0, -0.18), 6965.0, None, None),
        ("Force", (62.5, 15.93, 0.04), 952.2, -2000.0, "y"),
    ],
    "nist_ftc_06": [
        ("Fixed", (0.0, 0.0, -117.459), 71263.7, None, None),
        ("Force", (-108.585, 50.8, -247.65), 1470.7, -1000.0, 'x'),
    ],
    "nist_ftc_07": [
        ("Fixed", (0.0, -120.65, -0.0), 58017.4, None, None),
        ("Force", (-154.158, 6.563, -0.0), 2727.3, -1000.0, 'x'),
    ],
    "nist_ftc_08": [
        ("Fixed", (15.96, -0.238, 48.26), 36236.8, None, None),
        ("Force", (-155.797, 0.0, 3.556), 1540.4, -1000.0, 'x'),
    ],
    "nist_ftc_11": [
        ("Fixed", (-0.0, 0.0, -1.5), 2313.0, None, None),
        ("Force", (0.0, 0.0, 0.425), 1436.0, -1000.0, 'x'),
    ],
    "nist_ctc_01": [
        ("Fixed", (-1.798, -1.407, 0.0), 222955.4, None, None),
        ("Force", (375.0, 200.0, -50.0), 7071.1, -1000.0, 'x'),
    ],
    "nist_ctc_02": [
        ("Fixed", (-0.0, 357.11, -290.0), 167006.2, None, None),
        ("Force", (296.167, 44.337, 1.172), 4992.0, -1000.0, 'x'),
    ],
    "nist_ctc_04": [
        ("Fixed", (0.0, 366.225, 30.0), 197597.9, None, None),
        ("Force", (-0.0, 780.0, 15.0), 9000.0, -1000.0, 'x'),
    ],
    "nist_ctc_05": [
        ("Fixed", (0.0, -0.0, 0.0), 179886.8, None, None),
        ("Force", (-0.0, 6.629, 279.4), 13511.6, -1000.0, 'x'),
    ],
    # sacın iki yüzü aynı alanlı ve 1,91 mm aralıklı: en yakın merkez doğru yüzü seçer
    "nist_ctc_03": [
        ("Fixed", (-120.65, 458.55, 0.0), 6337.8, None, None),
        ("Fixed", (-120.65, 26.17, 0.0), 6121.0, None, None),
        ("Force", (-119.65, 242.62, 78.11), 80904.6, -1000.0, "z"),
    ],
    "FC_L_plaka": [
        ('Fixed', (-15.442, -4.0, 25.442), 2634.1, None, None),
        ('Force', (0.0, -2.25, 60.0), 70.0, -1000.0, 'x'),
    ],
    "FC_T_plaka": [
        ('Fixed', (0.0, 0.0, 25.752), 2434.1, None, None),
        ('Force', (0.0, -2.0, 60.0), 80.0, -1000.0, 'x'),
    ],
    "FC_kose_braketi_2020": [
        ('Fixed', (8.5, 0.0, 9.726), 279.4, None, None),
        ('Force', (8.5, -20.0, 1.5), 51.0, -1000.0, 'x'),
    ],
    "FC_T8_braket": [
        ('Fixed', (-0.0, -0.0, -14.0), 1020.0, None, None),
        ('Force', (-0.0, -0.0, 16.0), 956.4, -1000.0, 'x'),
    ],
    "FC_SK08_mil_destegi": [
        ('Fixed', (21.0, 0.0, 13.118), 675.3, None, None),
        ('Force', (0.0, -7.0, 3.0), 84.0, -1000.0, 'x'),
    ],
    "FC_SHF08_flans": [
        ('Fixed', (0.0, -0.0, -1.806), 573.0, None, None),
        ('Force', (-14.06, -5.0, -6.453), 86.9, -1000.0, 'x'),
    ],
    "FC_makerbeam_90": [
        ('Fixed', (-7.499, 2.499, 0.0), 371.5, None, None),
        ('Force', (-25.0, 0.0, 0.75), 13.5, -1000.0, 'x'),
    ],
    "FC_makerbeam_T": [
        ('Fixed', (-0.0, 7.498, 0.0), 743.2, None, None),
        ('Force', (15.0, 5.0, 0.75), 28.5, -1000.0, 'x'),
    ],
    "FC_nema17_braket": [
        ('Fixed', (-23.52, 25.0, 0.0), 2068.8, None, None),
        ('Force', (1.5, 25.0, 50.0), 123.5, -1000.0, 'x'),
    ],
    "FC_altigen_kaplin": [
        ('Fixed', (0.0, -0.0, 0.0), 113.3, None, None),
        ('Force', (-0.0, -0.0, 18.0), 65.0, -1000.0, 'x'),
    ],
    "FC_kosebent_L50x50x5": [
        ('Fixed', (0.0, 25.0, 25.0), 2500.0, None, None),
        ('Force', (50.0, 0.75, 25.0), 75.0, -1000.0, 'y'),
    ],
    "FC_kosebent_80x40x6": [
        ('Fixed', (40.0, 0.0, 25.0), 4000.0, None, None),
        ('Force', (1.25, 40.0, 25.0), 125.0, -1000.0, 'x'),
    ],
    "FC_mentese_200": [
        ('Fixed', (109.351, 20.25, 0.0), 8680.4, None, None),
        ('Force', (-55.971, 20.25, 2.25), 409.5, -1000.0, 'x'),
    ],
    "rover_braket": [
        ("Fixed", (59.674, 30.0, 0.0), 6973.02, None, None),
        ("Force", (4.0, 30.0, 70.0), 301.59, 3000.0, "x"),
    ],
    "lug_parca": [
        ("Fixed", (0.0, 0.0, 5.0), 400.0, None, None),
        ("Force", (80.0, 0.0, 5.0), 628.32, 10000.0, "x"),
    ],
    "lug_hatali": [
        ("Fixed", (80.0, 0.0, 5.0), 628.32, None, None),
        ("Force", (0.0, 0.0, 5.0), 400.0, -10000.0, "x"),
    ],
    # plaka_kuvvet.json ile aynı yüzler (merkez orijinde)
    "delikli_plaka": [
        ("Fixed", (-100.0, 0.0, 0.0), 250.0, None, None),
        ("Force", (100.0, 0.0, 0.0), 250.0, 10000.0, "x"),
    ],
}

KURULUM = r'''# feacheck kiyas kurulumu - "feacheck kiyas hazirla" tarafindan uretildi. Mechanical'da:
#   execfile(r"__SELF__")
# Model adi K1_..K5_ ile baslayan kiyas parcasindan olmali (examples/make_kiyas.py). Mevcut mesnet/yukler silinir,
# kiyas sinir sartlari kurulur ve feacheck butonu sessiz (akma = kutuphane, arac yuku yok) calistirilir.
_KD = __DATA__
_A = Model.Analyses[0]
_app = ExtAPI.Application
_old_u = _app.ActiveUnitSystem
_app.ActiveUnitSystem = MechanicalUnitSystem.StandardNMM
_ad = None
_bodies = Model.Geometry.GetChildren(DataModelObjectCategory.Body, True)
# Arayuzsuz kosu vaka adini dogrudan verir: internetten inen STEP'lerde govde adi dosya adini icermeyebilir
# ("Body", "Fusion"; FreeCAD-library 02.12). Model adi govde adindan alindigi icin ilk govde yeniden adlandirilir.
try:
    _ad = FEACHECK_KIYAS_AD if FEACHECK_KIYAS_AD in _KD else None
except NameError:
    _ad = None
if _ad is not None and _bodies and _ad.lower() not in _bodies[0].Name.lower():
    _bodies[0].Name = _ad + "_" + _bodies[0].Name
for _b in _bodies:
    for _k in _KD:
        if _ad is None and _k.lower() in _b.Name.lower():
            _ad = _k
if _ad is None:
    _app.ActiveUnitSystem = _old_u
    raise Exception("Govde adi bir kiyas adi icermiyor (%s). K1_Lame.step vb. dosyayi ice aktar."
                    % ", ".join(sorted(_KD)))
_vm = sum([float(_b.Volume.Value) for _b in _bodies])
_vg = 0.0
for _asm in DataModel.GeoData.Assemblies:
    for _p in _asm.Parts:
        for _gb in _p.Bodies:
            _vg += _gb.Volume
_sc = (_vm / _vg) ** (1.0 / 3.0) if _vg > 0 else 1.0
_faces = []
for _b in _bodies:
    for _f in _b.GetGeoBody().Faces:
        _faces.append((_f.Id, [float(_v) * _sc for _v in _f.Centroid], float(_f.Area) * _sc * _sc))
_edges = []   # kenar yuku (ForceEdge) icin: (Id, orta nokta, uzunluk); duz kenarda orta nokta = uclarin ortalamasi
for _b in _bodies:
    for _e in _b.GetGeoBody().Edges:
        try:
            _cc = [float(_v) * _sc for _v in _e.Centroid]
        except Exception:
            _p0, _p1 = _e.StartVertex, _e.EndVertex
            _cc = [(_p0.X + _p1.X) / 2.0 * _sc, (_p0.Y + _p1.Y) / 2.0 * _sc, (_p0.Z + _p1.Z) / 2.0 * _sc]
        _edges.append((_e.Id, _cc, float(_e.Length) * _sc))


def _pick(c, area):
    best = None
    for fid, cc, aa in _faces:
        if abs(aa - area) > 0.02 * area:   # inc birimli STEP: Mechanical alani %1,1 farkli (NIST FTC-06)
            continue
        d = ((cc[0] - c[0]) ** 2 + (cc[1] - c[1]) ** 2 + (cc[2] - c[2]) ** 2) ** 0.5
        if best is None or d < best[0]:
            best = (d, fid)
    if best is None or best[0] > 0.05 * area ** 0.5 + 0.5:
        raise Exception("Kiyas yuzu bulunamadi: merkez %s, alan %g mm2" % (c, area))
    return best[1]


def _pick_edge(c, length):
    best = None
    for eid, cc, ll in _edges:
        if abs(ll - length) > 0.02 * length:
            continue
        d = ((cc[0] - c[0]) ** 2 + (cc[1] - c[1]) ** 2 + (cc[2] - c[2]) ** 2) ** 0.5
        if best is None or d < best[0]:
            best = (d, eid)
    if best is None or best[0] > 0.05 * length + 0.5:
        raise Exception("Kiyas kenari bulunamadi: orta nokta %s, uzunluk %g mm" % (c, length))
    return best[1]


def _vals(fld, q):
    try:
        fld.Output.SetDiscreteValue(0, q)
    except Exception:
        fld.Output.DiscreteValues = [q]


for _c in list(_A.Children):
    if type(_c).__name__ in ("FixedSupport", "FrictionlessSupport", "Displacement", "Force", "Pressure", "Moment"):
        _c.Delete()
_n = {}
for _tip, _c, _area, _val, _yon in _KD[_ad]:
    _sel = ExtAPI.SelectionManager.CreateSelectionInfo(SelectionTypeEnum.GeometryEntities)
    _sel.Ids = [_pick_edge(_c, _area) if _tip == "ForceEdge" else _pick(_c, _area)]
    if _tip == "Fixed":
        _o = _A.AddFixedSupport()
    elif _tip == "Frictionless":
        _o = _A.AddFrictionlessSupport()
    elif _tip == "Pressure":
        _o = _A.AddPressure()
    elif _tip == "Moment":
        _o = _A.AddMoment()
    else:
        _o = _A.AddForce()
    _o.Location = _sel
    _n[_tip] = _n.get(_tip, 0) + 1
    _o.Name = "Kiyas %s %d" % (_tip, _n[_tip])
    if _tip == "Pressure":
        _vals(_o.Magnitude, Quantity("%g [MPa]" % _val))
    elif _tip in ("Force", "ForceEdge"):
        _o.DefineBy = LoadDefineBy.Components
        for _ax in "xyz":
            _vals(getattr(_o, _ax.upper() + "Component"), Quantity("%g [N]" % (_val if _ax == _yon else 0.0)))
    elif _tip == "Moment":
        _o.DefineBy = LoadDefineBy.Components
        for _ax in "xyz":
            _vals(getattr(_o, _ax.upper() + "Component"), Quantity("%g [N mm]" % (_val if _ax == _yon else 0.0)))
_app.ActiveUnitSystem = _old_u
ExtAPI.DataModel.Tree.Activate([_A])
FEACHECK_SESSIZ = True
FEACHECK_YUK_TIPI = "yok"
if not globals().get("FEACHECK_SADECE_KURULUM"):   # oz test toplu kosusu yalniz sinir sartlarini kurar
    try:
        execfile(r"__BUTTON__")
    finally:
        FEACHECK_SESSIZ = False  # konsol oturumunda kalirsa sonraki normal buton da soru sormadan calisir
        FEACHECK_YUK_TIPI = None
'''


def build_kiyas(home, button) -> "Path":
    """Mechanical kıyas kurulum scriptini yazar (ASCII)."""
    from pathlib import Path

    from cadfea.script_builder import pylit
    p = Path(home) / "feacheck_kiyas.py"
    data = {k: [list(x) for x in v] for k, v in SINIR_SARTLARI.items()}
    src = KURULUM.replace("__DATA__", pylit(data)).replace("__SELF__", str(p)).replace("__BUTTON__", str(button))
    p.write_text(src, encoding="ascii")
    return p


# ------------------------------------------------------------------ hazırlık ve özet
def elhesap_ekle(home) -> list[str]:
    """Eksik kıyas girişlerini kullanıcının elhesap.yaml'ına ekler (var olanlara dokunmaz)."""
    from pathlib import Path

    import yaml

    from .app import load_handcalc
    f = Path(home) / "elhesap.yaml"
    load_handcalc("__yok__", home)  # dosya yoksa yardım metniyle oluşturur
    mevcut = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    yeni = {k: v for k, v in elhesap_girisleri().items() if k not in mevcut}
    if yeni:
        with open(f, "a", encoding="utf-8", newline="\n") as fh:
            fh.write("\n# --- kıyas seti (feacheck kiyas hazirla) ---\n")
            fh.write(yaml.safe_dump(yeni, allow_unicode=True, sort_keys=False, width=200))
    return list(yeni)


def ozet_satirlari(results: list[dict]) -> list[dict]:
    """Her kıyas için en son sonucu referansla karşılaştırır."""
    son = {}
    for r in results:
        for ad in KIYASLAR:
            if ad.lower() in str(r.get("model", "")).lower() and r.get("timestamp", "") >= son.get(ad, {}).get(
                    "timestamp", ""):
                son[ad] = r
    rows = []
    for ad in KIYASLAR:
        ref = referans(ad)
        r = son.get(ad)
        row = {"ad": ad, "aciklama": KIYASLAR[ad]["aciklama"], "ref": ref, "kosuldu": r is not None}
        if r:
            ds = r.get("design_stress") or {}
            fine = ds.get("fine_mesh_mpa")
            gci = ds.get("gci_pct")
            row["buyukluk"] = "vM"
            if ref.get("buyukluk") == "S1" and (r.get("s1_at_design") or {}).get("fine_mpa") is not None:
                fine, row["buyukluk"] = r["s1_at_design"]["fine_mpa"], "S1"   # Kt tanımıyla aynı büyüklük
            row["referans_notu"] = ref.get("referans_notu")
            row.update({"fea": fine, "tasarim": ds.get("value_mpa"), "gci": gci, "karar": ds.get("verdict"),
                        "tekillik": bool((r.get("singularity") or {}).get("detected"))})
            if ref.get("kor"):
                row["kor"] = True
            elif fine is not None and ref["gerilme"] is not None:
                row["hata_pct"] = 100 * (fine - ref["gerilme"]) / ref["gerilme"]
                row["tolerans_ici"] = abs(row["hata_pct"]) <= ref["tol"]
                row["ihtiyatli"] = (ds.get("value_mpa") or fine) >= ref["gerilme"]
                if gci is not None:  # referans sayısal belirsizlik bandında mı?
                    row["bant_ici"] = abs(fine - ref["gerilme"]) <= fine * gci / 100
            elif fine is not None:
                row["tolerans_ici"] = ref["alt"] <= fine <= ref["ust"]
            dq = ((r.get("quantities") or {}).get("max_deformation") or {})
            if ref.get("deformasyon") and dq.get("design_value"):
                row["def_fea"] = dq["design_value"]
                row["def_hata_pct"] = 100 * (dq["design_value"] - ref["deformasyon"]) / ref["deformasyon"]
        rows.append(row)
    return rows


def ozet_md(rows: list[dict]) -> str:
    n = lambda v, d=1: "–" if v is None else f"{v:.{d}f}".replace(".", ",")  # noqa: E731
    out = ["| Vaka | Referans [MPa] | FEA ince mesh [MPa] | Büyüklük | Fark | GCI | Tolerans | Deformasyon farkı |",
           "|---|---|---|---|---|---|---|---|"]
    notes = []
    for r in rows:
        ref = r["ref"]
        rv = (n(ref["gerilme"]) if ref["gerilme"] is not None else "yok (kör)" if ref.get("kor")
              else f"{n(ref['alt'])}–{n(ref['ust'])}")
        if not r["kosuldu"]:
            out.append(f"| {r['ad']} | {rv} | koşulmadı | | | | | |")
            continue
        fark = f"%{n(r.get('hata_pct'))}" if "hata_pct" in r else ("kör test" if r.get("kor") else "aralık")
        tol = "–" if r.get("kor") else "✓" if r.get("tolerans_ici") else "✗"
        if not r.get("tolerans_ici") and r.get("referans_notu"):
            tol += " †"
            notes.append(f"† {r['ad']}: {r['referans_notu']}")
        dfk = f"%{n(r['def_hata_pct'], 2)}" if "def_hata_pct" in r else "–"
        out.append(f"| {r['ad']} | {rv} | {n(r['fea'])} | {r.get('buyukluk', 'vM')} | {fark} | %{n(r['gci'], 2)} | {tol} "
                   f"| {dfk} |")
    return "\n".join(out + ([""] + notes if notes else []))


def hazirla(home) -> list[str]:
    """STEP dosyaları (cadquery varsa), elhesap girişleri ve Mechanical kurulum scripti."""
    import importlib.util
    from pathlib import Path
    home = Path(home)
    msg = []
    gen = Path(__file__).resolve().parents[1] / "examples" / "make_kiyas.py"
    try:
        spec = importlib.util.spec_from_file_location("make_kiyas", gen)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.main(["--out", str(home / "parts")])
        msg.append(f"STEP dosyaları: {home / 'parts'}")
    except (ImportError, FileNotFoundError, OSError) as e:
        msg.append(f"STEP üretilemedi ({e}); cadquery kurulu ortamda examples/make_kiyas.py çalıştır.")
    eklenen = elhesap_ekle(home)
    msg.append("elhesap.yaml: " + (", ".join(eklenen) + " eklendi" if eklenen else "girişler zaten var"))
    p = build_kiyas(home, home / "feacheck_button.py")
    msg.append(f'Mechanical: her kıyas parçasında  execfile(r"{p}")')
    return msg


# ------------------------------------------------------------------ arayüzsüz toplu koşu (regresyon)
BATCH_DRIVER = r'''# feacheck kiyas toplu kosusu (arayuzsuz Mechanical, AnsysWBU -b) - "feacheck kiyas batch" uretir.
import traceback
LOG = r"__LOG__"
_lines = []


def _log(m):
    _lines.append(str(m))
    f = open(LOG, "w")
    f.write("\n".join(_lines))
    f.close()


try:
    gi = Model.GeometryImportGroup.AddGeometryImport()
    fmt = Ansys.Mechanical.DataModel.Enums.GeometryImportPreference.Format.Automatic
    pref = Ansys.ACT.Mechanical.Utilities.GeometryImportPreferences()
    pref.ProcessNamedSelections = True
    gi.Import(r"__STEP__", fmt, pref)
    Model.AddStaticStructuralAnalysis()
    _log("hazir: %s" % [b.Name for b in Model.Geometry.GetChildren(DataModelObjectCategory.Body, True)])
    FEACHECK_BATCH = True
    FEACHECK_KIYAS_AD = "__AD__"
    execfile(r"__KIYAS__")
    _log("ok=%s" % R.get("ok"))
    _log("hatalar=%s" % R.get("errors"))
    if R.get("traceback"):
        _log(R["traceback"])
except Exception:
    _log("HATA " + traceback.format_exc())
'''


def find_mechanical() -> "Path | None":
    """Kurulu en yeni Ansys sürümündeki AnsysWBU.exe (Mechanical)."""
    from pathlib import Path
    base = Path(r"C:\Program Files\ANSYS Inc")
    cands = sorted(base.glob("v*/aisol/Bin/winx64/AnsysWBU.exe"), reverse=True) if base.is_dir() else []
    return cands[0] if cands else None


def batch(home, names: list[str] | None = None, exe=None, timeout_s: int = 1800) -> list[dict]:
    """Kıyasları arayüzsüz Mechanical'da sırayla koşar (her biri ayrı süreç). Dönüş: [{ad, ok, sure_s, log}].

    Model değişmez (her koşu STEP'ten sıfırdan kurulur); sonuçlar normal kayıt deposuna gider, `kiyas ozet` okur."""
    import subprocess
    import time
    from pathlib import Path
    home = Path(home)
    exe = Path(exe) if exe else find_mechanical()
    if exe is None or not exe.exists():
        raise FileNotFoundError("AnsysWBU.exe bulunamadı (Ansys Mechanical kurulu değil mi?)")
    kiyas_py = build_kiyas(home, home / "feacheck_button.py")
    elhesap_ekle(home)  # yeni eklenen kıyasların referansları
    work = home / "batch"
    work.mkdir(exist_ok=True)
    out = []
    for ad in names or list(KIYASLAR):
        step = home / "parts" / f"{ad}.step"
        if not step.exists():
            out.append({"ad": ad, "ok": False, "sure_s": 0.0, "log": f"STEP yok: {step} (önce 'feacheck kiyas hazirla')"})
            continue
        log = work / f"{ad}.log"
        log.unlink(missing_ok=True)
        drv = work / f"{ad}_surucu.py"
        drv.write_text(BATCH_DRIVER.replace("__LOG__", str(log)).replace("__STEP__", str(step)).replace("__AD__", ad)
                       .replace("__KIYAS__", str(kiyas_py)), encoding="ascii")
        t0 = time.time()
        try:
            subprocess.run([str(exe), "-DSApplet", "-AppModeMech", "-nosplash", "-notabctrl", "-b", "-script",
                            str(drv)], timeout=timeout_s, capture_output=True)
        except subprocess.TimeoutExpired:
            pass
        text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else "günlük yazılmadı"
        out.append({"ad": ad, "ok": "ok=True" in text, "sure_s": round(time.time() - t0, 1), "log": text})
    return out


OZTEST_DRIVER_TAIL = r'''
try:
    FEACHECK_SADECE_KURULUM = True
    execfile(r"__KIYAS__")
    FEACHECK_SADECE_KURULUM = False
    FEACHECK_BATCH = True
    execfile(r"__OZTEST__")
    _log("ok=True")
    _log("katalog=%s" % R.get("katalog_dir"))
    for _s in R.get("katalog_ozet") or []:
        _log(_s)
except Exception:
    _log("HATA " + traceback.format_exc())
'''


def batch_oztest(home, names: list[str], exe=None, timeout_s: int = 3600) -> list[dict]:
    """Öz test kataloğunu (bilerek bozulmuş kurulumlar) kıyas parçalarında arayüzsüz koşar."""
    import subprocess
    import time
    from pathlib import Path
    home = Path(home)
    exe = Path(exe) if exe else find_mechanical()
    if exe is None or not exe.exists():
        raise FileNotFoundError("AnsysWBU.exe bulunamadı")
    kiyas_py = build_kiyas(home, home / "feacheck_button.py")
    work = home / "batch"
    work.mkdir(exist_ok=True)
    head = BATCH_DRIVER[:BATCH_DRIVER.index("    FEACHECK_BATCH = True")]
    head = head[:head.rindex("try:")]
    setup = BATCH_DRIVER[BATCH_DRIVER.index("try:"):BATCH_DRIVER.index("    FEACHECK_BATCH = True")]
    setup = setup.replace("try:\n", "", 1)
    out = []
    for ad in names:
        step = home / "parts" / f"{ad}.step"
        log = work / f"oztest_{ad}.log"
        log.unlink(missing_ok=True)
        drv = work / f"oztest_{ad}_surucu.py"
        src = (head + "try:\n" + setup + "except Exception:\n    _log(\"HATA kurulum \" + traceback.format_exc())\n"
               + OZTEST_DRIVER_TAIL)
        drv.write_text(src.replace("__LOG__", str(log)).replace("__STEP__", str(step)).replace("__AD__", ad)
                       .replace("__KIYAS__", str(kiyas_py)).replace("__OZTEST__", str(home / "feacheck_oztest.py")),
                       encoding="ascii")
        t0 = time.time()
        try:
            subprocess.run([str(exe), "-DSApplet", "-AppModeMech", "-nosplash", "-notabctrl", "-b", "-script",
                            str(drv)], timeout=timeout_s, capture_output=True)
        except subprocess.TimeoutExpired:
            pass
        text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else "günlük yazılmadı"
        out.append({"ad": ad, "ok": "ok=True" in text, "sure_s": round(time.time() - t0, 1), "log": text})
    return out


def buyukluk(key: str | None) -> str | None:
    """Kıyas referansının tanımlandığı büyüklük (S1 / vM). Eski elhesap.yaml girişlerinde alan yoksa kullanılır."""
    for ad in KIYASLAR:
        if key and ad.lower() == str(key).lower():
            return referans(ad).get("buyukluk")
    return None
