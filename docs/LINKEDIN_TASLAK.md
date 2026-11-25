# LinkedIn ilk paylaşım taslağı (onay bekliyor, yayınlanmadı)

Ansys'te bir analiz çözdün, renkli bir gerilme haritası çıktı. O en yüksek değere ne kadar güvenebilirsin?

Bu soruyu otomatik cevaplayan bir araç geliştirdim: **feacheck**. Ansys Mechanical içinde tek düğmeyle çalışıyor,
modeli değiştirmeden bir mesh serisi çözüyor ve tek sayfalık bir doğrulama raporu veriyor:

- Sonucun mesh kaynaklı belirsizliğini üç bağımsız yöntemle ölçüyor: GCI (Celik 2008), en küçük kareler
  (Eça & Hoekstra 2014) ve Zienkiewicz–Zhu enerji normu hatası
- Mesnet kenarındaki ya da keskin köşedeki sahte (tekil) tepeyi gerçek gerilme yığılmasından ayırıyor; radyusları
  yerel sıklaştırmayla kendisi çözüyor
- Sonucu hazır el hesabı şablonlarıyla (Peterson, Roark, Lamé…) karşılaştırıyor
- Kurulumu denetliyor: eksik mesnet, aşırı kısıtlama, lineer eleman, kalınlık boyunca tek eleman, varsayılan malzeme

Sekiz kıyas probleminde (Lamé silindiri, NAFEMS LE1, iki delikli levha, kademeli mil, konsol kiriş, iki L-braket)
yedisi toleransın içinde. Sekizincisi daha ilginç: mil omzunda mesh'ten bağımsız FEA değeri klasik Peterson
eğrisinin %13,7 üstünde çıktı. Önce %3,2 ile "geçiyordu", çünkü von Mises'i kıyaslıyordum; Kt ise en büyük asal
gerilmeye göre tanımlı. Literatürde bu eğrilerin FEA'ya göre %24'e kadar düşük kalabildiği raporlanmış. Konsolda ankastre kenardaki tepe her incelmede büyüdü (313 → 461 MPa);
araç bunu tekillik olarak ayırıp tasarım değerini o bölgenin dışından aldı: kiriş teorisiyle fark %0,03.

İki ders:
1. Yakınsama zayıfsa (p düşükse) araç belirsizlik payını (Fs = 3) büyütüyor ve güveni "düşük" işaretliyor.
   Güvenilir olmayan bir sonucu güvenilir göstermemek işin en önemli kısmıydı.
2. Kıyas çalışması aracın kendi hatalarını buldu (sürtünmesiz mesnet tepkisinin iki kez sayılması gibi). Doğrulama
   aracını da doğrulamak gerekiyor.

Bir de performans notu: Mechanical'ın betik konsolu her Python satırını izliyor; bunu koşu süresince kapatınca
116 bin düğümlü dört seviyeli kontrol 30 dakikadan 34 saniyeye indi. Şimdi sekiz kıyas arayüzsüz Mechanical'da tek
komutla yeniden koşuluyor (~5 dakika).

İKA ve rover parçalarımda kullanmak için başladım; MIT lisansıyla açık:
https://github.com/enespirlant/feacheck

#FEA #Ansys #MechanicalEngineering #Python #Verification
