"use strict";
// Güncelleme penceresi. Önce program (guncelle.go), sonra robot (robot.go) yenilenir.

let calisanSurum = null, yeniSurum = null, guncelleniyor = false;
let robotHali = null;                       // bağlı robottaki sürüm, bilinmiyorsa null
let robotSoruldu = false;                   // pencere her açılışta bir kez kendiliğinden sorar
const DEVAM_SURESI = 90000;                 // ms, program yenilendikten sonra robota kendiliğinden geçme

const robotEski = () => !!robotHali?.eksik?.length;

function dugmeCiz() {
  $("bGuncelle").textContent = yeniSurum ? "Güncelle: " + yeniSurum.yeni : robotEski() ? "Güncelle: robot" : "Güncelle";
  $("bGuncelle").classList.toggle("ana", !!yeniSurum || robotEski());
  const h = robotHali;
  $("robotSurum").textContent = !kopruVar ? "bağlı değil" : !h ? "bakılıyor" : h.hata ? "okunamadı"
    : h.yeni ? h.surum + " (program eski)" : robotEski() ? (h.surum || "eski") + " (güncellenecek)" : h.surum;
  $("robotSurum").title = h?.hata || (robotEski() ? "Yenilenecek: " + h.eksik.join(", ") : "");
}

function robotGeldi(m) {
  robotHali = m;
  dugmeCiz();
  const devam = +sessionStorage.getItem("robotaDevam");
  sessionStorage.removeItem("robotaDevam");
  if (!robotEski() || yeniSurum || pencereAcik() || basili.size || kaydedici) return;
  if (Date.now() - devam < DEVAM_SURESI) robotBasla();
  else if (!robotSoruldu && !surusMs) robotSor();     // sürüş başladıysa araya girme, düğme sarı kalır
  robotSoruldu = true;
}

function robotSor() {
  dur(); konus(false); korna(false);
  if (kaydedici) return bildir("Önce video kaydını bitir (R).");
  guncellePenceresi("Robot güncellenecek", `Yenilenecek: ${robotHali.eksik.join(", ")}.\n\n`
    + "Robot durur, birkaç dakika sürebilir. Bitene kadar Cat6'yı ve XT60'ı çekme. Motor yönleri değişmez."
    + (robotHali.eksik.includes("ses paketleri") ? " Ses paketleri için bilgisayar internete bağlı olmalı." : ""), null, true);
}

function robotBasla() {
  dur(); konus(false); korna(false);
  guncelleniyor = true;
  guncellePenceresi("Robot güncelleniyor", "Dosyalar robota gönderiliyor", 5, false);
  ws.send(JSON.stringify({ t: "robotGuncelle" }));
}

function robotAdimi(m) {
  // Robottaki betik paketlerin adını modun adıyla yazar, burada görünmesin
  for (const a of ["adim", "hata"]) m[a] &&= m[a].replace("Piyasa modu", "Ses paketleri").replace(" (Bluetooth paketleri iniyor)", "");
  if (m.bitti) {
    guncelleniyor = false;
    if (!m.hata) robotHali = null;
    dugmeCiz();
    return m.hata ? guncellePenceresi("Robot güncellenemedi", m.hata, null, false)
      : guncellePenceresi("Robot güncellendi", "Hazır, sürebilirsin.", null, false);
  }
  guncelleniyor = true;
  if (m.adim) guncellePenceresi("Robot güncelleniyor", m.adim, m.yuzde, false);
  else if (m.satir) $("gSatir").textContent = m.satir;
}

function surumGeldi(s) {
  // Güncellemeden sonra yeni program bağlandı: sayfa da yenilensin
  if (calisanSurum && calisanSurum !== s) return location.reload();
  calisanSurum = s;
  $("surum").textContent = s;
}

function yayinGeldi(m) {
  if (m.yeni) {
    yeniSurum = m;
    dugmeCiz();
    if (m.soruldu) guncelleSor();
  } else if (m.soruldu) bildir(m.hata || `Program güncel (${calisanSurum}). `
    + (!kopruVar ? "Robot bağlı değil, bağlanınca ona da bakılır." : robotHali?.hata || (robotHali ? "Robot da güncel." : "")));
}

function guncellePenceresi(baslik, metin, yuzde, basla) {
  $("gBaslik").textContent = baslik;
  $("gMetin").textContent = metin;
  $("gSatir").textContent = "";
  $("gCubuk").hidden = yuzde === null;
  $("gDolu").style.width = (yuzde ?? 0) + "%";
  $("gDugmeler").hidden = guncelleniyor;
  $("gBasla").hidden = !basla;
  $("gKapat").textContent = basla ? "Sonra" : "Kapat";
  if (!$("dGuncelle").open) $("dGuncelle").showModal();
}

function guncelleSor() {
  dur(); konus(false); korna(false);
  if (kaydedici) return bildir("Önce video kaydını bitir (R).");
  guncellePenceresi(`Sürüm ${yeniSurum.yeni} hazır`,
    yeniSurum.notlar + "\n\nRobot durur, program birkaç saniye kapanıp yeniden açılır. "
    + (kopruVar ? "Ardından robot da güncellenir, Cat6'yı ve XT60'ı çekme." : "Robot bağlı değil, onu bağlanınca güncellersin."), null, true);
}

$("bGuncelle").addEventListener("click", () => {
  if (yeniSurum) return guncelleSor();
  if (kopruVar && robotEski()) return robotSor();
  if (ws?.readyState !== WebSocket.OPEN) return;
  bildir("Yeni sürüme bakılıyor...");
  ws.send(JSON.stringify({ t: "denetle" }));
});
$("gKapat").addEventListener("click", () => $("dGuncelle").close());
$("gBasla").addEventListener("click", () => {
  if (ws?.readyState !== WebSocket.OPEN) return;
  if (!yeniSurum) return robotBasla();
  dur();
  if (kopruVar) sessionStorage.setItem("robotaDevam", Date.now());
  guncelleniyor = true;
  guncellePenceresi("Güncelleniyor", "İndiriliyor...", 0, false);
  ws.send(JSON.stringify({ t: "guncelle" }));
});
$("dGuncelle").addEventListener("cancel", (e) => { if (guncelleniyor) e.preventDefault(); });

function guncellemeAdimi(m) {
  if (m.hata) {
    guncelleniyor = false;
    sessionStorage.removeItem("robotaDevam");
    return guncellePenceresi("Güncellenemedi", m.hata + "\n\nEski sürümle devam edebilirsin.", null, false);
  }
  if (m.adim === "iniyor") guncellePenceresi("Güncelleniyor", "İndiriliyor...", m.yuzde, false);
  else guncellePenceresi("Güncelleniyor", "Program yeniden açılıyor...", 100, false);
}
// Program geri gelmezse pencere kilitli kalmasın
let kopukSaniye = 0;
setInterval(() => {
  kopukSaniye = guncelleniyor && ws?.readyState !== WebSocket.OPEN ? kopukSaniye + 1 : 0;
  if (kopukSaniye > 45) {
    guncelleniyor = false;
    guncellePenceresi("Program yeniden açılmadı", "Pencereyi kapat, masaüstünden EnkazRobotu'yu yeniden aç.", null, false);
  }
}, 1000);
dugmeCiz();
