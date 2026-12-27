"use strict";
// Drift sürüşü: dönüşte iç taraf önce sert, sonra yarı güçte ters döner, arka dışa savrulur.
// Hedefler normal sürüşün sınırları içindedir ve Pico'nun rampasından (500 %/sn) yavaş değişir;
// yön değiştiren taraf 0'da bir tur bekler. Böylece motor ve sigorta normalden fazla zorlanmaz.

const DRIFT_DEGISIM = 300;                  // %/sn, tuş basılıyken
const DRIFT_SUZULME = 180;                  // %/sn, tuşlar bırakılınca
const DRIFT_SAVURMA = 700;                  // ms, dönüşün başındaki sert kısım

const drift = { acik: false, son: [0, 0], zaman: 0, donusBasi: 0, yon: "" };

function driftSifirla() { drift.son = [0, 0]; drift.yon = ""; }

// ileri ve donus: -1, 0, 1. Yeni [sol, sağ] tekerlek yüzdesini döner.
function driftAdimi(ileri, donus, hiz, sertlik, simdi) {
  const sn = Math.min(100, simdi - drift.zaman) / 1000;
  drift.zaman = simdi;
  const yon = ileri + "," + donus;
  if (yon !== drift.yon) { drift.yon = yon; drift.donusBasi = simdi; }

  let hedef = donus ? [donus * hiz, -donus * hiz] : [ileri * hiz, ileri * hiz];
  if (ileri && donus) {
    const dis = ileri * hiz, savurma = simdi - drift.donusBasi < DRIFT_SAVURMA;
    const ic = -dis * sertlik / (savurma ? 100 : 200);
    hedef = donus > 0 ? [dis, ic] : [ic, dis];
  }
  const adim = (ileri || donus ? DRIFT_DEGISIM : DRIFT_SUZULME) * sn;
  drift.son = drift.son.map((s, i) => {
    const h = s * hedef[i] < 0 ? 0 : hedef[i];
    return h > s ? Math.min(h, s + adim) : Math.max(h, s - adim);
  });
  return drift.son.map((v) => Math.round(v) + 0);
}
