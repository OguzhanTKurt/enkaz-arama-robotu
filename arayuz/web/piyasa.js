"use strict";
// Piyasa modu: robot Bluetooth hoparlör olur. İşi Pi'deki ses.py yapar, burada yalnız düğmesi var.

const piyasaYolla = (m) => { if (ws?.readyState === WebSocket.OPEN) ws.send(JSON.stringify(m)); };

function piyasaNedeni(p) {
  if (!sesDur.servis) return "Robotla bağlantı yok.";
  if (!p?.kurulu) return "Robotta kurulu değil. Kurmak için: python robot.py piyasa";
  if (p.hata) return "Hata: " + p.hata;
  if (!sesDur.cikis) return "Robotta ses kartı görünmüyor.";
  if (!p.acik) return p.hazir ? "Kapanıyor..." : "";
  if (!p.hazir) return "Açılıyor...";
  return p.telefon ? "Bağlı: " + p.telefon : "Telefonun Bluetooth ayarından Enkaz Robotu'nu seç.";
}

function piyasaCiz() {
  const p = sesDur.piyasa;
  $("bPiyasa").disabled = !p?.kurulu || !(p.acik || sesDur.cikis);
  $("bPiyasa").classList.toggle("acik", !!p?.acik);
  $("piyasaHal").textContent = !p?.kurulu ? "" : !p.acik ? "kapalı" : p.telefon ? "bağlı" : "açık";
  $("piyasaHal").classList.toggle("iyiYazi", !!p?.telefon);
  $("piyasaNot").textContent = piyasaNedeni(p);
}

// Robot saniyede bir durumunu yollar. Yeniden başladıysa sesi bilmez, tekrar söylenir.
function piyasaDurumu() {
  const p = sesDur.piyasa;
  if (p && p.ses !== ayar.muzikSes) piyasaYolla({ t: "muzikSes", ses: ayar.muzikSes });
  piyasaCiz();
}

$("bPiyasa").addEventListener("click", () => {
  const p = sesDur.piyasa;
  if (!p) return;
  p.acik = !p.acik;
  piyasaYolla({ t: "piyasa", acik: p.acik });
  piyasaCiz();
});
$("muzikSes").value = ayar.muzikSes;
$("muzikSes").addEventListener("input", () => {
  ayar.muzikSes = +$("muzikSes").value;
  ayarYaz();
  piyasaYolla({ t: "muzikSes", ses: ayar.muzikSes });
});
piyasaCiz();
