"use strict";
// Ses: robotun mikrofonunu dinleme, robotun hoparlöründen konuşma ve korna.
// 16 kHz, 16 bit, tek kanal ham PCM; surus.js'in WebSocket'i üzerinden.

let sesDur = { servis: false }, dinliyor = false, ortam = null, ortamSozu = null;
const DUZEYLER = ["Hiç", "Az", "Çok"], KUYRUK_MS = 400;   // KUYRUK: bırakınca robotun hoparlöründe kalan ses
let kuyrukBitis = 0;
let konusIstek = false, konusuyor = false, kornaCaliyor = false, mikrofon = null, sonSes = 0;

function ortamKur() {
  ortamSozu ??= (async () => {
    const c = new AudioContext({ sampleRate: 16000, latencyHint: "interactive" });
    const gtcrn = await fetch("gtcrn.wasm").then((y) => y.arrayBuffer()).catch(() => null);
    await c.audioWorklet.addModule("ses-isle.js");
    // Yankı ve gürültü engelleme. Giriş 1'e hoparlöre giden ses verilir; döngüde gecikme düğümü zorunlu.
    const temizle = (duzey, giris, sonra, calinan) => {
      const t = new AudioWorkletNode(c, "temizle", { numberOfInputs: 2, outputChannelCount: [1], processorOptions: { duzey, gtcrn } });
      t.port.onmessage = () => bildir("Gürültü azaltma açılamadı, yalnız yankı engelleniyor.");
      giris.connect(t).connect(sonra);
      calinan.connect(new DelayNode(c, { delayTime: 128 / c.sampleRate })).connect(t, 0, 1);
      return t;
    };
    c.onerror = () => setTimeout(ortamCikisi, 1000);     // çalan hoparlör çıkarıldı
    if (!aygitlar.length) await aygitlariOku();
    await cikisUygula(c, ayar.cikis).catch(() => bildir("Seçili hoparlör açılamadı, varsayılan kullanılıyor."));
    const calar = new AudioWorkletNode(c, "calar", { numberOfInputs: 0, outputChannelCount: [1] });
    const dinleKazanc = c.createGain(), sinir = c.createDynamicsCompressor(), kayit = c.createMediaStreamDestination();
    const suzgec = new BiquadFilterNode(c, { type: "highpass", frequency: 80 });   // sabit kayma ve uğultu
    dinleKazanc.connect(sinir);                          // kısık mikrofonu yükseltirken patlamasın
    const gelenTemiz = temizle(ayar.gelenTemiz, calar.connect(suzgec), dinleKazanc, sinir);
    sinir.connect(c.destination);
    sinir.connect(kayit);

    const toplar = new AudioWorkletNode(c, "toplar", { numberOfOutputs: 0 });
    const hopKazanc = c.createGain(), mikKazanc = c.createGain(), kornaKazanc = c.createGain();
    mikKazanc.gain.value = kornaKazanc.gain.value = 0;
    // Tarayıcı iki kanalı ortalayabilir, tek taraflı ses yarıya iner: düzeyi eşitle
    const mikSinir = c.createDynamicsCompressor();
    mikSinir.connect(hopKazanc);
    const gidenTemiz = temizle(ayar.gidenTemiz, mikKazanc, mikSinir, mikSinir);
    kornaKazanc.connect(hopKazanc);
    hopKazanc.connect(toplar);
    for (const hz of [420, 525]) {
      const o = c.createOscillator();
      o.type = "square"; o.frequency.value = hz;
      o.connect(kornaKazanc); o.start();
    }
    toplar.port.onmessage = ({ data }) => {
      if ((konusuyor || kornaCaliyor) && ws?.readyState === WebSocket.OPEN) ws.send(data);
    };
    ortam = { c, calar, dinleKazanc, hopKazanc, mikKazanc, kornaKazanc, kayit, gelenTemiz, gidenTemiz };
    kazancUygula();
    return ortam;
  })().catch((h) => { ortamSozu = null; bildir("Ses açılamadı: " + h.message); return null; });
  return ortamSozu.then((o) => { o?.c.resume(); return o; });
}

function kazancUygula() {
  if (!ortam) return;
  // Konuşurken ve kornada dinleme susar, yoksa ses hoparlörden mikrofona dönüp öter
  const kuyruk = ayar.gelenTemiz ? kuyrukBitis - performance.now() : 0;
  if (kuyruk > 0) setTimeout(kazancUygula, kuyruk + 1);
  ortam.dinleKazanc.gain.value = konusuyor || kornaCaliyor || kuyruk > 0 ? 0 : ayar.dinleSes / 100;
  ortam.hopKazanc.gain.value = ayar.hopSes / 100;
  ortam.mikKazanc.gain.value = konusuyor ? 1 : 0;
  ortam.kornaKazanc.gain.value = kornaCaliyor ? 0.35 : 0;
}

// --- Dinleme

const dinleGonder = () => {
  if (ws?.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ t: "dinle", acik: dinliyor }));
};
async function dinleDegistir() {
  if (!dinliyor && !sesDur.mikrofon) return bildir(sesNedeni());
  dinliyor = !dinliyor;
  dinleGonder();
  sesCiz();
  if (dinliyor) await ortamKur();
}

function sesGeldi(veri) {
  if (!dinliyor) return;
  const ham = new Int16Array(veri.slice(1)), ses = new Float32Array(ham.length);
  let toplam = 0, orta = 0;
  for (const v of ham) orta += v / ham.length;
  for (let i = 0; i < ham.length; i++) { ses[i] = ham[i] / 32768; toplam += ((ham[i] - orta) / 32768) ** 2; }
  const db = 20 * Math.log10(Math.sqrt(toplam / ham.length) + 1e-6);
  $("sesDolu").style.width = Math.max(0, Math.min(100, (db + 70) * 100 / 60)) + "%";
  sonSes = performance.now();
  ortam?.calar.port.postMessage(ses, [ses.buffer]);
}

const sesIzi = () => (dinliyor && ortam ? ortam.kayit.stream.getAudioTracks() : null);

// --- Konuşma ve korna

const hoparlorUyar = () => { if (!ayar.hopVar) bildir("Robotta hoparlör takılı değilse ses duyulmaz."); };

async function konus(acik) {
  konusIstek = acik;
  if (!acik) {
    if (konusuyor) { konusuyor = false; kuyrukBitis = performance.now() + KUYRUK_MS; kazancUygula(); sesCiz(); }
    return;
  }
  if (!sesDur.cikis) return bildir(sesNedeni());
  const o = await ortamKur();
  if (!o) return;
  if (!mikrofon) {
    try {
      if (!aygitlar.length) await aygitlariOku();
      const akis = await mikrofonIste(ayar.giris);
      if (mikrofon) akis.getTracks().forEach((t) => t.stop());   // bu arada başka basış açmış
      else {
        const dugum = o.c.createMediaStreamSource(akis);
        dugum.connect(o.mikKazanc);
        mikrofon = { akis, dugum };
        akis.getAudioTracks()[0].onended = async () => {      // aygıt çıkarıldı
          await aygitlariOku();
          mikrofonYenile();
        };
        if (!aygitlar.length) {                                  // izin yeni verildi, seçili olan şimdi bulunabilir
          await aygitlarDegisti();
          if (aygitBul("giris", ayar.giris)) mikrofonYenile();
        }
      }
    } catch (h) { return bildir(mikrofonHatasi(h)); }
  }
  if (!konusIstek) return bildir("Mikrofon hazır, konuşmak için T'ye basılı tut.");
  hoparlorUyar();
  konusuyor = true; kazancUygula(); sesCiz();
}

// Açık mikrofonu bırakır; konuşuluyorsa seçili olanla ya da varsayılanla hemen sürdürür
function mikrofonYenile() {
  if (mikrofon) {
    mikrofon.dugum.disconnect();
    for (const t of mikrofon.akis.getTracks()) { t.onended = null; t.stop(); }
    mikrofon = null;
  }
  if (!konusIstek) return;
  konusuyor = false; kazancUygula(); sesCiz();
  konus(true);
}

let kornaIstek = false;
async function korna(acik) {
  kornaIstek = acik;
  if (!acik) {
    if (kornaCaliyor) { kornaCaliyor = false; kuyrukBitis = performance.now() + KUYRUK_MS; kazancUygula(); sesCiz(); }
    return;
  }
  if (!sesDur.cikis) return bildir(sesNedeni());
  if (!(await ortamKur()) || !kornaIstek) return;
  hoparlorUyar();
  kornaCaliyor = true; kazancUygula(); sesCiz();
}

// --- Yankı ve gürültü engelleme: 0 Hiç, 1 Az, 2 Çok

function gelenTemizSec(duzey) {
  ayar.gelenTemiz = duzey; ayarYaz(); temizUygula();
}
function gelenTemizDegistir() {
  gelenTemizSec((ayar.gelenTemiz + 1) % DUZEYLER.length);
  bildir("Robottan gelen seste gürültü engelleme: " + DUZEYLER[ayar.gelenTemiz]);
}
function temizUygula() {
  ortam?.gelenTemiz.port.postMessage(ayar.gelenTemiz);
  ortam?.gidenTemiz.port.postMessage(ayar.gidenTemiz);
  kazancUygula();
  [...$("gelenTemiz").children].forEach((b, i) => b.classList.toggle("secili", i === ayar.gelenTemiz));
}
DUZEYLER.forEach((ad, i) => {
  const b = document.createElement("button");
  b.textContent = ad;
  b.addEventListener("click", () => gelenTemizSec(i));
  $("gelenTemiz").append(b);
});
temizUygula();

// --- Görünüm

function sesNedeni() {
  if (!kopruVar && !sesDur.servis) return "Robotla bağlantı yok.";
  if (!sesDur.servis) return "Robotta ses servisi çalışmıyor. Üstteki Güncelle düğmesi kurar.";
  if (!sesDur.kart) return "Robotta USB ses kartı görünmüyor.";
  if (sesDur.hata) return "Ses kartı hatası: " + sesDur.hata;
  if (!sesDur.mikrofon) return "Bu ses kartında mikrofon girişi yok.";
  return "";
}

function sesDurumu(m) {
  sesDur = m;
  if (!m.cikis) { konus(false); korna(false); }
  sesCiz();
  piyasaDurumu();
}

function sesCiz() {
  const s = sesDur;
  $("bDinle").disabled = !s.mikrofon && !dinliyor;
  $("bKonus").disabled = $("bKorna").disabled = !s.cikis;
  $("bDinle").classList.toggle("acik", dinliyor);
  $("bKonus").classList.toggle("acik", konusuyor);
  $("bKorna").classList.toggle("acik", kornaCaliyor);
  $("sesHal").textContent = !s.servis ? "bağlı değil" : !s.kart ? "kart yok" : s.hata ? "hata"
    : konusuyor ? "konuşuyorsun" : kornaCaliyor ? "korna" : dinliyor ? "dinleniyor" : "hazır";
  $("sesHal").classList.toggle("iyiYazi", !!s.kart && !s.hata);
  $("sesNot").textContent = sesNedeni()
    || (eksik.cikis ? "Seçili hoparlör takılı değil, ses varsayılandan çıkıyor." : "")
    || (eksik.giris ? "Seçili mikrofon takılı değil, varsayılan kullanılıyor." : "") || (ayar.hopVar ? "" : "Hoparlör yokken konuş ve korna duyulmaz.");
}

for (const [id, is_] of [["bKonus", konus], ["bKorna", korna]]) {
  $(id).addEventListener("pointerdown", (e) => { if (e.button === 0) { $(id).setPointerCapture(e.pointerId); is_(true); } });
  for (const olay of ["pointerup", "pointercancel"]) $(id).addEventListener(olay, () => is_(false));
}
$("bDinle").addEventListener("click", dinleDegistir);
for (const id of ["dinleSes", "hopSes"]) {
  $(id).value = ayar[id];
  $(id).addEventListener("input", () => { ayar[id] = +$(id).value; ayarYaz(); kazancUygula(); });
}
$("hopVar").checked = ayar.hopVar;
$("hopVar").addEventListener("change", () => { ayar.hopVar = $("hopVar").checked; ayarYaz(); sesCiz(); });
setInterval(() => { if (performance.now() - sonSes > 400) $("sesDolu").style.width = "0"; }, 200);
sesCiz();
