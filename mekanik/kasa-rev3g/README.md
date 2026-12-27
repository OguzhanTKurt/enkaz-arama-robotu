# Kasa rev3g

> **Durum:** Bu kasa henüz basılıp takılarak denenmedi. Bütün ölçüler ve kontroller CAD üzerinde yapıldı.

Asıl robot kasası tek katlı. Kasa 214 × 210 × 36 mm, kapak 213,7 × 210 mm; ikisi de 220 × 220 tablaya sığıyor.
Aks aralığı 134 mm, tekerlek Ø90 × 18. Kapak arkada iki menteşeyle dönüyor, önde iki mandalla kapanıyor ve yaklaşık 110°'de duruyor.
Mandal ve menteşe, M3 ile vidalanan ayrı parçalar. Kasada yalnızca cepler, vida delikleri ve iç göbekler var. Böylece sistem değişirse kasayı yeniden basmak gerekmiyor.

![Yerleşim](yerlesim.png)

## Klasörler
- `baski/`: basılacak STL'ler, baskı yönüne çevrilmiş hâlde.
- `cad/`: CadQuery kaynağı ve kontrol betikleri.
- `mandal_yandan.png`: mandalın kapalı, açılırken ve açık hâllerinin yandan kesiti.

## Baskı
0,28 mm katman, destek yok.

| Dosya | Adet | Yön |
|---|---|---|
| kasa_rev3g_v2.stl | 1 | taban tablada (dosyadaki gibi) |
| kapak_rev3g.stl | 1 | üst yüz tablada (dosya ters çevrilmiş) |
| kapak_rev3g_derin.stl | 1 (kapak_rev3g yerine) | üst yüz tablada (dosya ters çevrilmiş) |
| mandal_tabani.stl | 2 | dosyadaki gibi (arka yüz tablada) |
| kapak_kulagi.stl | 2 | dosyadaki gibi (kapağa değen yüz tablada) |
| mandal_kol.stl | 2 | dosyadaki gibi (sırt tablada) |
| mandal_baglanti.stl | 2 | dosyadaki gibi (yan yatık) |
| mandal_kilif.stl | 4 | dik, kenarlı (brim) |
| mentese_govde_yapragi.stl | 2 | dik, dosyadaki gibi, kenarlı (brim) |
| mentese_kapak_yapragi.stl | 2 | dosyadaki gibi |

LED penceresindeki çubuğun altında 3 ince destek var; baskıdan sonra kırılıp alınır.
Ağırlık: slicer'da kasa yaklaşık 200 g, kapak yaklaşık 95 g.

## Vidalar
Somun kullanılmıyor; vidalar Ø2,6 deliğe diş açarak tutunuyor.

| Yer | Vida | Adet |
|---|---|---|
| Mandal tabanı → kasa cebi (baş tabandaki havşada) | M3x8 yuvarlak baş | 8 |
| Kapak kulağı → kapak (baş kapak üstünde) | M3x8 | 4 |
| Menteşe gövde yaprağı → kasa arka duvarı | M3x8 | 6 |
| Menteşe kapak yaprağı → kapak üstü | M3x12 | 4 |
| Kanca mili (kılıf + kapak kulağı + kılıf) | M3x16 | 2 |
| Kol pimi (yanak + bağlantı + yanak) | M3x16 | 2 |
| Gövde pimi (bağlantı + taban kulağı + bağlantı) | M3x12 | 2 |
| Menteşe pimi | M3x16 | 2 |

Toplam 18 adet M3x8, 6 adet M3x12 ve 6 adet M3x16.
Dönen yerlerde (kol pimi, gövde pimi, menteşe pimi) vida başı parçaya değdikten sonra çeyrek tur geri gevşetilir.

## Kaynaktan üretme
```
cd cad
python kasa3_cad.py       # kasa ve kapak -> cad/out/
python mandal_export.py   # mandal ve menteşe parçaları -> cad/out/
python kontrol3b.py       # kapak kapalı/açılırken ve mandal parçalarının çakışma kontrolü
python kesit_kontrol.py out/kasa.stl   # bozuk kesit kontrolü
python ada.py out/kasa.stl             # katman katman havada başlayan bölge taraması
python sarkma.py out/kasa.stl          # aşağı bakan yüz kontrolü
```
Gerekenler: `cadquery` (2.x), `trimesh`, `manifold3d`, `shapely`, `numpy`, `matplotlib`.
`taslak.py`, yerleşimi ve parça kutularının çakışma kontrolünü yapıyor; kasa ölçüleri de burada.

## Lisans ve kaynak
Kapak mandalının mekanizması (kolla çekilen, ölü noktayı geçerek kilitlenen mandal), rvmanager'ın
["Jewelry Box with Snap Latch"](https://www.thingiverse.com/thing:5251983) modelinden (Thingiverse 5251983, CC BY 4.0) uyarlandı.
Değiştirildi: ölçüler bu kasaya göre baştan çizildi, pimler M3 vida oldu, mandal kasaya vidalanan ayrı parçalara bölündü.

## Derin kapak (kapak_rev3g_derin)
Basılı kapak kablolardan dolayı esnediği için. Kasaya oturan yer, dudak, menteşe yaprağı ve kapak kulağının oturduğu yüzler eskisiyle birebir aynı (CAD'de karşılaştırıldı), aynı vidalar.
İçi 4 mm daha yüksek, üst yüz 4,4 mm yukarıda. Kenarda 5,4 mm çerçeve, 2,4 mm üst plaka ve kaburgalar: sığ kutu, düz levhadan çok daha rijit.
Menteşe kapak yaprağı üstteki cebe oturur; kapak kulağı vidaları üstteki ceplerden girer. Kapak 0-110° açılırken hiçbir yere değmiyor. Kaynak `cad/kapak_derin.py`, kontrol `cad/kapak_derin_kontrol.py` ve `cad/kontrol3b_derin.py`. Henüz basılmadı.
