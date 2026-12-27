package main

import (
	"crypto/sha256"
	_ "embed"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

// Güncelleme: GitHub'daki son sürümün yanındaki surum.json okunur; sürüm yeniyse
// ekranda gösterilir. Kullanıcı düğmeye basınca exe indirilir, özeti doğrulanır,
// çalışan exe ".eski" adıyla kenara alınıp yenisi yerine konur ve başlatılır.
// Yeni program cevap vermezse eskisi geri konur ve çalışmaya devam eder.
//
// Sürümleri .github/workflows/arayuz-surum.yml yayımlar.

const (
	yayinAdresi  = "https://github.com/OguzhanTKurt/enkaz-arama-robotu/releases"
	exeAdi       = "EnkazRobotu.exe"
	enBuyukExe   = 200 << 20
	devralSuresi = 20 * time.Second // yeni programın cevap vermesi için
)

// SURUM: ilk satır sürüm numarası, sonrası bu sürümde ne değiştiği.
//
//go:embed SURUM
var surumDosyasi string

// surum testte derleyiciyle değiştirilir (-ldflags "-X main.surum=...").
var surum string

func init() {
	if surum == "" {
		ilk, _, _ := strings.Cut(surumDosyasi, "\n")
		surum = strings.TrimSpace(ilk)
	}
}

type yayin struct {
	Surum  string `json:"surum"`
	Sha256 string `json:"sha256"`
	Boyut  int64  `json:"boyut"`
	Notlar string `json:"notlar"`
}

// surumParca "1.2.3" biçimini sayılara ayırır; başka biçimi kabul etmez.
func surumParca(s string) (p [3]int, ok bool) {
	alan := strings.Split(s, ".")
	if len(alan) != 3 {
		return p, false
	}
	for i, a := range alan {
		n, err := strconv.Atoi(a)
		if err != nil || n < 0 {
			return p, false
		}
		p[i] = n
	}
	return p, true
}

func dahaYeni(aday, simdiki string) bool {
	a, ok1 := surumParca(aday)
	b, ok2 := surumParca(simdiki)
	if !ok1 || !ok2 {
		return false
	}
	for i := range a {
		if a[i] != b[i] {
			return a[i] > b[i]
		}
	}
	return false
}

func (s *sunucu) sonYayin() (y yayin, err error) {
	c := http.Client{Timeout: 10 * time.Second}
	r, err := c.Get(s.kaynak + "/latest/download/surum.json")
	if err != nil {
		return y, errors.New("GitHub'a ulaşılamadı. Bilgisayarın internetine bak.")
	}
	defer r.Body.Close()
	if r.StatusCode != http.StatusOK {
		return y, fmt.Errorf("GitHub'da sürüm bilgisi bulunamadı (%d).", r.StatusCode)
	}
	if err = json.NewDecoder(io.LimitReader(r.Body, 64<<10)).Decode(&y); err != nil {
		return y, errors.New("Sürüm bilgisi okunamadı.")
	}
	if _, ok := surumParca(y.Surum); !ok || len(y.Sha256) != 64 || y.Boyut <= 0 || y.Boyut > enBuyukExe {
		return y, errors.New("Sürüm bilgisi bozuk.")
	}
	return y, nil
}

// denetle yeni sürüm var mı bakar. sorulduysa sonucu hata da olsa ekrana yazar.
func (s *sunucu) denetle(e *ekran, soruldu bool) {
	y, err := s.sonYayin()
	m := map[string]any{"t": "yayin", "soruldu": soruldu}
	if err != nil {
		m["hata"] = err.Error()
	} else if dahaYeni(y.Surum, surum) {
		m["yeni"], m["notlar"] = y.Surum, y.Notlar
	}
	e.json(m)
}

// guncelle robotu durdurur ve programı yeniler. Başarılıysa bu süreç kapanır.
func (s *sunucu) guncelle(e *ekran) {
	if !s.guncelleniyor.CompareAndSwap(false, true) {
		return
	}
	defer s.guncelleniyor.Store(false)
	time.Sleep(4 * gonderme) // surus() artık yalnız "dur" yolluyor; robot dursun
	err := s.guncelleDene(e)
	if err != nil {
		s.mu.Lock()
		e = s.aktif
		if e == nil {
			s.sonHata = err.Error() // pencere yeniden bağlanınca gösterilir
			s.sonEkran = time.Now().Add(10 * time.Second)
		}
		s.mu.Unlock()
		if e != nil {
			e.json(map[string]any{"t": "guncelleme", "hata": err.Error()})
		}
	}
}

func (s *sunucu) guncelleDene(e *ekran) error {
	y, err := s.sonYayin()
	if err != nil {
		return err
	}
	if !dahaYeni(y.Surum, surum) {
		return errors.New("Program zaten güncel.")
	}
	exe, err := os.Executable()
	if err == nil {
		exe, err = filepath.EvalSymlinks(exe)
	}
	if err != nil {
		return err
	}
	yeni, eski := exe+".yeni", exe+".eski"
	defer os.Remove(yeni)
	if err := s.indir(e, y, yeni); err != nil {
		return err
	}

	e.json(map[string]any{"t": "guncelleme", "adim": "kuruluyor"})
	time.Sleep(200 * time.Millisecond)
	os.Remove(eski)
	if err := tasi(exe, eski); err != nil {
		return fmt.Errorf("Program dosyası değiştirilemedi: %w", err)
	}
	if err := tasi(yeni, exe); err != nil {
		return errors.Join(fmt.Errorf("Yeni program yerine konamadı: %w", err), tasi(eski, exe))
	}
	s.kapat() // yeni program aynı adresi devralacak
	surec, err := s.devret(exe, y.Surum)
	if err == nil {
		os.Exit(0)
	}
	if surec != nil {
		surec.Kill()
		surec.Wait()
	}
	os.Remove(exe)
	return errors.Join(fmt.Errorf("Yeni program açılmadı, eskisi geri kondu: %w", err), tasi(eski, exe), s.ac())
}

func (s *sunucu) indir(e *ekran, y yayin, hedef string) error {
	c := http.Client{Timeout: 5 * time.Minute}
	r, err := c.Get(s.kaynak + "/download/v" + y.Surum + "/" + exeAdi)
	if err != nil {
		return errors.New("Yeni sürüm indirilemedi. Bilgisayarın internetine bak.")
	}
	defer r.Body.Close()
	if r.StatusCode != http.StatusOK {
		return fmt.Errorf("Yeni sürüm indirilemedi (%d).", r.StatusCode)
	}
	f, err := os.OpenFile(hedef, os.O_CREATE|os.O_TRUNC|os.O_WRONLY, 0o755)
	if err != nil {
		return fmt.Errorf("Programın klasörüne yazılamıyor: %w", err)
	}
	ozet, inen, sonYuzde := sha256.New(), int64(0), -1
	tampon := make([]byte, 256<<10)
	for err == nil {
		var n int
		n, err = r.Body.Read(tampon)
		inen += int64(n)
		if inen > y.Boyut {
			break
		}
		ozet.Write(tampon[:n])
		if _, yazma := f.Write(tampon[:n]); yazma != nil {
			err = yazma
		}
		if yuzde := int(inen * 100 / y.Boyut); yuzde != sonYuzde {
			sonYuzde = yuzde
			e.json(map[string]any{"t": "guncelleme", "adim": "iniyor", "yuzde": yuzde})
		}
	}
	if err == io.EOF {
		err = nil
	}
	if err = errors.Join(err, f.Close()); err != nil {
		return fmt.Errorf("İndirme yarıda kaldı: %w", err)
	}
	if inen != y.Boyut || !strings.EqualFold(hex.EncodeToString(ozet.Sum(nil)), y.Sha256) {
		return errors.New("İnen dosya doğrulanamadı, kurulmadı.")
	}
	return nil
}

// tasi, virüs tarayıcısı dosyayı kısa süre tutarsa birkaç kez dener.
func tasi(nereden, nereye string) (err error) {
	for range 10 {
		if err = os.Rename(nereden, nereye); err == nil {
			return nil
		}
		time.Sleep(300 * time.Millisecond)
	}
	return err
}

// devret yeni programı başlatır, doğru sürümle cevap verene kadar bekler.
func (s *sunucu) devret(exe, beklenen string) (*os.Process, error) {
	arg := []string{"-devral", s.adres}
	for i := 1; i < len(os.Args); i++ {
		if os.Args[i] == "-devral" {
			i++ // önceki güncellemeden kalan
			continue
		}
		arg = append(arg, os.Args[i])
	}
	komut := exec.Command(exe, arg...)
	if err := komut.Start(); err != nil {
		return nil, err
	}
	bitti := make(chan error, 1)
	go func() { bitti <- komut.Wait() }()
	c := http.Client{Timeout: time.Second}
	for son := time.Now().Add(devralSuresi); time.Now().Before(son); time.Sleep(200 * time.Millisecond) {
		select {
		case <-bitti:
			return nil, errors.New("hemen kapandı")
		default:
		}
		if r, err := c.Get("http://" + s.adres + "/surum"); err == nil {
			b, _ := io.ReadAll(io.LimitReader(r.Body, 64))
			r.Body.Close()
			if string(b) == beklenen {
				return komut.Process, nil
			}
		}
	}
	return komut.Process, errors.New("cevap vermedi")
}

// eskiyiSil önceki sürümü, kapanmasını bekleyerek siler.
func eskiyiSil() {
	exe, err := os.Executable()
	if err != nil {
		return
	}
	for range 20 {
		if err := os.Remove(exe + ".eski"); err == nil || os.IsNotExist(err) {
			return
		}
		time.Sleep(time.Second)
	}
}
