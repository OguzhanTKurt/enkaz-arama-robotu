"use strict";
// Bilgisayarın mikrofonunu ve robotu dinlerken sesin çıkacağı aygıtı seçme.
// Seçim {id, ad} olarak saklanır, boşsa Windows'un varsayılanı kullanılır. id programın
// adresi değişince değişebilir, o zaman aygıt adından bulunur.

const TURLER = {
  giris: { tur: "audioinput", ad: "mikrofon", secim: "aGiris" },
  cikis: { tur: "audiooutput", ad: "hoparlör", secim: "aCikis" },
};
// Yankı ve gürültüyü ses-isle.js engeller; tarayıcınınki kapalı ki "Hiç" gerçekten ham ses olsun
const MIKROFON_AYARI = { channelCount: 2, echoCancellation: false, noiseSuppression: false, autoGainControl: true };
let aygitlar = [];                              // boşsa tarayıcı daha izin vermemiş demektir
const eksik = { giris: false, cikis: false };   // seçili aygıt takılı değil

function aygitBul(yon, secim) {
  if (!secim) return null;
  const uygun = aygitlar.filter((a) => a.kind === TURLER[yon].tur);
  return uygun.find((a) => a.deviceId === secim.id) || uygun.find((a) => a.label === secim.ad) || null;
}

async function aygitlariOku() {
  const hepsi = await navigator.mediaDevices.enumerateDevices();
  // "default" ve "communications" gerçek aygıtların kopyasıdır, listede "Varsayılan" var
  aygitlar = hepsi.filter((a) => a.label && a.deviceId && !["default", "communications"].includes(a.deviceId));
}

function mikrofonIste(secim) {
  const aygit = aygitBul("giris", secim);
  return navigator.mediaDevices.getUserMedia(
    { audio: { ...MIKROFON_AYARI, ...(aygit && { deviceId: { exact: aygit.deviceId } }) } });
}
const mikrofonHatasi = (h) => h.name === "NotFoundError" ? "Bilgisayarda mikrofon bulunamadı."
  : h.name === "NotAllowedError" ? "Bilgisayarın mikrofonuna izin verilmedi."
  : "Mikrofon açılamadı, başka bir program kullanıyor olabilir.";

async function cikisUygula(c, secim) {
  const id = aygitBul("cikis", secim)?.deviceId ?? "";
  if (c.sinkId !== id) await c.setSinkId(id);
  c.resume();                                   // çıkarılan hoparlör sesi durdurmuş olabilir
}
const ortamCikisi = () => ortam && cikisUygula(ortam.c, ayar.cikis).catch(() => bildir("Seçili hoparlör açılamadı."));

// Aygıt takılıp çıkarılınca: seçili olan gittiyse varsayılana dön, geri geldiyse yine onu kullan
async function aygitlarDegisti() {
  await aygitlariOku();
  if (!aygitlar.length) return;
  const haber = [];
  for (const [yon, { ad }] of Object.entries(TURLER)) {
    const yok = !!ayar[yon] && !aygitBul(yon, ayar[yon]);
    if (yok !== eksik[yon]) {
      haber.push(yok ? `Seçili ${ad} takılı değil, varsayılan kullanılıyor: ${ayar[yon].ad}`
        : ayar[yon] ? `Seçili ${ad} yine kullanılıyor: ${ayar[yon].ad}` : "");
      eksik[yon] = yok;
      if (yon === "giris") mikrofonYenile();
    }
  }
  if (haber.some(Boolean)) bildir(haber.filter(Boolean).join("\n"));
  await ortamCikisi();
  sesCiz();
  if ($("dAyar").open) { listeleriCiz(); denemeAc(); }
}
// Tarayıcının haberi her hoparlörde gelmiyor, listeye ayrıca bakılır
const imza = () => aygitlar.map((a) => a.kind + a.deviceId).sort().join();
async function aygitlaraBak() {
  const eski = imza();
  await aygitlariOku();
  if (imza() !== eski) await aygitlarDegisti();
}
navigator.mediaDevices.addEventListener("devicechange", aygitlaraBak);
setInterval(aygitlaraBak, 2000);

// --- Ayarlar penceresi

let deneme = null, denemeNo = 0;                // mikrofon çubuğu için açılan {akis, c}
const secilen = (yon) => {
  const s = $(TURLER[yon].secim), o = s.selectedOptions[0];
  return o?.value ? { id: o.value, ad: o.dataset.ad } : null;
};

function listeCiz(yon, secim) {
  const { tur, secim: kutu } = TURLER[yon], bulunan = aygitBul(yon, secim);
  const secenek = (deger, yazi, ad) => {
    const o = new Option(yazi, deger);
    o.dataset.ad = ad;
    return o;
  };
  const liste = [secenek("", "Windows'un varsayılanı", "")];
  for (const a of aygitlar) if (a.kind === tur) liste.push(secenek(a.deviceId, a.label, a.label));
  if (secim && !bulunan) liste.push(secenek(secim.id, secim.ad + (aygitlar.length ? " (takılı değil)" : ""), secim.ad));
  $(kutu).replaceChildren(...liste);
  $(kutu).value = bulunan?.deviceId ?? secim?.id ?? "";
}
function listeleriCiz() { for (const yon of Object.keys(TURLER)) listeCiz(yon, secilen(yon)); }

function denemeKapat() {
  denemeNo++;
  deneme?.akis.getTracks().forEach((t) => t.stop());
  deneme?.c.close();
  deneme = null;
  $("aSeviye").style.width = "0";
}

// Seçili mikrofonu gerçekten açar ve düzeyini gösterir
async function denemeAc() {
  denemeKapat();
  const no = denemeNo;
  let akis;
  try { akis = await mikrofonIste(secilen("giris")); }
  catch (h) { if (no === denemeNo) $("aMikNot").textContent = mikrofonHatasi(h); return; }
  if (no !== denemeNo || !$("dAyar").open) return akis.getTracks().forEach((t) => t.stop());
  const c = new AudioContext(), olcer = c.createAnalyser(), ornek = new Float32Array(2048);
  olcer.fftSize = ornek.length;
  c.createMediaStreamSource(akis).connect(olcer);
  deneme = { akis, c };
  $("bIzin").hidden = true;
  const ad = akis.getAudioTracks()[0].label, basla = performance.now();
  let geldi = false;
  $("aMikNot").textContent = "Açılıyor: " + ad;
  const ciz = () => {
    if (no !== denemeNo) return;
    olcer.getFloatTimeDomainData(ornek);
    if (!geldi && ornek.some(Boolean)) {
      geldi = true;
      $("aMikNot").textContent = "Açık olan: " + ad + ". Konuşunca çubuk oynamalı.";
    } else if (!geldi && performance.now() - basla > 6000) $("aMikNot").textContent = "Hiç ses gelmiyor: " + ad;
    const db = 10 * Math.log10(ornek.reduce((t, x) => t + x * x, 0) / ornek.length + 1e-12);
    $("aSeviye").style.width = Math.max(0, Math.min(100, (db + 70) * 100 / 60)) + "%";
    requestAnimationFrame(ciz);
  };
  ciz();
}

async function sesAyarAc() {
  await aygitlariOku();
  for (const yon of Object.keys(TURLER)) listeCiz(yon, ayar[yon]);
  $("aGiden").value = ayar.gidenTemiz;
  $("aHopNot").textContent = "";
  const izinli = aygitlar.length > 0;
  $("bIzin").hidden = izinli;
  $("aMikNot").textContent = izinli ? "" : "Aygıtların adını görmek için bir kez mikrofona izin ver.";
  if (izinli) denemeAc();
}
$("bIzin").addEventListener("click", async () => {
  await denemeAc();
  if (!deneme) return;
  await aygitlariOku();
  for (const yon of Object.keys(TURLER)) listeCiz(yon, ayar[yon]);
  if (ayar.giris) denemeAc();
});
$("aGiris").addEventListener("change", denemeAc);

// Kısık ve kısa bir ses, yalnız bilgisayardan
$("bDene").addEventListener("click", async () => {
  const secim = secilen("cikis"), c = new AudioContext();
  try {
    await cikisUygula(c, secim);
    const o = c.createOscillator(), k = c.createGain(), t = c.currentTime + 0.1;
    o.frequency.value = 520;
    k.gain.setValueAtTime(0, t);
    k.gain.linearRampToValueAtTime(0.06, t + 0.05);
    k.gain.setValueAtTime(0.06, t + 0.6);
    k.gain.linearRampToValueAtTime(0, t + 0.8);
    o.connect(k).connect(c.destination);
    o.onended = () => c.close();
    o.start(t); o.stop(t + 0.9);
    $("aHopNot").textContent = "Kısık bir ses çalındı: "
      + (aygitBul("cikis", secim)?.label ?? "Windows'un varsayılan hoparlörü");
  } catch {
    c.close();
    $("aHopNot").textContent = "Bu hoparlör açılamadı.";
  }
});
$("aCikis").addEventListener("change", () => { $("aHopNot").textContent = ""; });

function sesAyarKaydet() {
  const eski = JSON.stringify(ayar.giris);
  ayar.giris = secilen("giris");
  ayar.cikis = secilen("cikis");
  ayar.gidenTemiz = +$("aGiden").value;
  temizUygula();
  for (const yon of Object.keys(TURLER)) eksik[yon] = !!ayar[yon] && !aygitBul(yon, ayar[yon]);
  if (JSON.stringify(ayar.giris) !== eski) mikrofonYenile();
  ortamCikisi();
  sesCiz();
}
$("dAyar").addEventListener("close", denemeKapat);

addEventListener("DOMContentLoaded", aygitlarDegisti);
