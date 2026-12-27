// Ses iş parçacığı: robottan gelen sesi çalar, robota gidecek sesi 20 ms'lik parçalara böler.
const HEDEF = 0.06, EN_COK = 0.2;      // s, çalmadan önce biriken ve izin verilen en çok ses

class Calar extends AudioWorkletProcessor {
  constructor() {
    super();
    this.sira = []; this.yer = 0; this.toplam = 0; this.calisiyor = false;
    this.port.onmessage = ({ data }) => {
      this.sira.push(data); this.toplam += data.length;
      if (this.toplam > EN_COK * sampleRate) {          // gecikme birikmesin, eskiyi at
        while (this.toplam > HEDEF * sampleRate) this.at();
      }
    };
  }
  at() { this.toplam -= this.sira[0].length - this.yer; this.sira.shift(); this.yer = 0; }
  process(_, [[cikis]]) {
    if (!this.calisiyor && this.toplam >= HEDEF * sampleRate) this.calisiyor = true;
    if (!this.calisiyor) return true;
    for (let i = 0; i < cikis.length; i++) {
      if (!this.sira.length) { this.calisiyor = false; break; }
      cikis[i] = this.sira[0][this.yer++]; this.toplam--;
      if (this.yer === this.sira[0].length) { this.sira.shift(); this.yer = 0; }
    }
    return true;
  }
}

// Mikrofon sesi yalnız sağdan ya da soldan gelebilir: ses hangi kanalda yüksekse o alınır.
// Toplamak taşırır, ortalamak tek taraflı sesi kısar. Geçiş yumuşaktır, tıkırtı yapmaz.
class KanalSec {
  constructor() { this.gucSol = this.gucSag = 0; this.hedef = this.pay = 0; }   // pay: 0 sol, 1 sağ
  al(sol, sag) {
    this.gucSol += (sol ** 2 - this.gucSol) * 0.005;             // yaklaşık 12 ms
    this.gucSag += (sag ** 2 - this.gucSag) * 0.005;
    if (this.gucSag > this.gucSol * 2) this.hedef = 1;
    else if (this.gucSol > this.gucSag * 2) this.hedef = 0;
    this.pay += Math.max(-0.01, Math.min(0.01, this.hedef - this.pay));
    return sol * (1 - this.pay) + sag * this.pay;
  }
}

class Toplar extends AudioWorkletProcessor {
  constructor() {
    super();
    this.parca = new Int16Array(320); this.n = 0; this.kanal = new KanalSec();
  }
  process([giris]) {
    const sol = giris[0], sag = giris[1] ?? sol;
    for (let i = 0; i < 128; i++) {
      this.parca[this.n++] = sol ? Math.max(-1, Math.min(1, this.kanal.al(sol[i], sag[i]))) * 32767 : 0;
      if (this.n === 320) {
        this.port.postMessage(this.parca.buffer, [this.parca.buffer]);
        this.parca = new Int16Array(320); this.n = 0;
      }
    }
    return true;
  }
}

// --- Yankı ve gürültü engelleme ------------------------------------------------
// PC ile robot aynı odadayken bir tarafın hoparlörü öbür tarafın mikrofonuna girer ve ses
// 200-500 ms'lik bir döngüde ötmeye başlar. Yanki, çalınan sesin mikrofona nasıl döndüğünü
// öğrenip çıkarır (parçalı frekans bölgesi Kalman süzgeci). Döngü yoksa sese dokunmaz.

const BLOK = 128, FN = 512, FK = FN / 2 + 1, PARCA_SAYISI = 80;    // 80 * 8 ms = 640 ms'ye kadar yankı

class Fft {
  constructor(n) {
    this.n = n;
    this.cos = Float64Array.from({ length: n / 2 }, (_, i) => Math.cos(2 * Math.PI * i / n));
    this.sin = Float64Array.from({ length: n / 2 }, (_, i) => Math.sin(2 * Math.PI * i / n));
    this.ters = new Uint16Array(n);
    for (let i = 1, j = 0; i < n; i++) {
      let b = n >> 1;
      for (; j & b; b >>= 1) j ^= b;
      j ^= b;
      this.ters[i] = j;
    }
  }
  don(re, im, geri) {
    const { n, cos, sin, ters } = this;
    for (let i = 0; i < n; i++) {
      const j = ters[i];
      if (i < j) { const a = re[i], b = im[i]; re[i] = re[j]; im[i] = im[j]; re[j] = a; im[j] = b; }
    }
    for (let boy = 2; boy <= n; boy <<= 1) {
      const yari = boy >> 1, adim = n / boy;
      for (let k = 0; k < yari; k++) {
        const c = cos[k * adim], s = geri ? sin[k * adim] : -sin[k * adim];
        for (let p = k; p < n; p += boy) {
          const q = p + yari, x = re[q] * c - im[q] * s, y = re[q] * s + im[q] * c;
          re[q] = re[p] - x; im[q] = im[p] - y; re[p] += x; im[p] += y;
        }
      }
    }
    if (geri) for (let i = 0; i < n; i++) { re[i] /= n; im[i] /= n; }
  }
}

class Yanki {
  constructor() {
    const dizi = () => Array.from({ length: PARCA_SAYISI }, () => new Float64Array(FK));
    this.fft = new Fft(FN);
    this.xr = dizi(); this.xi = dizi();                 // çalınan sesin son blokları
    this.wr = dizi(); this.wi = dizi();                 // öğrenilen yankı yolu
    this.v = dizi(); this.v.forEach((v) => v.fill(1));  // yolun belirsizliği
    this.guc = new Float64Array(FK).fill(1e-2);         // yankı dışındaki sesin gücü
    this.calinan = new Float32Array(FN);
    this.re = new Float64Array(FN); this.im = new Float64Array(FN);
    this.yr = new Float64Array(FK); this.yi = new Float64Array(FK); this.payda = new Float64Array(FK);
    this.bas = 0; this.kisit = 0;
  }
  geri(r, i) {
    const { re, im } = this;
    for (let k = 0; k < FK; k++) { re[k] = r[k]; im[k] = i[k]; }
    for (let k = 1; k < FN / 2; k++) { re[FN - k] = r[k]; im[FN - k] = -i[k]; }
    im[0] = im[FN / 2] = 0;
    this.fft.don(re, im, true);
  }
  // mik: mikrofondan gelen, cal: hoparlörden çıkan blok. Yankısı çıkarılmış sesi mik'e yazar.
  adim(mik, cal) {
    const { fft, re, im, yr, yi, payda, guc } = this, P = PARCA_SAYISI, A2 = 0.998 ** 2, oran = BLOK / FN;
    this.calinan.copyWithin(0, BLOK); this.calinan.set(cal, FN - BLOK);
    re.set(this.calinan); im.fill(0); fft.don(re, im);
    this.bas = (this.bas + P - 1) % P;
    this.xr[this.bas].set(re.subarray(0, FK)); this.xi[this.bas].set(im.subarray(0, FK));

    yr.fill(0); yi.fill(0); payda.fill(0);
    for (let p = 0; p < P; p++) {
      const q = (this.bas + p) % P, xr = this.xr[q], xi = this.xi[q], wr = this.wr[p], wi = this.wi[p], v = this.v[p];
      for (let k = 0; k < FK; k++) {
        yr[k] += xr[k] * wr[k] - xi[k] * wi[k];
        yi[k] += xr[k] * wi[k] + xi[k] * wr[k];
        payda[k] += (xr[k] * xr[k] + xi[k] * xi[k]) * v[k];
      }
    }
    this.geri(yr, yi);
    let once = 0, sonra = 0;                            // yankıdan önceki ve sonraki güç
    const kalan = this.kalan ??= new Float32Array(BLOK);
    for (let i = 0; i < BLOK; i++) {
      kalan[i] = mik[i] - re[FN - BLOK + i];
      once += mik[i] ** 2; sonra += kalan[i] ** 2;
    }
    if (!once) return;                                  // mikrofon kapalıyken öğrendiğini bozmasın
    re.fill(0); im.fill(0); re.set(kalan, FN - BLOK); fft.don(re, im);
    const er = yr, ei = yi;                             // yer yeniden kullanılıyor
    er.set(re.subarray(0, FK)); ei.set(im.subarray(0, FK));
    for (let k = 0; k < FK; k++) {
      guc[k] = Math.max(0.8 * guc[k] + 0.2 * (er[k] * er[k] + ei[k] * ei[k]), 1e-6);
      payda[k] = 1 / (oran * payda[k] + guc[k]);
    }
    for (let p = 0; p < P; p++) {
      const q = (this.bas + p) % P, xr = this.xr[q], xi = this.xi[q], wr = this.wr[p], wi = this.wi[p], v = this.v[p];
      for (let k = 0; k < FK; k++) {
        const m = v[k] * payda[k], kr = m * xr[k], ki = -m * xi[k];
        wr[k] += kr * er[k] - ki * ei[k];
        wi[k] += kr * ei[k] + ki * er[k];
        v[k] = A2 * (1 - oran * m * (xr[k] * xr[k] + xi[k] * xi[k])) * v[k] + (1 - A2) * (wr[k] * wr[k] + wi[k] * wi[k]);
      }
    }
    // Süzgeç parçaları blok boyunu aşmasın; her turda birkaçı düzeltilir
    for (let j = 0; j < 8; j++) {
      const p = this.kisit = (this.kisit + 1) % P;
      this.geri(this.wr[p], this.wi[p]);
      re.fill(0, BLOK); im.fill(0); fft.don(re, im);
      this.wr[p].set(re.subarray(0, FK)); this.wi[p].set(im.subarray(0, FK));
    }
    if (sonra <= once * 4 + 1e-6) mik.set(kalan);       // süzgeç şaştıysa ham ses kalsın
  }
}

// Sesi 5 Hz kaydırır: duyulmaz, ama dönen ses konuşmadan ayrışır ve ötme birikemez.
class Kaydirici {
  constructor() {
    this.T = 65; this.faz = 0;
    this.gecmis = new Float32Array(2 * this.T + 1 + BLOK);
    this.h = [];                                        // Hilbert süzgeci, yalnız tek katsayılar
    for (let i = -this.T; i <= this.T; i += 2) this.h.push([this.T - i, 2 / (Math.PI * i) * (0.54 + 0.46 * Math.cos(Math.PI * i / this.T))]);
  }
  adim(ses) {
    const { gecmis: g, h, T } = this;
    g.copyWithin(0, BLOK); g.set(ses, g.length - BLOK);
    for (let i = 0; i < BLOK; i++) {
      let dik = 0;
      for (const [yer, k] of h) dik += k * g[i + 1 + yer];
      this.faz = (this.faz + 2 * Math.PI * 5 / sampleRate) % (2 * Math.PI);
      ses[i] = g[i + 1 + T] * Math.cos(this.faz) - dik * Math.sin(this.faz);
    }
  }
}

// GTCRN: konuşmayı gürültüden ayıran küçük sinir ağı (gtcrn.wasm, lisansı gtcrn-lisans.txt)
class Gurultu {
  constructor(kod) {
    let w;
    const buyut = (n) => { try { w.c.grow(Math.ceil((n - w.c.buffer.byteLength) / 65536)); return 1; } catch { return 0; } };
    w = new WebAssembly.Instance(new WebAssembly.Module(kod), { a: { a() { throw new Error("gtcrn"); }, b: buyut } }).exports;
    w.d();
    this.w = w; this.durum = w.e(); this.g = w.k(1024); this.c = w.k(1024);
    this.ham = new Float32Array(256); this.eski = new Float32Array(256); this.temiz = new Float32Array(256); this.yari = 0;
  }
  // pay: ham sesten bırakılan oran. Çıkış 32 ms geriden gelir.
  adim(ses, pay) {
    const y = this.yari * BLOK;
    this.ham.set(ses, y);
    if (this.yari) {
      new Float32Array(this.w.c.buffer, this.g, 256).set(this.ham);
      this.w.i(this.durum, this.g, this.c);
      const cikan = new Float32Array(this.w.c.buffer, this.c, 256);
      // ağın çıkışı 256 örnek geridedir, ham ses de o kadar geciktirilip karıştırılır
      for (let i = 0; i < 256; i++) this.temiz[i] = cikan[i] * (1 - pay) + this.eski[i] * pay;
      this.eski.set(this.ham);
    }
    this.yari ^= 1;
    ses.set(this.temiz.subarray(this.yari * BLOK, this.yari * BLOK + BLOK));
  }
}

// Giriş 0: temizlenecek ses, giriş 1: aynı anda hoparlöre giden ses. Düzey 0 (Hiç) sese dokunmaz.
class Temizle extends AudioWorkletProcessor {
  constructor({ processorOptions: { duzey, gtcrn } }) {
    super();
    this.kod = gtcrn; this.kanal = new KanalSec(); this.ses = new Float32Array(BLOK); this.bos = new Float32Array(BLOK);
    this.kur(duzey);
    this.port.onmessage = ({ data }) => this.kur(data);
  }
  kur(duzey) {
    if (duzey && !this.duzey) {
      this.yanki = new Yanki(); this.kaydirici = new Kaydirici();
      this.kazanc = 0.3; this.gucu = 0; this.sessiz = 0;
      try { this.gurultu = new Gurultu(this.kod); } catch { this.gurultu = null; this.port.postMessage("gurultu yok"); }
    }
    this.duzey = duzey;
  }
  process([giris, calinan], [[cikis]]) {
    const { ses } = this, sol = giris[0], sag = giris[1] ?? sol;
    for (let i = 0; i < BLOK; i++) ses[i] = sol ? this.kanal.al(sol[i], sag[i]) : 0;
    if (this.duzey) {
      const cal = calinan[0] ?? this.bos;
      this.sessiz = ses.some(Boolean) || cal.some(Boolean) ? 0 : this.sessiz + 1;
      if (this.sessiz > PARCA_SAYISI) { cikis.fill(0); return true; }   // kullanılmıyor, işlemciyi yorma
      this.yanki.adim(ses, cal);
      this.gurultu?.adim(ses, this.duzey === 1 ? 0.25 : 0);
      this.kaydirici.adim(ses);
      this.bekci(ses);
    }
    cikis.set(ses);
    return true;
  }
  // Süzgeç daha öğrenmeden ses patlarsa kısar, sonra 2-4 saniyede geri açar
  bekci(ses) {
    let g = 0;
    for (const v of ses) g += v * v / BLOK;
    this.gucu += (g - this.gucu) * 0.04;
    if (this.gucu > 0.06) { this.kazanc = this.duzey === 1 ? 0.1 : 0.05; this.gucu = 0; }
    const once = this.kazanc;
    this.kazanc = Math.min(1, once * (this.duzey === 1 ? 1.012 : 1.008));
    for (let i = 0; i < BLOK; i++) ses[i] *= once + (this.kazanc - once) * i / BLOK;
  }
}
registerProcessor("calar", Calar);
registerProcessor("toplar", Toplar);
registerProcessor("temizle", Temizle);
