# Tekerlek rev3g: PETG jant + TPU lastik

Kasa rev3g için. Aks aralığı 134 mm. Lastik dış çapı Ø131, bu yüzden aynı taraftaki ön ve arka lastik arasında 3 mm boşluk kalıyor.

| Dosya | Malzeme | Adet | Yön | Ağırlık (tahmin) |
|---|---|---|---|---|
| jant_rev3g_d.stl | PETG | 4 | dosyadaki gibi (düz dış yüz tablada) | ~55-60 g/adet |
| gobek_kapagi_rev3g_d.stl | istediğin renk | 4 | dosyadaki gibi (kubbeli yüz tablada) | ~1 g/adet |
| lastik_tpu_rev3g.stl | TPU | 4 | dosyadaki gibi (yatık halka) | ~20 g/adet |

0,28 mm katman, destek yok. Jant Ø128 x 19,5, lastik Ø131; ikisi de tablaya sığar.
`_BASMA` ile biten jantlar eski çizimlerdir, basma.

## d'de ne değişti (c'ye göre)
- Sıkma vidası artık plastiğe diş açmıyor, M3 somuna giriyor. Somun göbekteki yarığa motor tarafından (cepten) eksen yönünde sokulur. Yarıkta dönemez, vida takılınca düşmez.
- Somun ile mil arasında 2 mm, somun ile vida başının oturduğu yüz arasında 2,6 mm plastik var. Vida somundan sonra Ø3,3 boşluk deliğinden geçer.
- Vida M3x8: başı oturma yüzüne değdiğinde ucu milin düz yüzünü 0,5-0,75 mm geçecek kadar uzun, yani baş oturmadan vida mile sıkışır. M3x12 olmaz: başı 4 mm dışarıda kalır.
- İkinci vida eklemedim: torku milin D biçimi taşıyor, vida yalnız jantın milden kaymasını önlüyor. Yuvarlak yüze basan ikinci vida bir şey katmaz.
- Geri kalan her şey (dış yüz, lastik oturması, vida başı cebi) c ile aynı.

## c'de ne değişti (b'ye göre)
- b'de motor tarafındaki cep 1,5 mm derindi. Redüktör vidalarının yuvarlak başları (2,4 mm) cebe sığmıyor, jant mile sonuna kadar girmiyordu.
  c'de cep 3,8 mm derin (r 4,6 ile 13,6 arası). Vida başlarıyla arada 1,4 mm boşluk kalıyor.
- b'de kollar dış yüzdeydi, mil ise göbeğin yalnız iç kısmını tutuyordu. c'de 5 Y kol dış yüzden motor tarafına kadar tam derin (19,5 mm). Mil jantın içinde 8 mm.
- Kollar 5 mm kalın, 19,5 mm derin. Uçta ikiye ayrılıp çembere iki noktadan bağlanıyorlar. Yanlamasına b'den çok daha rijit.
- Dış yüz tamamen düz, tablada basılır, destek izi yok. Boyamaya hazır. Ortadaki Ø14 yuvaya ayrı renkte basılan göbek kapağı bastırılır.
- Lastik dosyası ve lastik oturma ölçüleri değişmedi.

## Ölçüler
- Jantın lastik oturan yüzü Ø125,6. Lastiğin iç çapı Ø125, kalınlığı 3 mm, eni 15,4 mm. Lastik 0,3 mm gerilerek, iki yan kenarın arasına oturur.
- Jantın iki yan kenarı Ø128; lastiğin dış yüzünden 1,5 mm aşağıda kalır.
- Mil deliği D biçiminde: Ø4,35, düz yüz merkezden 1,75 mm (b'de oturan ölçü). Mil yaklaşık 0,25 mm boşlukla girer.

## Mile takma
1. M3 somunu, jantın motor tarafı yukarı bakarken, göbekteki dikdörtgen yarığa bastır (bir tornavida ucuyla dibe it). Sonra M3x8'i çemberdeki Ø5,6 delikten tornavidayla sokup somuna 2-3 tur vidala. Artık somun düşmez.
2. Jantı cepli yüzü duvara bakacak şekilde mile sonuna kadar it. Göbek burca değince durur; vida başları cebe girer.
3. Jantı 1 mm geri çek (araya bir kart sıkıştırıp çıkarabilirsin). Göbek burca sürterse motor zorlanır.
4. Milin düz yüzünü vidaya çevir, vidayı sık.
5. Lastiği geçir, göbek kapağını dış yüzdeki yuvaya bastır.

Bu sırayla: duvar ile çember arası 2,5 mm, göbek ile burç arası 1 mm kalır.

## Kontrol (CAD)
- Vida başlarının döndüğü halka, 1 mm payla bile jantla çakışmıyor (0 mm³). Burç ve duvarla da çakışma yok.
- Katman katman kontrol: kopuk ada yok, kötü kesit yok. Destek gerektiren yer yok; yalnız üç küçük köprü var (vida deliklerinin tavanı, 5 mm'den kısa).
- Kesit resimleri (somun ve vida takılı): jant_rev3g_d_kesit.png, jant_rev3g_d_kesit_yakin.png. Görünüş: jant_rev3g_d_gorunus.png.
- Henüz basılıp denenmedi.
