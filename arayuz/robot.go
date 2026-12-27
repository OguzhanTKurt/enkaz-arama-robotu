package main

import (
	"archive/tar"
	"bufio"
	"bytes"
	"compress/gzip"
	"context"
	"crypto/sha256"
	"embed"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os/exec"
	"slices"
	"strconv"
	"strings"
	"time"
)

// Robotun güncellenmesi: Pi ve Pico'nun dosyaları bu programın içinde gelir, yani
// programın sürümü yenilenince robotunkiler de inmiş olur. Robota bağlanınca oradaki
// dosyaların özetlerine bakılır, farklıysa Güncelle düğmesi robotu da yeniler. Dosyalar
// Windows'un kendi ssh'ı ile yollanır; yerine koyma ve geri alma pi/guncelle.py'dedir.
//
// Motor yönleri (pico/ayar.py) pakette yoktur, Pico'dakiler korunur.

const (
	robotOkumaSuresi = 20 * time.Second
	robotSuresi      = 20 * time.Minute // ilk seferde Bluetooth paketleri de iner
)

// Dosyalar derlemeden önce robot/ klasörüne kopyalanır (bkz. robot/.gitignore).
//
//go:embed all:robot
var robotKlasoru embed.FS

// robotDosyalari paketteki dosyaların adı ve içeriği.
func robotDosyalari() map[string][]byte {
	d := map[string][]byte{}
	liste, _ := robotKlasoru.ReadDir("robot")
	for _, g := range liste {
		if g.Name() == ".gitignore" {
			continue
		}
		b, _ := robotKlasoru.ReadFile("robot/" + g.Name())
		d[g.Name()] = bytes.ReplaceAll(b, []byte("\r\n"), []byte("\n"))
	}
	return d
}

func ozet(b []byte) string {
	o := sha256.Sum256(b)
	return hex.EncodeToString(o[:])
}

// robotPaketi dosyaları tar.gz yapar.
func robotPaketi(dosyalar map[string][]byte) []byte {
	var b bytes.Buffer
	gz := gzip.NewWriter(&b)
	t := tar.NewWriter(gz)
	for ad, veri := range dosyalar {
		t.WriteHeader(&tar.Header{Name: ad, Mode: 0o644, Size: int64(len(veri))})
		t.Write(veri)
	}
	t.Close()
	gz.Close()
	return b.Bytes()
}

func (s *sunucu) sshKomutu(ctx context.Context, pi string, arg ...string) *exec.Cmd {
	tum := []string{"-o", "BatchMode=yes", "-o", "ConnectTimeout=6", "-o", "ServerAliveInterval=5",
		"-o", "ServerAliveCountMax=6", "-o", "StrictHostKeyChecking=accept-new"}
	k := exec.CommandContext(ctx, "ssh", append(append(tum, s.sshEk...), append([]string{"pi@" + pi}, arg...)...)...)
	pencereGizle(k)
	return k
}

// sshHatasi ssh'ın hatasını kullanıcının anlayacağı cümleye çevirir.
func sshHatasi(err error, metin string) error {
	switch {
	case errors.Is(err, exec.ErrNotFound):
		return errors.New("Bilgisayarda ssh bulunamadı.")
	case strings.Contains(metin, "Permission denied"):
		return errors.New("Robot bu bilgisayarın SSH anahtarını kabul etmedi.")
	case strings.Contains(metin, "HOST IDENTIFICATION HAS CHANGED"):
		return errors.New("Robotun SSH kimliği değişmiş (Pi'nin kartı yeniden mi kuruldu?).")
	}
	satir := strings.Split(strings.TrimSpace(metin), "\n")
	return fmt.Errorf("Robota SSH ile bağlanılamadı (%s).", strings.TrimSpace(satir[len(satir)-1]))
}

// robotHali robottaki yazılımın bu programdakine göre durumu.
type robotHali struct {
	Surum string   // robota en son yazılan sürüm; elle kurulduysa boş
	Eksik []string // yenilenecek parçalar; boşsa robot güncel
	Yeni  bool     // robot bu programdan daha yeni bir sürümle güncellenmiş
}

// halCoz robotOku'nun komutunun çıktısını yorumlar: ilk satır surum.json, sonrası özetler.
func halCoz(cikti string, dosyalar map[string][]byte) (h robotHali) {
	ilk, kalan, _ := strings.Cut(cikti, "\n")
	var b struct {
		Surum, Pico string
		Piyasa      bool
	}
	json.Unmarshal([]byte(ilk), &b)
	h.Surum = b.Surum
	if dahaYeni(b.Surum, surum) {
		h.Yeni = true
		return h
	}
	robotta := map[string]string{}
	for _, satir := range strings.Split(kalan, "\n") {
		if o, ad, ok := strings.Cut(strings.TrimSpace(satir), " "); ok {
			robotta[strings.TrimLeft(ad, " *")] = o
		}
	}
	for ad, veri := range dosyalar {
		if ad != "main.py" && robotta[ad] != ozet(veri) {
			h.Eksik = append(h.Eksik, "Pi")
			break
		}
	}
	if b.Pico != ozet(dosyalar["main.py"]) {
		h.Eksik = append(h.Eksik, "motor kartı")
	}
	if !b.Piyasa {
		h.Eksik = append(h.Eksik, "ses paketleri")
	}
	return h
}

func (s *sunucu) robotOku(pi string) (h robotHali, err error) {
	ctx, iptal := context.WithTimeout(context.Background(), robotOkumaSuresi)
	defer iptal()
	k := s.sshKomutu(ctx, pi, `cd ~/pi && echo $(cat surum.json 2>/dev/null) && sha256sum *.py *.sh`)
	var hata bytes.Buffer
	k.Stderr = &hata
	cikti, err := k.Output()
	if err != nil {
		return h, sshHatasi(err, hata.String())
	}
	return halCoz(string(cikti), robotDosyalari()), nil
}

// robotBak robottaki sürümü okuyup ekrana yazar. Robot her bağlandığında çalışır.
func (s *sunucu) robotBak(e *ekran) {
	if len(robotDosyalari()) == 0 || s.guncelleniyor.Load() || !s.robotBakiyor.TryLock() {
		return
	}
	defer s.robotBakiyor.Unlock()
	pi := e.adres()
	var h robotHali
	var err error
	for deneme := range 3 { // Pi yeni açıldıysa ssh köprüden sonra hazır olabilir
		if deneme > 0 {
			time.Sleep(5 * time.Second)
		}
		if e.kapandi() || s.guncelleniyor.Load() || e.adres() != pi {
			return
		}
		if h, err = s.robotOku(pi); err == nil {
			break
		}
	}
	m := map[string]any{"t": "robot", "surum": h.Surum, "eksik": h.Eksik, "yeni": h.Yeni}
	if err != nil {
		m["hata"] = err.Error()
	}
	e.json(m)
}

// robotGuncelle robotu durdurur ve yazılımını bu programdakiyle yeniler.
func (s *sunucu) robotGuncelle(e *ekran) {
	if !s.guncelleniyor.CompareAndSwap(false, true) {
		return
	}
	time.Sleep(4 * gonderme) // surus() artık yalnız "dur" yolluyor; robot dursun
	err := s.robotGuncelleDene(e)
	s.guncelleniyor.Store(false)
	s.mu.Lock()
	if s.aktif != nil { // pencere bu arada yenilenmiş olabilir
		e = s.aktif
	}
	s.mu.Unlock()
	m := map[string]any{"t": "robotGuncelleme", "bitti": true}
	if err != nil {
		m["hata"] = err.Error()
	}
	e.json(m)
	s.robotBak(e)
}

func (s *sunucu) robotGuncelleDene(e *ekran) error {
	dosyalar := robotDosyalari()
	if len(dosyalar) == 0 {
		return errors.New("Bu programın içinde robot dosyaları yok.")
	}
	ctx, iptal := context.WithTimeout(context.Background(), robotSuresi)
	defer iptal()
	// Paket yarım gelirse tar hata verir ve robotta hiçbir şey değişmez.
	// -R 1080: Pi, bu bağlantı boyunca paketleri bilgisayarın internetinden indirebilir.
	k := s.sshKomutu(ctx, e.adres(), "-R", "127.0.0.1:1080", fmt.Sprintf(
		`d=$(mktemp -d ~/pi.yeni-XXXXXX) && { tar -xzf - -C "$d" || { rm -rf "$d"; exit 1; }; } && exec python3 -u "$d/guncelle.py" %s %d`,
		surum, time.Now().Unix()))
	k.Stdin = bytes.NewReader(robotPaketi(dosyalar))
	var hataMetni bytes.Buffer
	k.Stderr = &hataMetni
	boru, err := k.StdoutPipe()
	if err == nil {
		err = k.Start()
	}
	if err != nil {
		return sshHatasi(err, err.Error())
	}
	basladi, tamam, robotHatasi := false, false, ""
	satirlar := bufio.NewScanner(boru)
	satirlar.Buffer(nil, 1<<20)
	for satirlar.Scan() {
		tur, metin, _ := strings.Cut(satirlar.Text(), " ")
		m := map[string]any{"t": "robotGuncelleme"}
		switch tur {
		case "ADIM":
			basladi = true
			yuzde, adim, _ := strings.Cut(metin, " ")
			m["yuzde"], _ = strconv.Atoi(yuzde)
			m["adim"] = adim
		case "HATA":
			robotHatasi = metin
			continue
		case "SON":
			tamam = true
			continue
		default:
			m["satir"] = strings.TrimSpace(metin)
		}
		e.json(m)
	}
	io.Copy(io.Discard, boru)
	err = k.Wait()
	switch {
	case robotHatasi != "":
		return errors.New(robotHatasi)
	case tamam:
		return nil
	case basladi:
		return errors.New("Robotla bağlantı koptu. Robot işi kendi bitirir ya da eski sürümde kalır. Kabloya bak, 1 dakika bekle; Güncelle yine sarıysa tekrar bas.")
	case err == nil:
		return errors.New("Robot güncellemeyi başlatmadı.")
	}
	return sshHatasi(err, hataMetni.String())
}

// ekParca -ssh-ek seçeneğini böler (yalnız denemede kullanılır).
func ekParca(s string) []string {
	return slices.DeleteFunc(strings.Split(s, " "), func(p string) bool { return p == "" })
}
