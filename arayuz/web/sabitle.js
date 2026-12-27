"use strict";
// Gerçek zamanlı elektronik görüntü sabitleme (EIS).
// Her kareyi 320x180 boyutunda analiz eder; üst-orta bölgede yatay ve dikey kenar
// izdüşümleri (1B türev profilleri) üzerinden normalize çapraz korelasyon (NCC) ve
// parabolik alt-piksel tepe hesabı ile (dx, dy) kaymasını < 0,15 px hassasiyetle bulur.
// Parlaklık dalgalanmalarına dayanıklıdır, sıfır kare gecikme ekler (~0,3 ms/kare).

const EIS_W = 320;
const EIS_H = 180;
const EIS_ARAMA = 10;          // 320x180 uzayında tek kare arama yarıçapı (±40 px @ 720p)
const EIS_GUC = 4;             // varsayılan güç, 1..10
// Güç arttıkça kenar payı (zoom) büyür ve sarsıntı daha uzun süre telafi edilir.
// 4: %8 zoom (her kenarda %4 pay), sönüm 0,85 (~0,8 Hz kesim @ 30 fps)
const eisKirpma = (guc) => 0.02 * guc;
const eisSonum = (guc) => 1 - 0.6 / guc;
const EIS_MIN_NCC = 0.72;      // bu güvenin altındaki belirsiz/bulanık kareleri yok say
const EIS_MIN_ENERJI = 1e5;    // çok düz/kenarsız eksende yanlış pik takibini engelle

// Analiz bölgesi (ROI): zeminin ileri sürüşteki optik akışını dışlamak için üst-orta bölge.
const ROI_X0 = 36, ROI_X1 = 284;
const ROI_Y0 = 16, ROI_Y1 = 108;
const ROI_W = ROI_X1 - ROI_X0;
const ROI_H = ROI_Y1 - ROI_Y0;

// Hann penceresi: ROI kenarlarından girip çıkan piksellerin izdüşümü bozmasını önler.
const HANN_X = Float32Array.from({ length: ROI_W }, (_, i) => 0.5 - 0.5 * Math.cos(2 * Math.PI * i / (ROI_W - 1)));
const HANN_Y = Float32Array.from({ length: ROI_H }, (_, i) => 0.5 - 0.5 * Math.cos(2 * Math.PI * i / (ROI_H - 1)));

// Yumuşak sınır: payın %75'ine kadar 1:1 doğrusal telafi, kenara yakın yumuşak fren.
function eisYumusakSinir(deger, pay) {
  const mutlak = Math.abs(deger);
  const esik = pay * 0.75;
  if (mutlak <= esik || pay <= 0) return deger;
  const kalan = pay - esik;
  const yumusak = esik + kalan * Math.tanh((mutlak - esik) / kalan);
  return deger < 0 ? -yumusak : yumusak;
}

// Gri kareden Hann pencereli yatay/dikey 1. türev profillerini çıkarır.
// 1. türev sayesinde otomatik pozlama parlaklık değişimlerinden etkilenmez.
function eisProfiller(gri, w, h, profX, profY) {
  const hamX = new Float32Array(ROI_W);
  const hamY = new Float32Array(ROI_H);

  for (let iy = 0; iy < ROI_H; iy++) {
    const satir = (ROI_Y0 + iy) * w;
    const wy = HANN_Y[iy];
    let sy = 0;
    for (let ix = 0; ix < ROI_W; ix++) {
      const v = gri[satir + ROI_X0 + ix];
      hamX[ix] += v * wy;
      sy += v * HANN_X[ix];
    }
    hamY[iy] = sy;
  }

  // Merkezi türev (kenar vurgusu, ortalama = 0)
  profX[0] = 0; profX[ROI_W - 1] = 0;
  for (let i = 1; i < ROI_W - 1; i++) profX[i] = hamX[i + 1] - hamX[i - 1];
  profY[0] = 0; profY[ROI_H - 1] = 0;
  for (let i = 1; i < ROI_H - 1; i++) profY[i] = hamY[i + 1] - hamY[i - 1];
}

// 1B Normalize Çapraz Korelasyon (NCC) + parabolik alt-piksel tepe hesabı.
// onceki[i] ile simdi[i + kayma] arasındaki en iyi [kayma, ncc] değerini döner.
function eisEsle1B(onceki, simdi, arama) {
  const n = onceki.length;
  const maks = Math.min(arama, (n >> 1) - 2);
  const skorlar = new Float32Array(maks * 2 + 1);

  let enIyi = 0, enSkor = -2;
  for (let d = -maks; d <= maks; d++) {
    const bas = Math.max(1, -d + 1);
    const bit = Math.min(n - 1, n - 1 - d);
    let capraz = 0, e1 = 0, e2 = 0;
    for (let i = bas; i < bit; i++) {
      const a = onceki[i], b = simdi[i + d];
      capraz += a * b;
      e1 += a * a;
      e2 += b * b;
    }
    const payda = Math.sqrt(e1 * e2);
    const skor = (e1 > EIS_MIN_ENERJI && e2 > EIS_MIN_ENERJI && payda > 1e-3) ? capraz / payda : 0;
    skorlar[d + maks] = skor;
    if (skor > enSkor) { enSkor = skor; enIyi = d; }
  }

  // Sıfır kaymaya göre anlamlı iyileşme yoksa bulanık karede gürültü peşinden koşma
  const sifirSkor = skorlar[maks];
  if (Math.abs(enIyi) >= 2 && enSkor < sifirSkor + 0.03) {
    return [0, 0];
  }
  if (Math.abs(enIyi) === 1 && enSkor < sifirSkor + 0.008) {
    enIyi = 0;
    enSkor = sifirSkor;
  }

  let alt = 0;
  if (enIyi > -maks && enIyi < maks) {
    const sol = skorlar[enIyi - 1 + maks];
    const sag = skorlar[enIyi + 1 + maks];
    const payda = sol - 2 * enSkor + sag;
    if (payda < -1e-5) alt = Math.max(-0.5, Math.min(0.5, 0.5 * (sol - sag) / payda));
  }
  return [enIyi + alt, enSkor];
}

// İki gri kare arasındaki [dx, dy, guvenli] kaymasını hesaplar (320x180 uzayında).
function eisKaymaBul(onceki, simdi, w, h) {
  const nw = ROI_X1 - ROI_X0, nh = ROI_Y1 - ROI_Y0;
  const oX = new Float32Array(nw), oY = new Float32Array(nh);
  const sX = new Float32Array(nw), sY = new Float32Array(nh);
  eisProfiller(onceki, w, h, oX, oY);
  eisProfiller(simdi, w, h, sX, sY);
  const [dx, nx] = eisEsle1B(oX, sX, EIS_ARAMA);
  const [dy, ny] = eisEsle1B(oY, sY, EIS_ARAMA);
  return [dx, dy, nx >= EIS_MIN_NCC && ny >= EIS_MIN_NCC];
}

// Durum makinesi: tarayıcıda ve Node.js testlerinde doğrudan kullanılabilir.
function eisOlustur() {
  const nw = ROI_X1 - ROI_X0, nh = ROI_Y1 - ROI_Y0;
  let oncekiX = null, oncekiY = null;
  const yeniX = new Float32Array(nw), yeniY = new Float32Array(nh);
  let ofsetX = 0, ofsetY = 0;
  let kirpma, sonum, payX, payY;
  function ayarla(guc) {
    kirpma = eisKirpma(guc);
    sonum = eisSonum(guc);
    payX = EIS_W * kirpma * 0.5;
    payY = EIS_H * kirpma * 0.5;
  }
  ayarla(EIS_GUC);

  return {
    ayarla,
    sifirla() {
      oncekiX = null;
      oncekiY = null;
      ofsetX = 0;
      ofsetY = 0;
    },
    // gri: EIS_W * EIS_H uzunluğunda Uint8Array (0..255).
    // Tam karedeki kaynak kırpma dikdörtgenini normalize [sx, sy, sw, sh] (0..1) olarak döner.
    adim(gri) {
      eisProfiller(gri, EIS_W, EIS_H, yeniX, yeniY);
      if (!oncekiX) {
        oncekiX = new Float32Array(yeniX);
        oncekiY = new Float32Array(yeniY);
        return [kirpma * 0.5, kirpma * 0.5, 1 - kirpma, 1 - kirpma];
      }

      const [dx, nx] = eisEsle1B(oncekiX, yeniX, EIS_ARAMA);
      const [dy, ny] = eisEsle1B(oncekiY, yeniY, EIS_ARAMA);
      oncekiX.set(yeniX);
      oncekiY.set(yeniY);

      // Güven ağırlıklı yüksek geçiren süzgeç: belirsiz karelerde gürültü enjekte etme
      const wx = nx >= EIS_MIN_NCC ? Math.min(1, (nx - EIS_MIN_NCC) / 0.2) : 0;
      const wy = ny >= EIS_MIN_NCC ? Math.min(1, (ny - EIS_MIN_NCC) / 0.2) : 0;
      ofsetX = (ofsetX + dx * wx) * sonum;
      ofsetY = (ofsetY + dy * wy) * sonum;

      ofsetX = Math.max(-payX * 1.15, Math.min(payX * 1.15, ofsetX));
      ofsetY = Math.max(-payY * 1.15, Math.min(payY * 1.15, ofsetY));

      const telafiX = eisYumusakSinir(ofsetX, payX);
      const telafiY = eisYumusakSinir(ofsetY, payY);
      return [(payX + telafiX) / EIS_W, (payY + telafiY) / EIS_H, 1 - kirpma, 1 - kirpma];
    },
  };
}

// Tarayıcı bağlayıcısı: VideoFrame'i 320x180'e indirgeyip kırpma dikdörtgenini hesaplar.
const sabitleyici = (() => {
  const motor = eisOlustur();
  let analiz = null, ctx = null;
  const gri = new Uint8Array(EIS_W * EIS_H);

  return {
    sifirla: () => motor.sifirla(),
    ayarla: (guc) => motor.ayarla(guc),
    hesapla(kare) {
      if (typeof document === "undefined") return [0, 0, 1, 1];
      if (!analiz) {
        analiz = document.createElement("canvas");
        analiz.width = EIS_W;
        analiz.height = EIS_H;
        ctx = analiz.getContext("2d", { willReadFrequently: true });
      }
      ctx.drawImage(kare, 0, 0, EIS_W, EIS_H);
      const rgba = ctx.getImageData(0, 0, EIS_W, EIS_H).data;
      for (let i = 0, j = 0; i < gri.length; i++, j += 4) {
        gri[i] = (rgba[j] + (rgba[j + 1] << 1) + rgba[j + 2]) >> 2;
      }
      return motor.adim(gri);
    },
  };
})();

if (typeof module !== "undefined" && module.exports) {
  module.exports = { EIS_W, EIS_H, EIS_GUC, eisKirpma, eisKaymaBul, eisOlustur };
}
