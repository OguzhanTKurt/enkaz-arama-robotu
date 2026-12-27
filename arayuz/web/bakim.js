"use strict";
// Bakım modu: Ayarlar'dan şifreyle açılır, data-bakim işaretli yerleri gösterir.
// Program her açılışta kilitli başlar.

const BAKIM_TUZ = "enkaz-bakim-7f31c9";
const BAKIM_OZET = "28587f1d383074f592d70109016fb3a6641ad8957390724188baee3ded232cab";

async function sifreDogru(sifre) {
  const b = new TextEncoder();
  const anahtar = await crypto.subtle.importKey("raw", b.encode(sifre.trim().toLocaleLowerCase("tr")), "PBKDF2", false, ["deriveBits"]);
  const ozet = await crypto.subtle.deriveBits(
    { name: "PBKDF2", hash: "SHA-256", salt: b.encode(BAKIM_TUZ), iterations: 300000 }, anahtar, 256);
  return [...new Uint8Array(ozet)].map((x) => x.toString(16).padStart(2, "0")).join("") === BAKIM_OZET;
}

function driftCiz() {
  $("bDrift").classList.toggle("acik", drift.acik);
  $("driftHal").textContent = drift.acik ? "açık" : "kapalı";
  $("driftSert").value = ayar.driftSert;
  $("driftSertY").textContent = "%" + ayar.driftSert;
}

function bakimAyarla(acik) {
  bakim = acik;
  if (!acik) { drift.acik = false; piyasaKapat(); }
  document.querySelectorAll("[data-bakim]").forEach((e) => { e.hidden = !acik; });
  $("surusNot").hidden = acik;                // sol panel drift'le birlikte kaydırmadan sığsın
  $("bBakim").textContent = acik ? "Çık" : "Aç";
  driftCiz(); piyasaCiz();
}

$("bBakim").addEventListener("click", () => {
  if (bakim) { bakimAyarla(false); return bildir("Bakım modundan çıkıldı."); }
  $("bSifre").value = ""; $("bakimNot").textContent = "";
  $("dBakim").showModal();
});
$("bakimForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!await sifreDogru($("bSifre").value)) {
    $("bakimNot").textContent = "Şifre yanlış.";
    return $("bSifre").select();
  }
  bakimAyarla(true);
  $("dBakim").close();
  $("aKaydet").click();                       // Ayarlar'ı kaydedip kapatır
});
$("bVazgec").addEventListener("click", () => $("dBakim").close());
$("bDrift").addEventListener("click", () => { drift.acik = !drift.acik; driftCiz(); });
$("driftSert").addEventListener("input", () => { ayar.driftSert = +$("driftSert").value; ayarYaz(); driftCiz(); });
bakimAyarla(false);
