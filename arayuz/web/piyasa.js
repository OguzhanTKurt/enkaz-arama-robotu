"use strict";
// Piyasa modu: robot Bluetooth hoparlör olur. İşi Pi'deki ses.py yapar, burada yalnız düğmesi var.

const piyasaYolla = (m) => { if (ws?.readyState === WebSocket.OPEN) ws.send(JSON.stringify(m)); };

function piyasaNedeni(p) {
  if (!sesDur.servis) return "Robotla bağlantı yok.";
  if (!p?.kurulu) return "Robotta kurulu değil. Üstteki Güncelle düğmesi kurar.";
  if (p.hata) return "Hata: " + p.hata;
  if (!sesDur.cikis) return "Robotta ses kartı görünmüyor.";
  if (!p.acik) return p.hazir ? "Kapanıyor..." : "";
  if (!p.hazir) return "Açılıyor...";
  if (p.calan) return `Müziği robotta başka bir program çalıyor (${p.calan}).`;
  if (p.sapan) return `${p.sapan} bağlı ama müziği robotun programına gelmiyor. Telefondan bağlantıyı kesip yeniden bağlan.`;
  if (p.telefon) return "Bağlı: " + p.telefon + (p.telefonSes == null ? "."
    : `. Telefonun sesi %${p.telefonSes}.`);
  return "Telefonun Bluetooth ayarından Enkaz Robotu'nu seç.";
}

function piyasaCiz() {
  const p = sesDur.piyasa;
  $("bPiyasa").disabled = !p?.kurulu || !(p.acik || sesDur.cikis);
  $("bPiyasa").classList.toggle("acik", !!p?.acik);
  $("piyasaHal").textContent = !p?.kurulu ? "" : !p.acik ? "kapalı" : p.telefon ? "bağlı" : "açık";
  $("piyasaHal").classList.toggle("iyiYazi", !!p?.telefon);
  $("piyasaNot").textContent = piyasaNedeni(p);
  $("muzikDuzey").hidden = !p?.telefon || p.cikan == null;
  $("muzikDolu").style.width = (p?.cikan ?? 0) + "%";
  $("gucAlani").hidden = !ayar.gelistirici;
  $("guc").value = ayar.guc;
  $("gucY").textContent = "%" + ayar.guc;
}

function piyasaKapat() {
  if (sesDur.piyasa?.acik) piyasaYolla({ t: "piyasa", acik: false });
}

// Robot saniyede bir durumunu yollar. Yeniden başladıysa ya da ayar değiştiyse tekrar söylenir.
function piyasaDurumu() {
  const p = sesDur.piyasa;
  if (!bakim) piyasaKapat();
  if (p?.guc && p.guc !== ayar.guc) piyasaYolla({ t: "guc", guc: ayar.guc });
  piyasaCiz();
}

$("bPiyasa").addEventListener("click", () => {
  const p = sesDur.piyasa;
  if (!p) return;
  p.acik = !p.acik;
  piyasaYolla({ t: "piyasa", acik: p.acik });
  piyasaCiz();
});
$("guc").addEventListener("input", () => {
  ayar.guc = +$("guc").value;
  ayarYaz();
  piyasaYolla({ t: "guc", guc: ayar.guc });
  piyasaCiz();
});
piyasaCiz();
