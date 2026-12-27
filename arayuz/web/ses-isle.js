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
class Toplar extends AudioWorkletProcessor {
  constructor() {
    super();
    this.parca = new Int16Array(320); this.n = 0;
    this.gucSol = this.gucSag = 0; this.hedef = this.pay = 0;   // pay: 0 sol, 1 sağ
  }
  process([giris]) {
    const sol = giris[0], sag = giris[1] ?? sol;
    for (let i = 0; i < 128; i++) {
      let v = 0;
      if (sol) {
        this.gucSol += (sol[i] ** 2 - this.gucSol) * 0.005;       // yaklaşık 12 ms
        this.gucSag += (sag[i] ** 2 - this.gucSag) * 0.005;
        if (this.gucSag > this.gucSol * 2) this.hedef = 1;
        else if (this.gucSol > this.gucSag * 2) this.hedef = 0;
        this.pay += Math.max(-0.01, Math.min(0.01, this.hedef - this.pay));
        v = Math.max(-1, Math.min(1, sol[i] * (1 - this.pay) + sag[i] * this.pay));
      }
      this.parca[this.n++] = v * 32767;
      if (this.n === 320) {
        this.port.postMessage(this.parca.buffer, [this.parca.buffer]);
        this.parca = new Int16Array(320); this.n = 0;
      }
    }
    return true;
  }
}
registerProcessor("calar", Calar);
registerProcessor("toplar", Toplar);
