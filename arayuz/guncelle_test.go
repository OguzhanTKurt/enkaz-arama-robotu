package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/gorilla/websocket"
)

func TestDahaYeni(t *testing.T) {
	for _, d := range []struct {
		aday, simdiki string
		beklenen      bool
	}{
		{"1.1.1", "1.1.0", true}, {"1.10.0", "1.9.9", true}, {"2.0.0", "1.9.9", true},
		{"1.1.0", "1.1.0", false}, {"1.0.9", "1.1.0", false}, {"v1.2.0", "1.1.0", false}, {"", "1.1.0", false},
	} {
		if dahaYeni(d.aday, d.simdiki) != d.beklenen {
			t.Errorf("dahaYeni(%q, %q) yanlış", d.aday, d.simdiki)
		}
	}
}

func TestSurumDosyasi(t *testing.T) {
	if _, ok := surumParca(surum); !ok {
		t.Fatalf("SURUM dosyasının ilk satırı 1.2.3 biçiminde değil: %q", surum)
	}
}

func derle(t *testing.T, hedef, surum, paket string) []byte {
	t.Helper()
	arg := []string{"build", "-o", hedef}
	if surum != "" {
		arg = append(arg, "-ldflags", "-X main.surum="+surum)
	}
	if cikti, err := exec.Command("go", append(arg, paket)...).CombinedOutput(); err != nil {
		t.Fatalf("derlenemedi: %v\n%s", err, cikti)
	}
	b, err := os.ReadFile(hedef)
	if err != nil {
		t.Fatal(err)
	}
	return b
}

// robot, Pi köprüsünün yerini tutar; son sürüş komutunu saklar.
type robot struct {
	mu  sync.Mutex
	son string
}

func (r *robot) komut() string {
	r.mu.Lock()
	defer r.mu.Unlock()
	return r.son
}

func robotAc(t *testing.T) *robot {
	c, err := net.ListenPacket("udp", "127.0.0.1:"+kopruPortu)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { c.Close() })
	r := &robot{}
	go func() {
		b := make([]byte, 256)
		for {
			n, adres, err := c.ReadFrom(b)
			if err != nil {
				if strings.Contains(err.Error(), "closed") {
					return
				}
				continue // Windows: kapanan istemciye yollanan cevabın hatası
			}
			r.mu.Lock()
			r.son = string(b[:n])
			r.mu.Unlock()
			c.WriteTo([]byte("T,1,0,0,0,12000,0,0"), adres)
		}
	}()
	return r
}

// baglan ekranın yerine geçer: 20 Hz komut yollar, gelen iletileri kanala koyar.
func baglan(t *testing.T, adres string) (yolla func(any), gelen chan map[string]any) {
	t.Helper()
	var ws *websocket.Conn
	bekle(t, "programa bağlanma", func() (ok bool) {
		var err error
		ws, _, err = websocket.DefaultDialer.Dial("ws://"+adres+"/ws", http.Header{"Origin": {"http://" + adres}})
		return err == nil
	})
	t.Cleanup(func() { ws.Close() })
	gelen = make(chan map[string]any, 1000)
	go func() {
		defer close(gelen)
		for {
			_, b, err := ws.ReadMessage()
			if err != nil {
				return
			}
			m := map[string]any{}
			if json.Unmarshal(b, &m) == nil && m["t"] != "durum" && m["t"] != "ses" {
				gelen <- m
			}
		}
	}()
	var mu sync.Mutex
	return func(v any) {
		mu.Lock()
		defer mu.Unlock()
		ws.WriteJSON(v)
	}, gelen
}

func bekle(t *testing.T, ne string, kosul func() bool) {
	t.Helper()
	for son := time.Now().Add(30 * time.Second); time.Now().Before(son); time.Sleep(50 * time.Millisecond) {
		if kosul() {
			return
		}
	}
	t.Fatalf("olmadı: %s", ne)
}

func al(adres string) string {
	c := http.Client{Timeout: time.Second}
	r, err := c.Get("http://" + adres)
	if err != nil {
		return ""
	}
	defer r.Body.Close()
	b, _ := io.ReadAll(r.Body)
	return string(b)
}

func bekleIleti(t *testing.T, gelen chan map[string]any, ne string, kosul func(map[string]any) bool) map[string]any {
	t.Helper()
	son := time.After(40 * time.Second)
	for {
		select {
		case m, acik := <-gelen:
			if !acik {
				t.Fatalf("bağlantı kapandı, gelmedi: %s", ne)
			}
			if kosul(m) {
				return m
			}
		case <-son:
			t.Fatalf("gelmedi: %s", ne)
		}
	}
}

func hepsiniKapat(ad string) {
	if runtime.GOOS == "windows" {
		exec.Command("taskkill", "/F", "/IM", ad).Run()
	} else {
		exec.Command("pkill", "-x", ad[:min(15, len(ad))]).Run()
	}
}

// Çalışan programı gerçekten eski sürümden yenisine geçirir.
func TestGuncelleme(t *testing.T) {
	if testing.Short() {
		t.Skip("program derlenir ve çalıştırılır")
	}
	klasor := t.TempDir()
	eskiExe := derle(t, filepath.Join(klasor, "eski.bin"), "1.0.0", ".")
	yeniExe := derle(t, filepath.Join(klasor, "yeni.bin"), "9.9.9", ".")
	bozukKaynak := filepath.Join(klasor, "bozuk.go")
	os.WriteFile(bozukKaynak, []byte("package main\nfunc main() {}\n"), 0o644)
	bozukExe := derle(t, filepath.Join(klasor, "bozuk.bin"), "", bozukKaynak)
	r := robotAc(t)
	adres := "127.0.0.1:47650"

	for _, d := range []struct {
		ad, hata  string
		dosya     []byte
		yanlisSha bool
		internet  bool
	}{
		{"basarili", "", yeniExe, false, true},
		{"ozet tutmuyor", "doğrulanamadı", yeniExe, true, true},
		{"yeni program acilmiyor", "eskisi geri kondu", bozukExe, false, true},
		{"internet yok", "GitHub'a ulaşılamadı", yeniExe, false, false},
	} {
		t.Run(d.ad, func(t *testing.T) {
			ozet := sha256.Sum256(d.dosya)
			if d.yanlisSha {
				ozet[0]++
			}
			yayin := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, istek *http.Request) {
				switch istek.URL.Path {
				case "/latest/download/surum.json":
					json.NewEncoder(w).Encode(map[string]any{"surum": "9.9.9", "boyut": len(d.dosya),
						"sha256": hex.EncodeToString(ozet[:]), "notlar": "deneme"})
				case "/download/v9.9.9/" + exeAdi:
					w.Write(d.dosya)
				default:
					http.NotFound(w, istek)
				}
			}))
			defer yayin.Close()
			if !d.internet {
				yayin.Close()
			}

			ad := "RobotDeneme.exe"
			exe := filepath.Join(t.TempDir(), ad)
			if err := os.WriteFile(exe, eskiExe, 0o755); err != nil {
				t.Fatal(err)
			}
			komut := exec.Command(exe, "-pencere=false", "-pi", "127.0.0.1", "-kaynak", yayin.URL)
			if err := komut.Start(); err != nil {
				t.Fatal(err)
			}
			kapandi := make(chan struct{})
			go func() { komut.Wait(); close(kapandi) }()
			t.Cleanup(func() { hepsiniKapat(ad); time.Sleep(500 * time.Millisecond) })

			yolla, gelen := baglan(t, adres)
			bekleIleti(t, gelen, "yeni sürüm bilgisi", func(m map[string]any) bool {
				return m["t"] == "yayin" && (m["yeni"] == "9.9.9") == d.internet
			})

			// Önce bağlantı kilidi açılsın, sonra W basılı tutulsun
			var mu sync.Mutex
			hiz, dur := 0, make(chan struct{})
			defer close(dur)
			go func() {
				for {
					select {
					case <-dur:
						return
					case <-time.After(50 * time.Millisecond):
						mu.Lock()
						h := hiz
						mu.Unlock()
						yolla(map[string]any{"t": "s", "sol": h, "sag": h, "led": 0})
					}
				}
			}()
			time.Sleep(500 * time.Millisecond)
			mu.Lock()
			hiz = 60
			mu.Unlock()
			bekle(t, "sürüş", func() bool { return r.komut() == "S,60,60,0" })

			yolla(map[string]any{"t": "guncelle"})
			if d.hata == "" {
				bekleIleti(t, gelen, "kurulum adımı", func(m map[string]any) bool {
					if m["hata"] != nil {
						t.Fatal(m["hata"])
					}
					return m["adim"] == "kuruluyor"
				})
				if k := r.komut(); k != "S,0,0,0" {
					t.Errorf("güncelleme sırasında robota giden komut %q", k)
				}
				bekle(t, "yeni sürümün açılması", func() bool { return al(adres+"/surum") == "9.9.9" })
				select {
				case <-kapandi:
				case <-time.After(10 * time.Second):
					t.Error("eski program kapanmadı")
				}
				bekle(t, "eski dosyanın silinmesi", func() bool {
					_, err := os.Stat(exe + ".eski")
					return os.IsNotExist(err)
				})
				if b, _ := os.ReadFile(exe); !bytes.Equal(b, yeniExe) {
					t.Error("program dosyası yeni sürüm değil")
				}
				_, gelen = baglan(t, adres)
				bekleIleti(t, gelen, "yeni sürüm numarası", func(m map[string]any) bool {
					return m["t"] == "surum" && m["surum"] == "9.9.9"
				})
				return
			}

			// Hata ekrana ya hemen gelir ya da pencere yeniden bağlanınca
			var hata string
			for hata == "" {
				m, acik := <-gelen
				if !acik {
					yolla, gelen = baglan(t, adres)
					continue
				}
				if m["t"] == "guncelleme" && m["hata"] != nil {
					hata = m["hata"].(string)
				}
			}
			if !strings.Contains(hata, d.hata) {
				t.Errorf("hata %q, beklenen %q", hata, d.hata)
			}
			if al(adres+"/surum") != "1.0.0" {
				t.Error("eski sürüm çalışmıyor")
			}
			if b, _ := os.ReadFile(exe); !bytes.Equal(b, eskiExe) {
				t.Error("program dosyası eski sürüm değil")
			}
			for _, artik := range []string{".yeni", ".eski"} {
				if _, err := os.Stat(exe + artik); err == nil {
					t.Errorf("%s dosyası kaldı", artik)
				}
			}
		})
	}
}
