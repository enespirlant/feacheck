# feacheck: Ansys Mechanical için otomatik FEA çözüm doğrulama

[![tests](https://github.com/enespirlant/feacheck/actions/workflows/tests.yml/badge.svg)](https://github.com/enespirlant/feacheck/actions/workflows/tests.yml)

> "Bu FEA sonucuna güvenebilir miyim?" sorusunu tek düğmeyle, ölçülmüş bir belirsizlik ve gerekçeli bir kararla
> cevaplar. (English: [README.en.md](README.en.md))

Ansys Mechanical'da modelini her zamanki gibi kurarsın (geometri, malzeme, mesnet, yük). feacheck düğmesine
basınca araç modeli değiştirmeden sistematik bir mesh serisi çözer ve tek sayfalık bir rapor verir: tepe gerilmesi
**gerçek mi yoksa sayısal bir yapay sonuç mu** (tekillik), sonucun **mesh kaynaklı belirsizliği yüzde kaç**,
tasarımda **hangi değeri** kullanmalısın ve kurulumda **hangi hatalar** var.

| | |
|---|---|
| **8 / 8** kıyas problemi toleransın içinde, en büyük sapma **%3,2** | Lamé, NAFEMS LE1, delikli levha, kademeli mil, konsol kiriş, L-braket (keskin köşe, R5), tam modelli delikli plaka |
| **3 bağımsız** sayısal belirsizlik tahmini ve çapraz kontrol | GCI (Celik 2008), en küçük kareler (Eça & Hoekstra 2014), ZZ enerji normu (Zienkiewicz & Zhu 1987). Delikli plakada GCI %0,19 ile gerçek hatayı (%1,7) kaçırdı; LSR'nin h→0 değeri 125,33 MPa, Peterson 125,32 MPa |
| **~30 dk → 34 s** | 116 bin düğümlü dört seviyeli koşu; Mechanical konsolunun satır izleme kipi kapatılarak |
| **Arayüzsüz regresyon** | `feacheck kiyas batch`: sekiz kıyası STEP'ten kurup Mechanical'da `-b` kipinde koşar; `kiyas oztest` öz test kataloğunu koşar |
| **152** birim testi | karar mantığı Ansys olmadan sınanır; yayımlanmış örnekler (Celik Tablo 1, ITTC) yeniden üretilir |

![K3 raporu](docs/gorseller/rapor_k3.png)

## Ne yapar

| Kontrol | Nasıl |
|---|---|
| **Mesh yakınsaması** | 3–4 seviye, r ≈ 1,5, öğrenci lisansının 128 bin düğüm sınırı içinde. GCI + Richardson ekstrapolasyonu; 4+ seviyede en küçük kareler (LSR) ile ikinci tahmin; Structural Error ile enerji normu hata hızı |
| **Tekillik ayrımı** | Tepe gerilmesinin büyüme üssü σ ∝ h^−q ölçülür, tepenin bulunduğu yüz okunur: keskin kenar / sınır şartı kenarı → tekillik (reddedilir), silindirik yüz → çözülmemiş radyus (yarıçapa göre yerel sıklaştırma ile çözülür) |
| **Tasarım gerilmesi** | Karar zinciri: global maksimum → sabit nokta (probe) → dışlama bölgesi dışı; her adımın gerekçesi raporda |
| **Kurulum denetimi** | Kuvvet dengesi (sürtünmesiz mesnette normal izdüşümü), aşırı kısıtlama, mesh kalitesi, kalınlık boyunca eleman sayısı, lineer eleman, varsayılan malzeme, büyük deformasyon, akma aşımı |
| **El hesabı** | 10 hazır şablon (delikli levha, kademeli mil çekme/eğilme/burulma, kiriş, Lamé…); Peterson ve Roark eğri uydurmaları geçerlilik aralığı kontrolüyle |
| **Belirsizlik bütçesi** | Mesh + yük + akma + E toleransları (RSS, ASME V&V 20 yaklaşımı) |
| **Yorulma ön değerlendirmesi** | Shigley: Marin katsayıları, Goodman, Basquin; GCI bandının ömre yansıması |
| **Panel** | Tüm koşular tek sayfada: arama, sıralama, iki koşu karşılaştırması, model başına eğilim |

## Nasıl kullanılır

1. Mechanical'da modelini kur, ağaçta analizine tıkla, feacheck düğmesine bas.
2. **Kontrol ayarları penceresi** açılır: akma dayanımı malzemeden dolu gelir; el hesabı, toleranslar ve yorulma
   isteğe bağlıdır. Çoğu zaman doğrudan "Kontrolü başlat".
3. Rapor tarayıcıda açılır. Masaüstündeki **feacheck paneli** tüm geçmiş koşuları gösterir.

Ayrıntılı kullanım: [docs/KULLANIM.md](docs/KULLANIM.md)

## Doğrulama

Ansys 2024 R1. Geometriler betikle üretildi, araç hiçbir ayar değiştirilmeden çalıştırıldı.

| Vaka | Referans [MPa] | feacheck [MPa] | Fark | GCI |
|---|---|---|---|---|
| K1 Lamé kalın silindir | 233,3 (tam çözüm) | 233,16 | %−0,06 | %0,08 |
| K2 NAFEMS LE1 | 92,7 (hedef) | 92,69 | %−0,01 | %0,10 |
| K3 delikli levha | 167,6 (Peterson Kt) | 169,2 | %+1,0 | %2,85 (LSR %1,0) |
| K4 kademeli mil | 148,0 (Roark Kt) | 152,7 (radyus serisi) | %+3,2 | %0,03 |
| K5 konsol kiriş | 278,2 (x = 14,6 mm'de kiriş teorisi) | 278,1 | %−0,03 | %0,36 |
| L-braket keskin köşe | 133,3 (kiriş teorisi, köşeden uzakta) | 133,7 | %+0,3 | %0,05 |
| L-braket R5 | 168–201 (Peterson Kt / Winkler) | 183,6 (radyus serisi) | aralıkta | %8,0 |
| Delikli plaka, tam model, bir uç ankastre | 125,3 (Peterson Kt) | 127,4 | %+1,7 | %0,19 |

K5'te ankastre kenardaki tepe 313 → 356 → 406 → 461 MPa büyüdü (sabit q ≈ 0,37); araç bunu sınır şartı tekilliği
olarak ayırdı ve değeri dışlama bölgesinin dışından aldı. Keskin köşeli L-brakette ölçülen q = 0,497, Williams'ın
90° köşe değeri 0,455. ZZ enerji hatasının azalma hızı bağımsız bir çapraz kontrol veriyor: düzgün vakalarda
k = 2,7–3,2, çözülmemiş radyusta (K4 global) 1,2, ankastre tekilliğinde (K5) 0,95, keskin köşede 0,68 (kuram 0,545). Sekiz kıyas `feacheck kiyas batch`
ile arayüzsüz Mechanical'da tek komutla yeniden koşulur (~5 dk). Kıyas ve öz test çalışması araçta beş hata buldu ve düzeltildi.
**GCI'nin iyimser kaldığı vaka.** Tam modelli delikli plakada GCI son üç seviyeden p = 3,8 bulup belirsizliği %0,19'a indirdi; gerçek hata %1,7. Dört seviyenin hepsine uydurulan LSR'nin h→0 değeri 125,33 MPa, Peterson 125,32 MPa. Çapraz kontrol bunu yakalar, güveni düşürür ve LSR bandını kullanır:

![delikli plaka çapraz kontrol](docs/gorseller/rapor_plaka.png)

Ayrıntı: [docs/DOGRULAMA.md](docs/DOGRULAMA.md) · Öz test kataloğu: [docs/HATA_KATALOGU.md](docs/HATA_KATALOGU.md)

## Panel

Tüm koşular tek sayfada; iki koşuyu yan yana karşılaştırma ve model başına eğilim:

![panel](docs/gorseller/panel.png)

## Örnek raporlar

| Keskin köşe (tekillik ayrıldı, köşe hariç 133,7 MPa) | R5 radyus (yerel sıklaştırmayla yakınsadı) |
|---|---|
| ![keskin köşe](examples/reports/lbraket_keskin_kose.png) | ![R5](examples/reports/lbraket_r5_radyus.png) |

## Belgeler

- [docs/MAKALE.md](docs/MAKALE.md): teknik rapor (yöntem, doğrulama, performans, sınırlar, kaynakça)
- [docs/NASIL_CALISIR.md](docs/NASIL_CALISIR.md): yöntemin adım adım anlatımı ve formüller
- [docs/KULLANIM.md](docs/KULLANIM.md): kurulum, pencere, rapor okuma, el hesabı, ayarlar
- [CHANGELOG.md](CHANGELOG.md)

## Kurulum (Windows)

```
conda create -n cadfea python=3.12 -y
conda activate cadfea
pip install -e .
feacheck setup
```

`feacheck setup`, Mechanical'a yapıştırılacak tek satırı ve masaüstü kısayollarını üretir:

```
execfile(r"C:\Users\<kullanıcı>\feacheck\feacheck_button.py")
```

Düğme her çalıştığında en güncel kodu kendisi üretir. Kıyas seti: `feacheck kiyas hazirla`.

## Mimari

```
Mechanical (IronPython 2.7)                      CPython 3.12
┌───────────────────────────────┐  raw.json  ┌─────────────────────────────────────┐
│ giriş penceresi (WinForms)     │ ─────────► │ analysis.py  karar mantığı, tekillik │
│ mesh serisi → çözüm → okuma    │            │ gci.py / lsr.py  belirsizlik         │
│ tepkiler, yüz tipleri, SERR    │            │ sablonlar.py / handcalc.py  el hesabı│
└───────────────────────────────┘            │ uncertainty.py / fatigue.py          │
                                             │ report.py → HTML,  panel.py → panel  │
                                             └─────────────────────────────────────┘
```

Karar mantığı Mechanical dışında olduğu için Ansys açmadan test edilir.

## Sınırlar

Doğrusal statik, izotrop malzeme. Temas doğrusal olmayanlığı ve plastisite kapsam dışı. Araç *doğrulama*
yapar (denklem bu mesh'te doğru çözüldü mü); modelin gerçek parçayı temsil edip etmediğini (*geçerleme*) ölçmez.

## Lisans

MIT, bkz. [LICENSE](LICENSE). Mühendislik kararı için tek başına yeterli değildir.
