"use strict";
// Ses: robotun mikrofonunu dinleme, robotun hoparlöründen konuşma ve korna.
// 16 kHz, 16 bit, tek kanal ham PCM; surus.js'in WebSocket'i üzerinden.

let sesDur = { servis: false }, dinliyor = false, ortam = null, ortamSozu = null;
let konusIstek = false, konusuyor = false, kornaCaliyor = false, mikrofon = null, sonSes = 0;

function ortamKur() {
  ortamSozu ??= (async () => {
    const c = new AudioContext({ sampleRate: 16000, latencyHint: "interactive" });
    await c.audioWorklet.addModule("ses-isle.js");
    const calar = new AudioWorkletNode(c, "calar", { numberOfInputs: 0, outputChannelCount: [1] });
    const dinleKazanc = c.createGain(), sinir = c.createDynamicsCompressor(), kayit = c.createMediaStreamDestination();
    const suzgec = new BiquadFilterNode(c, { type: "highpass", frequency: 80 });   // sabit kayma ve uğultu
    calar.connect(suzgec).connect(dinleKazanc).connect(sinir);   // kısık mikrofonu yükseltirken patlamasın
    sinir.connect(c.destination);
    sinir.connect(kayit);

    const toplar = new AudioWorkletNode(c, "toplar", { numberOfOutputs: 0 });
    const hopKazanc = c.createGain(), mikKazanc = c.createGain(), kornaKazanc = c.createGain();
    mikKazanc.gain.value = kornaKazanc.gain.value = 0;
    // Tarayıcı iki kanalı ortalayabilir, tek taraflı ses yarıya iner: düzeyi eşitle
    mikKazanc.connect(c.createDynamicsCompressor()).connect(hopKazanc);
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
    ortam = { c, calar, dinleKazanc, hopKazanc, mikKazanc, kornaKazanc, kayit };
    kazancUygula();
    return ortam;
  })().catch((h) => { ortamSozu = null; bildir("Ses açılamadı: " + h.message); return null; });
  return ortamSozu.then((o) => { o?.c.resume(); return o; });
}

function kazancUygula() {
  if (!ortam) return;
  // Konuşurken ve kornada dinleme susar, yoksa ses hoparlörden mikrofona dönüp öter
  ortam.dinleKazanc.gain.value = konusuyor || kornaCaliyor ? 0 : ayar.dinleSes / 100;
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
    if (konusuyor) { konusuyor = false; kazancUygula(); sesCiz(); }
    return;
  }
  if (!sesDur.cikis) return bildir(sesNedeni());
  const o = await ortamKur();
  if (!o) return;
  if (!mikrofon) {
    try {
      mikrofon = await navigator.mediaDevices.getUserMedia(
        { audio: { channelCount: 2, echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
      o.c.createMediaStreamSource(mikrofon).connect(o.mikKazanc);
    } catch (h) {
      return bildir(h.name === "NotFoundError" ? "Bilgisayarda mikrofon bulunamadı."
        : "Bilgisayarın mikrofonuna izin verilmedi.");
    }
  }
  if (!konusIstek) return bildir("Mikrofon hazır, konuşmak için T'ye basılı tut.");
  hoparlorUyar();
  konusuyor = true; kazancUygula(); sesCiz();
}

let kornaIstek = false;
async function korna(acik) {
  kornaIstek = acik;
  if (!acik) {
    if (kornaCaliyor) { kornaCaliyor = false; kazancUygula(); sesCiz(); }
    return;
  }
  if (!sesDur.cikis) return bildir(sesNedeni());
  if (!(await ortamKur()) || !kornaIstek) return;
  hoparlorUyar();
  kornaCaliyor = true; kazancUygula(); sesCiz();
}

// --- Görünüm

function sesNedeni() {
  if (!kopruVar && !sesDur.servis) return "Robotla bağlantı yok.";
  if (!sesDur.servis) return "Robotta ses servisi çalışmıyor. Kurmak için: python robot.py ses";
  if (!sesDur.kart) return "Robotta USB ses kartı görünmüyor.";
  if (sesDur.hata) return "Ses kartı hatası: " + sesDur.hata;
  if (!sesDur.mikrofon) return "Bu ses kartında mikrofon girişi yok.";
  return "";
}

function sesDurumu(m) {
  sesDur = m;
  if (!m.cikis) { konus(false); korna(false); }
  sesCiz();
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
  $("sesNot").textContent = sesNedeni() || (ayar.hopVar ? "" : "Hoparlör yokken konuş ve korna duyulmaz.");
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
