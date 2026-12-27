"use strict";
// Güncelleme penceresi. İndirme ve dosya değişimi programın kendisinde (guncelle.go).

let calisanSurum = null, yeniSurum = null, guncelleniyor = false;

function surumGeldi(s) {
  // Güncellemeden sonra yeni program bağlandı: sayfa da yenilensin
  if (calisanSurum && calisanSurum !== s) return location.reload();
  calisanSurum = s;
  $("surum").textContent = s;
}

function yayinGeldi(m) {
  if (m.yeni) {
    yeniSurum = m;
    $("bGuncelle").textContent = "Güncelle: " + m.yeni;
    $("bGuncelle").classList.add("ana");
    if (m.soruldu) guncelleSor();
  } else if (m.soruldu) bildir(m.hata || `Program güncel (${calisanSurum}).`);
}

function guncellePenceresi(baslik, metin, yuzde, basla) {
  $("gBaslik").textContent = baslik;
  $("gMetin").textContent = metin;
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
    yeniSurum.notlar + "\n\nRobot durur, program birkaç saniye kapanıp yeniden açılır.", null, true);
}

$("bGuncelle").addEventListener("click", () => {
  if (yeniSurum) return guncelleSor();
  if (ws?.readyState !== WebSocket.OPEN) return;
  bildir("Yeni sürüme bakılıyor...");
  ws.send(JSON.stringify({ t: "denetle" }));
});
$("gKapat").addEventListener("click", () => $("dGuncelle").close());
$("gBasla").addEventListener("click", () => {
  if (ws?.readyState !== WebSocket.OPEN) return;
  dur();
  guncelleniyor = true;
  guncellePenceresi("Güncelleniyor", "İndiriliyor...", 0, false);
  ws.send(JSON.stringify({ t: "guncelle" }));
});
$("dGuncelle").addEventListener("cancel", (e) => { if (guncelleniyor) e.preventDefault(); });

function guncellemeAdimi(m) {
  if (m.hata) {
    guncelleniyor = false;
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
