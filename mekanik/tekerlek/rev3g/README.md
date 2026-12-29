# Tekerlek rev3g: PETG jant + TPU lastik

Kasa rev3g için. Aks aralığı 134 mm. Lastik dış çapı Ø131, bu yüzden aynı taraftaki ön ve arka lastik arasında 3 mm boşluk kalıyor.

| Dosya | Malzeme | Adet | Yön | Ağırlık (tahmin) |
|---|---|---|---|---|
| jant_rev3g_e.stl | PETG | 4 | dosyadaki gibi (düz dış yüz tablada) | ~60-65 g/adet |
| gobek_kapagi_rev3g_e.stl | istediğin renk | 4 | dosyadaki gibi (kubbeli yüz tablada) | ~1 g/adet |
| lastik_tpu_rev3g_f.stl | TPU | 4 | dosyadaki gibi (yatık halka) | ~19 g/adet |

0,28 mm katman, destek yok. Jant Ø128 x 19,5, lastik Ø131; ikisi de tablaya sığar.
`_BASMA` ile biten dosyalar eski çizimlerdir, basma (lastik_tpu_rev3g_BASMA.stl dahil).

## Lastik f (29 Ara): lastiğin dışa açılması düzeltildi
- Eski lastik 15,4 mm enindeydi ama jantın oturma yüzünde 14,4 mm yer var: iç kenardaki 45° koni yüzeyi 1,2 mm yiyor. Fazla kalan 1 mm, lastiğin dış kenarını Ø128 yan kenarın üstüne çıkarıyordu. Dış kenar yaklaşık 1,2 mm yükseliyor, iki lastikte toplam 2,4 mm; 3 mm boşluktan geriye çok az kalıyor.
- f: en 15,2 mm, iç çapın iki kenarında 1,6 mm 45° pah (koniye oturur, iki yönde de takılır). Dış çap Ø131, iç çap Ø125, kalınlık ve yivler aynı, aynı sıkılıkta oturur.
- Jantla çakışma (lastik gerilmiş hâlde): iç kenara dayalı, ortada ve dış kenara dayalı 0 mm³. Her iki yanda 0,2 mm pay.
- Kesit: lastik_f_kesit.png. Kaynak: lastik_rev3g_f.py, kontrol lastik_cakisma_f.py.
- Basmadan deneme: eski lastiği çıkar, bir kenarından 1 mm şeridi makas ya da maket bıçağıyla düzgünce kes, kesik kenar dışa gelecek şekilde tak.

## e'de ne var (c ve d'ye göre)
- Sıkma vidası plastiğe diş açmıyor, M3 somuna giriyor (c'de diş açıyordu).
- Somun, redüktör vidalarının yuvarlak başlarının döndüğü halkanın dışında: somun milden 12-14,65 mm uzakta, başlar en çok 11,5 mm'ye kadar (Ø6 baş sayılsa bile). d'de somun bu halkanın içindeydi, jant sonuna kadar itilince başlara değiyordu; d BASMA.
- Somun, göbekten çıkan küçük bir çıkıntının içindeki yarığa motor tarafından (cepten) eksen yönünde sokulur. Yarıkta dönemez, vida takılınca düşmez. Somun ile vida başının oturduğu yüz arasında 2,4 mm plastik var.
- 5 kol arasının hepsinde aynı çıkıntı var (yalnız birinde vida ve somun): görünüş simetrik, teker dengeli. Çıkıntıların alt yüzü 45°, destek gerekmez.
- Vida **M3x16**. Başı oturma yüzüne değmeden, ucu milin düz yüzüne sıkışır (yaklaşık 0,5 mm pay).
- İkinci vida yok: torku milin D biçimi taşıyor, vida yalnız jantın milden kaymasını önlüyor.
- Dış yüz, lastik oturması ve 3,8 mm vida başı cebi c ile aynı.

### Vida başlarıyla boşluk (CAD, 3 mm yüksek Ø6 baş varsayımıyla; gerçek baş ölçülmedi, 2,4 sayılıyordu)
| | çalışırken (1 mm geri çekili) | sonuna kadar itilmiş |
|---|---|---|
| cep tabanı ile baş | 1,8 mm | 0,8 mm |
| sıkma vidası ile baş | 1,5 mm | 0,5 mm |
| somun ile baş | aynı yarıçapta değil (r yönünde 0,5 mm ayrık) | aynı |
Jant, somun ve vida birlikte kontrol edildi: iki konumda da çakışma 0 mm³.

## c'de ne değişti (b'ye göre)
- b'de motor tarafındaki cep 1,5 mm derindi. Redüktör vidalarının yuvarlak başları (2,4 mm) cebe sığmıyor, jant mile sonuna kadar girmiyordu.
  c'de cep 3,8 mm derin (r 4,6 ile 13,6 arası). Vida başlarıyla arada 1,4 mm boşluk kalıyor.
- b'de kollar dış yüzdeydi, mil ise göbeğin yalnız iç kısmını tutuyordu. c'de 5 Y kol dış yüzden motor tarafına kadar tam derin (19,5 mm). Mil jantın içinde 8 mm.
- Kollar 5 mm kalın, 19,5 mm derin. Uçta ikiye ayrılıp çembere iki noktadan bağlanıyorlar. Yanlamasına b'den çok daha rijit.
- Dış yüz tamamen düz, tablada basılır, destek izi yok. Boyamaya hazır. Ortadaki Ø14 yuvaya ayrı renkte basılan göbek kapağı bastırılır.
- Lastik dosyası ve lastik oturma ölçüleri değişmedi.

## Ölçüler
- Jantın lastik oturan yüzü Ø125,6. Lastiğin (f) iç çapı Ø125, kalınlığı 3 mm, eni 15,2 mm, iç kenarları 1,6 mm pahlı. Lastik 0,3 mm gerilerek, iki yan kenarın arasına oturur.
- Jantın iki yan kenarı Ø128; lastiğin dış yüzünden 1,5 mm aşağıda kalır.
- Mil deliği D biçiminde: Ø4,35, düz yüz merkezden 1,75 mm (b'de oturan ölçü). Mil yaklaşık 0,25 mm boşlukla girer.

## Mile takma
1. M3 somunu, jantın motor tarafı yukarı bakarken, delikli çıkıntıdaki dikdörtgen yarığa bastır (bir tornavida ucuyla dibe it). Sonra M3x16'yı çemberdeki Ø5,6 delikten tornavidayla sokup somuna birkaç tur vidala. Artık somun düşmez.
2. Jantı cepli yüzü duvara bakacak şekilde mile sonuna kadar it. Göbek burca değince durur; vida başları cebe girer.
3. Jantı 1 mm geri çek (araya bir kart sıkıştırıp çıkarabilirsin). Göbek burca sürterse motor zorlanır.
4. Milin düz yüzünü vidaya çevir, vidayı sık.
5. Lastiği geçir, göbek kapağını dış yüzdeki yuvaya bastır.

Bu sırayla: duvar ile çember arası 2,5 mm, göbek ile burç arası 1 mm kalır.

## Kontrol (CAD)
- Vida başlarının döndüğü halka jant, somun ve vidayla çakışmıyor, jant sonuna kadar itilmiş hâlde de (0 mm³). Burç ve duvarla da çakışma yok.
- Katman katman kontrol: kopuk ada yok, kötü kesit yok. Destek gerektiren yer yok; yalnız üç küçük köprü var (vida deliklerinin tavanı, 5 mm'den kısa).
- Kesit resimleri (somun ve vida takılı): jant_rev3g_e_kesit.png, jant_rev3g_e_kesit_yakin.png. Görünüş: jant_rev3g_e_gorunus.png.
- Henüz basılıp denenmedi.
