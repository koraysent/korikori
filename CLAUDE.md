# Korikori: çocuk çizgi dizisi

Kullanıcıyla Türkçe konuş. Bu dosya, bulutta başlayan sohbetin devir notudur.

## Kullanıcının istedikleri
- YouTube için çizgi dizi; ayrıca Shorts ve Instagram gönderileri.
- Hedef kitle 4-6 yaş. Hem biraz eğitici hem komik.
- Diyaloglar konuya göre mantıklı, akıcı ve tekrarsız olmalı. Her bölümün hikâyesi özgün olmalı.
- Mümkünse her bölüm Türkçe, İngilizce ve Almanca.
- Herkesin yaptığı yapay zekâ videolarına benzemesin. Gerekirse karakterler Blender veya Unreal'da yapılabilir.
- Kredi kullanımı mantıklı olmalı.
- Stil onaylandı: C, ahşap oyuncak görünümü, Blender'da.
- Kori ve İlo her bölümde kısa da olsa yer almalı (denemelerde şart değil).
- Çalışma dosyaları kullanıcının bilgisayarındaki seçili klasörde dursun; oradaki Blender kullanılabilir.
- Karakterler: Duru ve Efe (kardeş, ana karakterler), Kori (tatlı salyangoz), İlo (tatlı kuş).
  Arkadaşlar, ebeveynler, bakkal, market, berber, öğretmen, muhtar, kasap vb. hikâyeye göre eklenir.

## Öneriler (kullanıcı henüz ONAYLAMADI)
- Saniyede 12 kare.
- Kişilikler: Duru (6) meraklı ve plancı; Efe (4) aceleci, her şeyi kelimesi kelimesine anlar;
  Kori sakin ve bilge, yavaş ama hep önce varır; İlo haberleri yarım duyup yanlış yayar.
- Görünüm: Duru koyu kahve küt saç, tepede bir bukle, hardal salopet, çizgili üst, elinde kâğıt plan.
  Efe dağınık koyu saç, bol petrol yeşili kazak, ters giyilmiş kırmızı çizmeler.
  Kori mercan rengi kabuk, yarı kapalı gözler. İlo turkuaz, turuncu gaga, üç tüylü tepelik.
- Tek YouTube kanalı, videoya üç dilde ses. Çoklu ses özelliğinin kanalda açık olduğu Studio'dan kontrol edilmeli.
- Diyaloglar her dilde yeniden yazılsın, birebir çevrilmesin. Ekranda yazı olmasın.
- Önce 30-45 saniyelik dikey pilot: "Muhtar Kayboldu!" (İlo muhtar kayıp der, kaybolan şapkasıdır;
  kazanım: haberi doğrulamak). Diğer fikirler: "Bir Tutam Ne Kadar?" (ölçme),
  "Berberdeki Aslan" (korkuyu konuşmak).
- Çocuk içeriği YouTube'da "çocuklara özel" işaretlenmeli; yorumlar ve kişiselleştirilmiş reklam kapanır.

## Yapılanlar
`tasarim/stil-denemeleri/`:
- `A`-`D` png: ElevenLabs ile üretilmiş stil kareleri (keçe, kâğıt kesme, ahşap oyuncak, suluboya). Toplam ~380 kredi.
- `E-blender-kori.png`, `E-blender-kori.mp4`: Blender'da kodla modellenmiş Kori ve 3 saniyelik hareket.
- `kori_blender.py`: modelin kodu (bpy 5.3.1, Python 3.13). Çıktıyı çalışılan klasördeki `kori/` içine yazar.
  `python kori_blender.py still` veya `python kori_blender.py anim 0 36`.
  Cycles CPU'ya sabitlenmiş; ekran kartı için `S.cycles.device` ve Cycles tercihleri değiştirilmeli.
  Bulutta 4 çekirdekte 768x432 kare başına ~4,5 sn sürdü.

`tasarim/karakterler/duru/`: Duru'nun ahşap modeli (`duru.blend`), kodu (`duru_blender.py`, kullanım başında yazıyor)
ve yürüme, konuşma, gülme denemesi (114 kare). Kullanıcının bilgisayarında (Blender 5.3.1, RTX 5070) kare ~1,5 sn sürüyor.

## Sıradaki adım
1. Kullanıcıdan Duru hakkında görüş al; arka askıyı sırta yaklaştır.
2. Aynı yöntemle Efe ve İlo'yu modelle, Kori'yi ahşap görünüme uydur.
