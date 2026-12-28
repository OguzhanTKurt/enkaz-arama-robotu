"use strict";
const $ = (id) => document.getElementById(id);
const KADEMELER = [20, 40, 60, 80, 100];
const YONLER = { KeyW: "ileri", ArrowUp: "ileri", KeyS: "geri", ArrowDown: "geri",
  KeyA: "sol", ArrowLeft: "sol", KeyD: "sag", ArrowRight: "sag" };
const GONDERME_MS = 50;

const ayar = Object.assign(
  { pi: "", hiz: 40, donus: 33, volt: 9.9, cevir: false, sabitle: true, sabitGuc: EIS_GUC, cizgi: false, parlaklik: 100,
    dinleSes: 100, hopSes: 80, gelenTemiz: 1, gidenTemiz: 1, gelistirici: false, guc: 100, driftSert: 50, giris: null, cikis: null, zaman: 0 },
  JSON.parse(localStorage.getItem("ayar") || "{}"));
// Ayarlar programda da saklanır: adresi (port) değişirse tarayıcınınki boş gelir
let ayarSayaci = 0, ayarGeldi = false;
function ayarYaz() {
  ayar.zaman = Date.now();
  localStorage.setItem("ayar", JSON.stringify(ayar));
  clearTimeout(ayarSayaci);
  ayarSayaci = setTimeout(ayarYolla, 300);
}
const ayarYolla = () => ws?.readyState === WebSocket.OPEN && ws.send(JSON.stringify({ t: "ayar", ayar }));
function sakliAyar(a) {
  if ((a?.zaman ?? 0) <= ayar.zaman) return ayar.zaman ? ayarYolla() : null;
  if (ayarGeldi) return;                       // yalnız açılışta yenile, sürerken değil
  localStorage.setItem("ayar", JSON.stringify(a));
  location.reload();
}

const basili = new Set();
let hiz = ayar.hiz, isikAcik = false, ws = null, durum = null, kopruVar = false, devredildi = false;
let surusMs = 0, bakim = false;                // bakim: bakım modu açık (bakim.js)

// --- Sürüş -----------------------------------------------------------------

// Basılı tuşlardan [ileri, dönüş], her biri -1, 0, 1
function tusYonu() {
  const y = new Set([...basili].map((k) => YONLER[k]));
  return [y.has("ileri") - y.has("geri"), y.has("sag") - y.has("sol")];
}

// [sol, sağ] tekerlek yüzdesi
function tekerlek() {
  const [ileri, donus] = tusYonu();
  if (ileri && donus) {                       // giderken dönüş: iç taraf yavaşlar
    const dis = ileri * hiz, ic = Math.trunc(ileri * hiz * ayar.donus / 100);
    return donus > 0 ? [dis, ic] : [ic, dis];
  }
  if (donus) return [donus * hiz, -donus * hiz];
  return [ileri * hiz, ileri * hiz];
}

function gonder() {
  if (ws?.readyState !== WebSocket.OPEN) return;
  const [sol, sag] = drift.acik ? driftAdimi(...tusYonu(), hiz, ayar.driftSert, performance.now()) : tekerlek();
  ws.send(JSON.stringify({ t: "s", sol, sag, led: isikAcik ? ayar.parlaklik : 0 }));
}

function dur() {
  basili.clear();
  driftSifirla();                              // drift açıkken de süzülmeden durur
  tuslariCiz();
  gonder();
}

function tuslariCiz() {
  const y = new Set([...basili].map((k) => YONLER[k]));
  document.querySelectorAll("[data-yon]").forEach((e) => e.classList.toggle("basili", y.has(e.dataset.yon)));
}

const pencereAcik = () => $("dAyar").open || $("dKilavuz").open || $("dGuncelle").open || $("dBakim").open;

addEventListener("keydown", (e) => {
  if (e.ctrlKey || e.altKey || e.metaKey) return;
  if (e.code === "Space" && !pencereAcik()) {
    e.preventDefault();
    return dur();
  }
  if (pencereAcik()) return;
  if (e.code in YONLER) {
    e.preventDefault();
    // Basılı tutma tekrarı sayılmaz: Boşluk'tan ya da pencere değişiminden sonra
    // robot ancak tuşa yeniden basılınca yürür
    if (!e.repeat && document.hasFocus()) { basili.add(e.code); tuslariCiz(); gonder(); }
    return;
  }
  if (e.repeat) return;
  if (e.code === "KeyT") return konus(true);
  if (e.code === "KeyK") return korna(true);
  const kademe = /^(?:Digit|Numpad)([1-5])$/.exec(e.code);
  if (kademe) return hizSec(KADEMELER[kademe[1] - 1]);
  ({ KeyL: isikDegistir, KeyG: sabitleDegistir, KeyP: foto, KeyR: video, KeyF: tamEkran,
     KeyO: ayarAc, KeyH: kilavuzAc, KeyM: dinleDegistir, KeyN: gelenTemizDegistir })[e.code]?.();
});
addEventListener("keyup", (e) => {
  if (e.code === "Space" && !pencereAcik()) e.preventDefault();
  if (e.code === "KeyT") konus(false);
  if (e.code === "KeyK") korna(false);
  if (basili.delete(e.code)) { tuslariCiz(); gonder(); }
});
addEventListener("blur", () => { dur(); konus(false); korna(false); });
document.addEventListener("visibilitychange", dur);
addEventListener("contextmenu", (e) => e.preventDefault());
// Fareyle tıklanan düğme odağı tutmasın, yoksa klavye ona gider
addEventListener("click", (e) => { if (!pencereAcik()) e.target.closest("button, input")?.blur(); });

function hizSec(v) {
  hiz = v;
  $("hizYazi").textContent = "%" + v;
  [...$("kademe").children].forEach((b) => b.classList.toggle("secili", +b.textContent === v));
}
KADEMELER.forEach((v) => {
  const b = document.createElement("button");
  b.textContent = v;
  b.addEventListener("click", () => hizSec(v));
  $("kademe").append(b);
});

function isikCiz() {
  $("isikYazi").textContent = isikAcik ? "%" + ayar.parlaklik : "kapalı";
  $("bIsik").classList.toggle("acik", isikAcik);
  $("isik").value = ayar.parlaklik;
}
function isikDegistir() { isikAcik = !isikAcik; isikCiz(); }
$("isik").addEventListener("input", (e) => { ayar.parlaklik = +e.target.value; ayarYaz(); isikCiz(); });
$("bIsik").addEventListener("click", isikDegistir);

function sabitleDegistir() {
  ayar.sabitle = !ayar.sabitle;
  sabitleyici.sifirla();
  ayarYaz();
  ayarUygula();
  bildir(ayar.sabitle ? "Görüntü sabitleme açıldı." : "Görüntü sabitleme kapatıldı.");
}
$("bSabitle").addEventListener("click", sabitleDegistir);
// Güç ayarlanırken görüntü kırpılmaz, kaybolacak kenarlar çerçeve olarak görünür (ciz)
let gucAyarlaniyor = false, gucSuresi = 0;
function gucGoster(kalsin) {
  gucAyarlaniyor = true;
  clearTimeout(gucSuresi);
  if (!kalsin) gucSuresi = setTimeout(() => { gucAyarlaniyor = false; }, 700);
}
let gucTutuluyor = false;
$("sabitGuc").addEventListener("pointerdown", () => { gucTutuluyor = true; gucGoster(true); });
for (const olay of ["pointerup", "pointercancel", "blur"]) {
  addEventListener(olay, () => { if (gucTutuluyor) { gucTutuluyor = false; gucGoster(false); } });
}
$("sabitGuc").addEventListener("input", (e) => {
  ayar.sabitGuc = +e.target.value; ayarYaz(); ayarUygula(); gucGoster(gucTutuluyor);
});

// --- Bağlantı ve göstergeler -------------------------------------------------

function baglan() {
  ws = new WebSocket(`ws://${location.host}/ws`);
  ws.binaryType = "arraybuffer";
  ws.onopen = () => {
    if (ayar.pi) ws.send(JSON.stringify({ t: "pi", pi: ayar.pi }));
    dinleGonder();
  };
  ws.onmessage = ({ data }) => {
    if (data instanceof ArrayBuffer) return new Uint8Array(data, 0, 1)[0] === 2 ? sesGeldi(data) : kare(data);
    const m = JSON.parse(data);
    if (m.t === "durum") { kopruVar = m.kopru; durum = m.d || null; isi = m.isi || [null, null]; goster(); }
    else if (m.t === "kodek") kodekKur(m.k);
    else if (m.t === "ses") sesDurumu(m);
    else if (m.t === "surum") surumGeldi(m.surum);
    else if (m.t === "ayar") { sakliAyar(m.ayar); ayarGeldi = true; }
    else if (m.t === "yayin") yayinGeldi(m);
    else if (m.t === "guncelleme") guncellemeAdimi(m);
    else if (m.t === "robot") robotGeldi(m);
    else if (m.t === "robotGuncelleme") robotAdimi(m);
    else if (m.t === "devredildi") devredildi = true;
    else if (m.t === "ffplay") { ayriPencere = m.acik; if (m.hata) bildir(m.hata); }
  };
  ws.onclose = () => {
    kopruVar = false; durum = null; goster(); sesDurumu({ servis: false });
    if (!devredildi) setTimeout(baglan, 500);
  };
}

const cip = (id, hal) => { $(id).className = "cip " + (hal === null ? "" : hal ? "iyi" : "kotu"); };
const amper = (ma) => (ma < 0 ? "?" : (ma / 1000).toFixed(2) + " A");
let volt = null, kopruOnceki = false, isi = [null, null];

// Boştaki lityum iyon hücrenin gerilimi (V) ve doluluğu (%). Yük altında gerilim düşer,
// bu yüzden yüzde yalnız motorlar bir süre durunca yenilenir.
const DOLULUK = [[3.0, 0], [3.45, 5], [3.68, 10], [3.74, 20], [3.77, 30], [3.79, 40], [3.82, 50],
  [3.87, 60], [3.92, 70], [3.98, 80], [4.06, 90], [4.2, 100]];
const DINLENME_MS = 3000, PI_SICAK = 80;       // °C, Pi 4 bu sıcaklıkta yavaşlamaya başlar
let yuzde = null, sonHareket = -DINLENME_MS;
function doluluk(paket) {
  const v = paket / 3, i = DOLULUK.findIndex(([g]) => g >= v);
  if (i < 1) return i ? 100 : 0;
  const [v0, y0] = DOLULUK[i - 1], [v1, y1] = DOLULUK[i];
  return y0 + (y1 - y0) * (v - v0) / (v1 - v0);
}
function isiCiz(id, c, sinir) {
  $(id).textContent = c == null ? "-" : Math.round(c) + " °C";
  $(id).className = c != null && c >= sinir ? "kotu" : "";
}

function motorCiz(id, v) {
  $(id + "Y").textContent = v === null ? "-" : "%" + v;
  const g = Math.abs(v || 0) / 2;
  $(id).style.cssText = `height:${g}%;top:${v > 0 ? 50 - g : 50}%`;      // ileri yukarı, geri aşağı
}

function goster() {
  const picoVar = kopruVar && durum[0] === 1;
  // Bağlantı yokken basılı kalan tuş, bağlantı gelince robotu birden yürütmesin
  if (!kopruVar) { driftSifirla(); if (basili.size) { basili.clear(); tuslariCiz(); } }
  cip("cKopru", kopruVar);
  if (kopruVar !== kopruOnceki) { kopruOnceki = kopruVar; if (!guncelleniyor) robotHali = null; dugmeCiz(); }
  cip("cPico", kopruVar ? picoVar : null);
  const [, failsafe, sol, sag, mv, maSol, maSag] = picoVar ? durum : [0, 0, null, null, -1, -1, -1];
  motorCiz("mSol", sol);
  motorCiz("mSag", sag);
  $("akimSol").textContent = picoVar ? amper(maSol) : "-";
  $("akimSag").textContent = picoVar ? amper(maSag) : "-";

  if (mv < 0) volt = null;
  else volt = volt === null ? mv / 1000 : volt * 0.8 + mv / 1000 * 0.2;
  const dusuk = volt !== null && volt < ayar.volt;
  $("volt").textContent = volt === null ? "-" : volt.toFixed(1) + " V";
  const simdi = performance.now();
  if (sol || sag) sonHareket = simdi;
  if (volt === null) yuzde = null;
  else if (yuzde === null) yuzde = doluluk(volt);
  else if (simdi - sonHareket >= DINLENME_MS) yuzde += (doluluk(volt) - yuzde) * 0.03;
  $("bataryaDolu").style.width = (yuzde === null ? 0 : Math.max(4, yuzde)) + "%";
  $("bataryaYuzde").textContent = yuzde === null ? "" : "%" + Math.round(yuzde);
  isiCiz("isiPi", kopruVar ? isi[0] : null, PI_SICAK);
  isiCiz("isiPico", kopruVar ? isi[1] : null, 70);
  $("bataryaDolu").className = dusuk ? "kotu" : "";
  $("batarya").title = volt === null ? (picoVar ? "Ölçülemiyor" : "Ölçüm bekleniyor")
    : dusuk ? "Düşük, sürmeyi bırak ve şarj et" : "Yüzde tahmindir, robot durunca yenilenir";

  const u = devredildi ? "Arayüz başka bir pencerede açıldı, bu pencereyi kapat"
    : ws?.readyState !== WebSocket.OPEN ? "Program kapandı, yeniden aç"
    : !kopruVar ? "Robotla bağlantı yok"
    : !picoVar ? "Motor kartı cevap vermiyor"
    : dusuk ? `Batarya düşük: ${volt.toFixed(1)} V`
    : isi[0] >= PI_SICAK ? `Raspberry Pi çok ısındı: ${Math.round(isi[0])} °C`
    : failsafe && basili.size ? "Motorlar güvenlik için durdu" : "";
  $("uyari").hidden = !u;
  $("uyari").textContent = u;
}

// --- Kamera ------------------------------------------------------------------

const tuval = $("goruntu"), cizim = tuval.getContext("2d");
let cozucu = null, kodek = null, sonKare = 0, bekleyen = null, kareSay = 0, gelenSay = 0, ayriPencere = false, kameraHata = "";

let cozucuZamani = 0;
function kodekKur(k) {
  cozucuZamani = performance.now();
  kodek = k;
  sabitleyici.sifirla();
  if (cozucu && cozucu.state !== "closed") cozucu.close();
  cozucu = null;
  if (!("VideoDecoder" in window)) { kameraHata = "Tarayıcı bu görüntüyü çözemiyor."; return; }
  cozucu = new VideoDecoder({
    output: (f) => {
      if (!bekleyen) requestAnimationFrame(ciz);
      bekleyen?.close();                       // yalnız en yeni kare çizilir
      bekleyen = f;
      kareSay++; sonKare = performance.now(); kameraHata = "";
    },
    error: (h) => { kameraHata = h.message; cozucu = null; },
  });
  try {
    // Donanım çözücüleri birkaç kare bekletebiliyor; 720p için yazılım yeterli ve gecikmesiz
    cozucu.configure({ codec: k, optimizeForLatency: true, hardwareAcceleration: "prefer-software" });
  } catch (h) { kameraHata = h.message; cozucu = null; }
}

function kare(veri) {
  const anahtar = new Uint8Array(veri, 0, 1)[0] === 1;
  gelenSay++;
  if (!cozucu && kodek && anahtar) kodekKur(kodek);     // hatadan sonra yeniden kur
  if (!cozucu || cozucu.state !== "configured") return;
  if (cozucu.decodeQueueSize > 8) { cozucu.reset(); kodekKur(kodek); }   // birikmeyi at
  try {
    cozucu.decode(new EncodedVideoChunk({ type: anahtar ? "key" : "delta",
      timestamp: Math.round(performance.now() * 1000), data: new Uint8Array(veri, 1) }));
  } catch { /* anahtar kare bekleniyor */ }
}

// pay: her kenardan kaybolan oran. O kenarları karartır, kalan kısmı çerçeveler.
function kaybolaniCiz(pay) {
  const { width: g, height: y } = tuval, x0 = g * pay, y0 = y * pay;
  cizim.beginPath();
  cizim.rect(0, 0, g, y);
  cizim.rect(x0, y0, g - 2 * x0, y - 2 * y0);
  cizim.fillStyle = "#000a";
  cizim.fill("evenodd");
  cizim.strokeStyle = "#ffb224";
  cizim.lineWidth = g / 400;
  cizim.strokeRect(x0, y0, g - 2 * x0, y - 2 * y0);
}

function ciz() {
  const f = bekleyen;
  bekleyen = null;
  if (!f) return;
  if (tuval.width !== f.displayWidth || tuval.height !== f.displayHeight) {
    tuval.width = f.displayWidth; tuval.height = f.displayHeight;
    sabitleyici.sifirla();
  }
  let kirpma = null;
  try { if (ayar.sabitle) kirpma = sabitleyici.hesapla(f); } catch { /* sabitlemeden çiz, görüntü kaybolmasın */ }
  if (kirpma && gucAyarlaniyor) {
    cizim.drawImage(f, 0, 0);
    kaybolaniCiz(eisKirpma(ayar.sabitGuc) / 2);
  } else if (kirpma) {
    const [sx, sy, sw, sh] = kirpma;
    cizim.drawImage(
      f,
      sx * f.displayWidth, sy * f.displayHeight,
      sw * f.displayWidth, sh * f.displayHeight,
      0, 0, tuval.width, tuval.height,
    );
  } else {
    cizim.drawImage(f, 0, 0);
  }
  f.close();
}

let sonSaniye = performance.now();
setInterval(() => {
  const simdi = performance.now(), canli = simdi - sonKare < 1500 && sonKare > 0;
  $("fps").textContent = canli ? Math.round(kareSay * 1000 / (simdi - sonSaniye)) + " kare/sn" : "-";
  // Kareler geliyor ama çözücü susmuşsa yeniden kur
  if (gelenSay && kodek && simdi - Math.max(sonKare, cozucuZamani) > 3000) kodekKur(kodek);
  kareSay = gelenSay = 0; sonSaniye = simdi;
  cip("cKamera", canli || (ayriPencere ? null : false));
  $("bosGoruntu").hidden = canli;
  $("bosBaslik").textContent = ayriPencere ? "Görüntü ayrı pencerede" : sonKare ? "Görüntü kesildi" : "Kamera bekleniyor";
  $("bosMetin").textContent = ayriPencere ? "O pencereyi kapatınca görüntü buraya döner. Sürmek için bu pencereye tıkla."
    : kameraHata ? `Görüntü çözülemedi: ${kameraHata} Ayarlar'dan ayrı pencerede açabilirsin.`
    : "Robot açık ve Cat6 takılıysa görüntü kendiliğinden gelir.";
  $("odak").textContent = document.hasFocus() ? "" : "Sürmek için bu pencereye tıkla";
}, 1000);

// --- Kayıt -------------------------------------------------------------------

let bildirimSuresi, kaydedici = null, kayitBasi = 0;
function bildir(metin) {
  $("bildirim").textContent = metin;
  $("bildirim").hidden = false;
  clearTimeout(bildirimSuresi);
  bildirimSuresi = setTimeout(() => { $("bildirim").hidden = true; }, 5000);
}
async function kaydet(tur, blob) {
  try {
    const c = await fetch("/kaydet?tur=" + tur, { method: "POST", body: blob });
    const metin = await c.text();
    bildir(c.ok ? "Kaydedildi: " + metin : "Kaydedilemedi: " + metin);
  } catch { bildir("Kaydedilemedi."); }
}

// Kayıtlar ekranda görünen yönde olsun diye 180° ayarı burada da uygulanır
const kopya = document.createElement("canvas");
function kopyala() {
  kopya.width = tuval.width; kopya.height = tuval.height;
  const c = kopya.getContext("2d");
  if (ayar.cevir) { c.translate(kopya.width, kopya.height); c.rotate(Math.PI); }
  c.drawImage(tuval, 0, 0);
}
function foto() {
  if (!sonKare) return bildir("Henüz görüntü yok.");
  kopyala();
  kopya.toBlob((b) => kaydet("foto", b), "image/jpeg", 0.92);
}
function video() {
  if (kaydedici) return kaydedici.stop();
  if (!sonKare) return bildir("Henüz görüntü yok.");
  kopyala();
  const parca = [], sayac = setInterval(kopyala, 40);
  const yayin = kopya.captureStream(25);
  sesIzi()?.forEach((iz) => yayin.addTrack(iz));
  kaydedici = new MediaRecorder(yayin, { mimeType: "video/webm", videoBitsPerSecond: 5e6 });
  kaydedici.ondataavailable = (e) => parca.push(e.data);
  kaydedici.onstop = () => {
    clearInterval(sayac);
    kaydedici = null;
    $("bVideo").classList.remove("acik");
    $("kayitIsareti").hidden = true;
    kaydet("video", new Blob(parca, { type: "video/webm" }));
  };
  kaydedici.start(1000);
  kayitBasi = performance.now();
  $("bVideo").classList.add("acik");
  $("kayitIsareti").hidden = false;
}
$("bFoto").addEventListener("click", foto);
$("bVideo").addEventListener("click", video);
addEventListener("beforeunload", (e) => { if (kaydedici) e.preventDefault(); });

// --- Pencereler ----------------------------------------------------------------

function tamEkran() { document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen(); }
function kilavuzAc() { dur(); konus(false); korna(false); $("dKilavuz").showModal(); }
function ayarAc() {
  dur(); konus(false); korna(false);
  $("aPi").value = ayar.pi || "192.168.50.2";
  $("aHiz").value = ayar.hiz; $("aDonus").value = ayar.donus; $("aVolt").value = ayar.volt;
  $("aGelistirici").checked = ayar.gelistirici;
  $("aCevir").checked = ayar.cevir; $("aSabitle").checked = ayar.sabitle; $("aCizgi").checked = ayar.cizgi;
  $("dAyar").returnValue = "";
  $("dAyar").showModal();
  sesAyarAc();
}
function ayarUygula() {
  document.body.classList.toggle("cevir", ayar.cevir);
  $("kilavuzCizgi").toggleAttribute("hidden", !ayar.cizgi);
  $("bSabitle").classList.toggle("acik", ayar.sabitle);
  $("sabitGucAlani").hidden = !ayar.sabitle;
  $("sabitGuc").value = ayar.sabitGuc;
  $("sabitGucY").textContent = `${ayar.sabitGuc}, yakınlaşma %${Math.round(eisKirpma(ayar.sabitGuc) * 100)}`;
  sabitleyici.ayarla(ayar.sabitGuc);
}
$("dAyar").addEventListener("close", () => {
  if ($("dAyar").returnValue !== "kaydet") return;
  const oncekiSabitle = ayar.sabitle;
  Object.assign(ayar, { pi: $("aPi").value.trim(), hiz: +$("aHiz").value, donus: +$("aDonus").value,
    volt: +$("aVolt").value || 9.9, cevir: $("aCevir").checked, sabitle: $("aSabitle").checked,
    cizgi: $("aCizgi").checked, gelistirici: $("aGelistirici").checked });
  if (oncekiSabitle !== ayar.sabitle) sabitleyici.sifirla();
  if (!ayar.gelistirici) ayar.guc = 100;
  sesAyarKaydet(); ayarYaz(); ayarUygula(); piyasaCiz();
  ws?.readyState === WebSocket.OPEN && ws.send(JSON.stringify({ t: "pi", pi: ayar.pi }));
  bildir("Ayarlar kaydedildi.");
});
$("bFfplay").addEventListener("click", () => {
  ws.send(JSON.stringify({ t: "ffplay", acik: true }));
  ayriPencere = true;
  $("dAyar").close();
});
$("bTam").addEventListener("click", tamEkran);
$("bAyar").addEventListener("click", ayarAc);
$("bKilavuz").addEventListener("click", kilavuzAc);

const saat = (ms) => new Date(ms).toISOString().slice(14, 19);
setInterval(() => {
  gonder();
  if (kopruVar && basili.size) surusMs += GONDERME_MS;
  $("sure").textContent = saat(surusMs);
  if (kaydedici) $("kayitSure").textContent = saat(performance.now() - kayitBasi);
}, GONDERME_MS);

hizSec(hiz); isikCiz(); ayarUygula(); goster();
// ses.js yüklendikten sonra bağlan
addEventListener("DOMContentLoaded", baglan);
