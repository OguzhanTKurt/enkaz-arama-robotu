# Katkı rehberi

Katkılarınız memnuniyetle karşılanır.

1. Bir hata ya da öneri için önce **issue** açın; ne gözlemlediğinizi ve hangi donanım/yazılım sürümünü kullandığınızı yazın.
2. Kod katkısı için repoyu forklayın, kısa ve açıklayıcı adlı bir dal açın (ör. `pico-failsafe-duzeltme`) ve pull request gönderin.
3. Donanım değişikliği öneriyorsanız [`docs/donanim.md`](docs/donanim.md) ve gerekiyorsa [`docs/guc-hatti.md`](docs/guc-hatti.md) dosyalarını da güncelleyin.
4. Ölçüm sonuçları `docs/olcumler/` altına, tarih ve test koşullarıyla birlikte eklenir.

## Kod düzeni
- Python: PEP 8, açıklayıcı değişken adları.
- Yorumlar ve dokümantasyon Türkçe.
- Güvenlikle ilgili davranışlar (failsafe, akım sınırları) değiştirilirken gerekçesi PR açıklamasında yazılır.
