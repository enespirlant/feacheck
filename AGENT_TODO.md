# feacheck — Ajan görev listesi

**Amaç:** Ansys Mechanical'da kurulmuş bir statik analizin sonucuna ne kadar güvenilebileceğini
(mesh yakınsaması/GCI, tekillik ayrımı, sınır şartı denetimi) otomatik ölçen araç; ilk hedef
kullanıcının kendi rover/İKA parçalarında güvenle kullanılabilmesi.

## Sonraki oturum planı (kullanıcıyla 15.11 kararlaştırıldı)
1. Genel güncelleme/geliştirme: R5 koşusunun ham JSON'u ile bugünkü yenilikleri doğrula (4. seviyeler,
   mesnet başına tepki, yüzey tipi, yeni rapor); çıkan hataları düzelt.
2. Güvenilirliği yükselt: katalog 7 ve 8 (ve mümkünse 1–3, 9) Ansys koşuları → gerçek fixture'lar, iç kuvvet
   eşiğinin ayarı; rover parçası pilotu (yük + el hesabı + feacheck).
3. Projeyi bitir: GitHub deposu, README son hali, demo, sınırlamalar; LinkedIn ilk paylaşım metni.
4. Kullanıcıya baştan sona anlatım: her modül ve her kararın nedeni (GCI, p kırpma, tekillik sınıflandırması,
   dışlama bölgesi, radyus serisi, karar izi), mülakat sorularına hazırlık.

Kullanıcının getireceği: R5 koşusu ham JSON'u (inbox), katalog 7/8 koşuları, rover parçası (STEP + araç kütlesi,
teker çapı, motor torku, bağlantı şekli).

## R5 4 seviyeli gerçek koşu (15.11 22:25) sonrası
- [x] Ansys'te doğrulandı: yüzey tipi okuma, mesnet başına tepki, eleman derecesi, radyus 4. seviye, yeni rapor.
- [x] HATA DÜZELTİLDİ: 'küçük değişim' kuralı aynı yönde büyüyen adımları (1,0 → 2,4 → 4,4 MPa) gürültü sayıp
      R5'i 'güvenilir 181,9' diyordu. Artık hızlanan artış reddediliyor; R5 = yakınsamadı, gösterge 186,2.
      README ve demo rapor düzeltildi.
- [x] Radyus serisinde hacim büyüme oranı 1,2. 22:34 koşusunda ETKİSİZ çıktı (adaptive sizing açıkken yok sayılıyor;
      düğüm sayıları birebir aynı). Düzeltme: seri boyunca UseAdaptiveSizing = False, değerler geri okunuyor. ANSYS'TE DENENMEDİ.
- [x] R5 23:04: adaptive sizing kapalı + büyüme 1,2 ile mesh değişti, seri yakınsadı (179,8 → 182,0 → 183,6), p = 0,70.
      p < 1 → Fs = 3 kuralı eklendi; GCI ≤ 2×eşik ise düşük güvenle bandın üstü (198,3 MPa) tasarım değeri.

## 15.11 akşam (kullanıcı yokken)
- [x] GCI, Celik vd. 2008 Tablo 1 çözülmüş örneğiyle birebir doğrulandı; e_ext eklendi.
- [x] El hesabı modülü handcalc.py + elhesap.yaml + rapor karşılaştırması (cetvelde aralık bandı, kontrol satırı, bölüm).
- [ ] Rover pilotunda handcalc ile yük/el hesabı birlikte. (arac.yaml + otomatik araç yükü kıyası hazır; kullanıcı arac.yaml'ı dolduracak. Gerilme el hesabı parçaya özgü, elhesap.yaml)

## 17.11 gece
- [x] 16.11 R5 tekrarı: 15.11 koşusuyla birebir aynı → tekrarlanabilirlik testi.
- [x] Düz `pytest` yeşil (cadquery yoksa atlanır), GitHub Actions (ubuntu+windows, py3.10/3.12).
- [x] Montaj bağlantıları: şablon temas/mafsal/kiriş + gövde sayısı okuyor (ANSYS'TE DENENMEDİ); analiz: bağsız gövde,
      bonded, doğrusal olmayan temas, tepe temas yüzü yakınında; rapor tablosu; katalog 13–14.

## 17.11 gece (2. çalıştırma)
- [x] Öz test düğmesi (feacheck_oztest.py + feacheck katalog): 6 vaka, model her vakadan sonra geri alınır. ANSYS'TE DENENMEDİ.
- [x] Sürüm 0.2.0, CHANGELOG, docs/KULLANIM.md, --version.
- [x] docs/NASIL_CALISIR.md (öğrenme rehberi + kendini sına + 60 sn anlatım).
- [x] Büyüme üssü göstergesi karar mantığıyla uyumlu hale getirildi.

## Kullanıcıya sorulacak
- GitHub: depo herkese açık mı, kim gönderecek? Lisans (önerilen MIT).
- Rover pilotu için parça + yükler.

## Görevler (öncelik sırasıyla)

- [x] 1. Yanlış adlandırılmış `_v2` fixture'larını doğru adla kopyala ve golden teste bağla
      (`lbraket_r5_v2.json` aslında keskin köşe, `lbraket_keskin_v2.json` aslında R5)
- [x] 2. Radyus yüzüne otomatik yerel sıklaştırma: maksimum radyustaysa ve radyusta < 8 eleman varsa
      o yüze R/4 → R/6 → R/9 boyutlarıyla ek seri; analizde bu seriden tasarım gerilmesi; raporda gösterim
- [x] 3. Dışlama bölgesi: Lc/2 yerine mesnet/yük yüz alanına bağlı (√A, alt sınır 2·h0, üst sınır Lc/2)
- [x] 4. R5 el hesabı: birebir abak yok; alt sınır omuz radyusu Kt≈1,27 → ~168 MPa, üst sınır Winkler eğri kiriş → ~201 MPa; FEA 182–186 arada
- [x] 5. Radyus serisi için R1 / R2 L-braket STEP dosyaları (examples/make_lbraket.py; parts/ altına yazıldı). Ansys koşusu kullanıcıda
- [x] 6. Eleman derecesi kontrolü (Element Order = Linear ise uyarı)
- [x] 7. Kalınlık boyunca eleman sayısı uyarısı (t_eff / h_ince < 2)
- [x] 8. Mesnet başına tepki + iç kuvvet oranı Σ|R_i| / |ΣR_i| (aşırı kısıtlama uyarısı)
- [x] 9. Silindirik yüze Fixed Support uyarısı (ön kontrol)
- [x] 10. Hata kataloğu: `docs/HATA_KATALOGU.md` (12 vaka + yakalanamayanlar); Ansys koşuları kullanıcıda
- [x] 11. `feacheck converge` (PyMechanical yolu) boyutları kendisi hesaplıyor: kalınlık sınırı (2V/A) ve
      ayarlar.yaml orada uygulanmıyor; şablonun kendi hesabına bırakılmalı
- [x] 12. Radyus serisi gerçek veriyle gelince sentetik fixture'ların yanına gerçek golden test ekle

## Gece planı (26.11, kullanıcı uyurken; push/LinkedIn yok)
- [x] K6: Lamé kalın küre: 171,24 / 171,43 MPa (%−0,11); iki hata buldu (küçük değişim tabanı, boy kontrolü)
- [x] K4 bağımsız 2B eksenel simetrik: S1 168,2 / vM 152,5 (3B ile ±%0,1). Farkın kaynağı (Peterson eğrisi mi, tanım mı) kesinleşmedi
- [x] Kendi ürettiğim kulak parçası: doğru ve deliğe Fixed kurulumu; ikisinde de beklenen davranış
- [x] Belgelerde sayı tutarlılığı (9 kıyas 8/9, 12 kör test, 178 test)

- [ ] K4 farkının kaynağı: Peterson 3./4. baskı (Pilkey) güncel tablo değeri ya da tam yayınlanmış FEA tablosu (kullanıcı kitaba erişebilirse)
- [x] NIST CTC-03 kör testi (elle kurulum; kalınlık < 1 eleman → şüpheli kuralını doğurdu)

## Arayüz (25.11, kullanıcı seçti: önce Ansys penceresi, sonra panel; el hesabı yerine hazır şablonlar)
- [x] Hazır el hesabı şablonları (sablonlar.py)
- [x] Ansys içi giriş penceresi (pencere.py), model başına hafıza
- [x] Pencereyi Mechanical'da dene (kullanıcı 25.11 K3'te koştu; simetri doldurma düzeltildi)
- [x] Masaüstü kontrol paneli: geçmiş koşular, rapor açma, iki koşuyu karşılaştırma (ayar düzenleme yok: pencere yapıyor)
- [x] LSR (Eça & Hoekstra 2014) ikinci belirsizlik tahmini

## Yol haritası (21.11, kullanıcının 70 maddelik listesinden seçilen sıra)
- [x] #21 belirsizlik bütçesi, #27 yorulma ön değerlendirmesi, #38 varsayılan malzeme uyarısı
- [ ] Shigley f kesri eğri uydurmasını kitaptaki şekille teyit et (`fatigue.f_fraction`)
- [ ] #53 radyus önerisi (keskin köşe bulununca Kt eğrisinden R önerisi; geometri tipi bilinmeli)
- [ ] #65 raporu ASME V&V 10 / NASA-STD-7009 kontrol listesine eşle (standart metni elde olmadan yazılmamalı)
- [x] #10 Structural Error sonucu (ZZ; 25.11 arayüzsüz koşularla doğrulandı)
- [ ] #8 CalculiX ile çapraz kontrol (K1–K5 aynı parçalar)
- [ ] #62 kodu modüllere ayırma (mech_converge 974 satır)

## Kullanıcıya sorulacak / kullanıcının yapacağı
- **25.11 akşam (kullanıcının yapacakları):**
  1. GitHub'a gönderme (push) onayı: 0.3.0 ve sonrası yerelde commit'li, gönderilmedi.
  2. LinkedIn taslağını (`docs/LINKEDIN_TASLAK.md`) okuyup onayla; yayınlamayı kendin yap.
  3. Ansys'te bir kez gerçek bir parçayla (rover/İKA) düğmeye bas: pencere, şablon, panel uçtan uca.
  4. GrabCAD kör testi: indirilecek parça(lar)ı sen seç (dosya indirmek onay gerektiriyor); `parts/` altına koy,
     sınır şartlarını söyle, `feacheck kiyas batch` benzeri koşuyu ben kurayım.
  5. `rover_girdi.yaml` ve eski `_v2` fixture'larını silme izni.
- **Araçta açık kalanlar:** Shigley f-kesri eğri uydurmasının kitap tablosuyla kontrolü; sınır şartı tekilliklerinin
  kuramsal üsleri; NAFEMS LE10.
- **Kıyas seti (18.11):** `%USERPROFILE%\feacheck\parts\K1..K5_*.step` için her birinde: Workbench'te Static
  Structural → Geometry'ye STEP'i ver → Mechanical'ı aç → `execfile(r"%USERPROFILE%\feacheck\feacheck_kiyas.py")`.
  Bitince `feacheck kiyas ozet`. Sonuçlar `docs/DOGRULAMA.md` §4.3'e ve golden testlere işlenecek.
- Sonraki doğrulama adımları (önerilir, sırayla): NAFEMS LE10 (nokta değeri okuma gerekir), deneysel geçerleme
  (gerinim ölçerli basit parça), farklı eleman tipleri (hex vs tet) karşılaştırması.
- ~~Ansys'te yapılacak~~ (15.11 yapıldı, sonuç PROGRESS.md'de): `L_braket_R5.step` ile butona bas (sınır şartları
  TALIMAT'taki gibi). Beklenen: global seri "çözünürlük yetersiz", ardından otomatik radyus serisi
  (yerel h ≈ 1,25 → 0,83 → 0,56 mm, radyusta 6 → 9 → 14 eleman). Rozet "GÜVENİLİR · RADYUS YEREL
  SIKLAŞTIRMAYLA ÇÖZÜLDÜ" olmalı. Ham JSON'u (`<veri klasörü>\inbox\raw_*.json`) bana ver.
- Eski `_v2` fixture adları ters (silme izni olmadığı için silinmedi); istersen elle silebilirsin.
- [x] 14. İngilizce README (README.en.md) + Türkçe README'de L-braket satırları
- [x] 15. Demo: örnek HTML raporları (keskin köşe + R5) examples/ altına, README'ye ekran görüntüsü
- [x] 13. Radyus serisinde 4. seviye seçeneği (küçük değişimde yön belirsizse bir adım daha çöz)
