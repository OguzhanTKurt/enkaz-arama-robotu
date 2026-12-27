# Şarj kutusu (XT30, bal peteği)

CA-330S-A şarj kartı için robot dışı kutu. Type-C girişi bir uçta, erkek XT30 çıkışı öbür uçta. Sigorta yok (Oğuzhan istemedi).

| Dosya | Adet | Yön |
|---|---|---|
| sarj_govde.stl | 1 | dosyadaki gibi (taban tablada) |
| sarj_kapak.stl | 1 | dosyadaki gibi (düz üst yüz tablada) |

0,28 mm katman, destek yok. Dış ölçü 71 x 24 x 14,6 mm. PETG ya da PLA.

## Ölçüler (Oğuzhan'ın ölçtüğü)
- Kart 48 x 18, kalınlık 2'den biraz az (1,8 alındı). Kartın altından en yüksek nokta 5 mm (Type-C), bobin 4,3.
- Type-C 9 x 3,5, kart kenarından 1 mm taşıyor. Duvardaki pencere 9,6 x 4,1.
- XT30 10,8 x 5,3, gövde 8 mm, lehim kabıyla 13. Duvardaki pencere 11,2 x 5,6 (dikdörtgen).
- Kartın vida delikleri kullanılmıyor.

## Takma
1. XT30'a telleri lehimle, XT30'u arka duvardaki yuvasına ön yüzü dışarı bakacak şekilde oturt (yanlarda kılavuz, arkada tel yarıklı dayama var).
2. Kartı, Type-C'si öndeki pencereye girecek şekilde 4 köşe pedinin üstüne koy. Kart ile XT30 arasında 8-10 mm kablo payı var.
3. Kapağı bastır, kenarındaki çıkıntı gövdedeki oluğa tıklar. Kapaktaki kısa çıkıntılar kartı, ortadaki çıkıntı XT30'u aşağıda tutar.

## Hava
Yan duvarlar, taban ve kapak bal peteği (altıgen 3,4 mm, aralarında 1,3 mm et). Kart altında 2 mm boşluk var; oraya hava yan duvarların alt sıra peteklerinden ve tabandakilerden gelir.

## Kablo
Kutudaki XT30 erkek. Kablonun kutuya giden ucu dişi. Bataryadaki şarj soketi erkekse kablo dişi-dişi, dişiyse erkek-dişi.

Henüz basılıp denenmedi.
Kaynak: `sarj_kutusu_xt30.py` (CadQuery, `../kasa-rev3g/cad/robot_cad.py` yardımcılarını kullanır).
