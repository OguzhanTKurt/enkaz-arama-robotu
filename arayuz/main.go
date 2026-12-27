// Enkaz Robotu sürüş arayüzü (operatör PC).
//
// Tek dosyalık program: ekranı (web/) kendi içinde taşır, 127.0.0.1'de sunar ve
// Edge'i uygulama penceresi olarak açar. Tarayıcı ile robot arasında aracıdır:
//
//	komut   ekran -WebSocket-> burası -UDP 5006-> Pi köprüsü (20 Hz)
//	durum   Pi köprüsü -UDP-> burası -WebSocket-> ekran
//	kamera  Pi -TCP 5000, H.264-> burası -WebSocket-> ekran (WebCodecs çözer)
//	ses     Pi <-TCP 5001, ham PCM-> burası <-WebSocket-> ekran
//
// Ekran 200 ms susarsa (donma, simge durumuna küçültme) robota "dur" gider.
//
// Windows programını çıkarmak (her işletim sisteminden):
//
//	GOOS=windows GOARCH=amd64 go build -trimpath -ldflags "-s -w -H windowsgui" -o EnkazRobotu.exe .
//
// Simge rsrc_windows_amd64.syso içindedir; winres/ değişirse: go-winres make --arch amd64
package main

import (
	"embed"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"io/fs"
	"log"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"time"

	"github.com/gorilla/websocket"
)

const (
	ilkPort       = 47650
	kameraPortu   = "5000"
	kopruPortu    = "5006"
	gonderme      = 50 * time.Millisecond
	ekranSustu    = 200 * time.Millisecond
	kopruSustu    = 500 * time.Millisecond
	soketYenile   = 1500 * time.Millisecond // bu süre cevap gelmezse robota yeniden bağlan
	kapanmaSuresi = 5 * time.Second         // pencere kapandıktan sonra programın bekleme süresi
)

//go:embed web
var web embed.FS

// mesaj, ekrana giden tek bir WebSocket paketi.
type mesaj struct {
	tur  int
	veri []byte
}

// ekran, açık olan tek arayüz penceresi. Yenisi bağlanırsa eskisinin yerini alır.
type ekran struct {
	ws     *websocket.Conn
	kuyruk chan mesaj
	bitti  chan struct{}
	once   sync.Once

	mu       sync.Mutex
	pi       string
	sol, sag int
	led      int
	sonKomut time.Time
	ffplay   bool // görüntü ayrı pencerede, içerideki yayın kapalı
	dinle    bool // robotun mikrofonu dinleniyor

	sesKuyruk chan []byte // robotun hoparlörüne ve ses servisine gidecek paketler
}

func (e *ekran) kapat() {
	e.once.Do(func() { close(e.bitti); e.ws.Close() })
}

// gonder kuyruğa ekler; kuyruk doluysa false döner.
func (e *ekran) gonder(tur int, veri []byte) bool {
	select {
	case e.kuyruk <- mesaj{tur, veri}:
		return true
	default:
		return false
	}
}

func (e *ekran) json(v any) {
	b, _ := json.Marshal(v)
	e.gonder(websocket.TextMessage, b)
}

func (e *ekran) kapandi() bool {
	select {
	case <-e.bitti:
		return true
	default:
		return false
	}
}

func (e *ekran) adres() string {
	e.mu.Lock()
	defer e.mu.Unlock()
	return e.pi
}

type sunucu struct {
	mu         sync.Mutex
	aktif      *ekran
	sonEkran   time.Time
	adres      string // 127.0.0.1:port
	varsayilan string
}

// bizden, isteğin başka bir web sitesinden değil bu programın sayfasından geldiğini doğrular.
func (s *sunucu) bizden(r *http.Request) bool {
	return r.Host == s.adres && r.Header.Get("Origin") == "http://"+s.adres
}

func sinirla(v, alt, ust int) int { return max(alt, min(ust, v)) }

func (s *sunucu) wsAc(w http.ResponseWriter, r *http.Request) {
	yukselt := websocket.Upgrader{CheckOrigin: s.bizden, WriteBufferSize: 64 << 10}
	ws, err := yukselt.Upgrade(w, r, nil)
	if err != nil {
		return
	}
	e := &ekran{ws: ws, kuyruk: make(chan mesaj, 60), bitti: make(chan struct{}),
		sesKuyruk: make(chan []byte, 25), pi: s.varsayilan}
	s.mu.Lock()
	eski := s.aktif
	s.aktif = e
	s.mu.Unlock()
	if eski != nil {
		eski.json(map[string]any{"t": "devredildi"})
		time.Sleep(100 * time.Millisecond)
		eski.kapat()
	}
	go e.yazici()
	go e.surus()
	go e.kamera()
	go e.ses()
	e.oku()
	e.kapat()
	s.mu.Lock()
	if s.aktif == e {
		s.aktif = nil
	}
	s.sonEkran = time.Now()
	s.mu.Unlock()
}

func (e *ekran) yazici() {
	for {
		select {
		case <-e.bitti:
			return
		case m := <-e.kuyruk:
			e.ws.SetWriteDeadline(time.Now().Add(3 * time.Second))
			if e.ws.WriteMessage(m.tur, m.veri) != nil {
				e.kapat()
				return
			}
		}
	}
}

func (e *ekran) oku() {
	for {
		tur, veri, err := e.ws.ReadMessage()
		if err != nil {
			return
		}
		if tur == websocket.BinaryMessage { // robotun hoparlöründe çalınacak ses
			if len(veri) <= 8192 {
				e.sesYolla(sesPaketi('H', veri))
			}
			continue
		}
		var k struct {
			T             string
			Sol, Sag, Led int
			Pi            string
			Acik          bool
		}
		if json.Unmarshal(veri, &k) != nil {
			continue
		}
		e.mu.Lock()
		switch k.T {
		case "s":
			e.sol, e.sag = sinirla(k.Sol, -100, 100), sinirla(k.Sag, -100, 100)
			e.led, e.sonKomut = sinirla(k.Led, 0, 100), time.Now()
		case "pi":
			if net.ParseIP(k.Pi) != nil {
				e.pi = k.Pi
			}
		case "dinle":
			e.dinle = k.Acik
			e.sesYolla(dinlePaketi(k.Acik))
		case "ffplay":
			e.ffplay = k.Acik
			if k.Acik {
				go e.ffplayAc(e.pi)
			}
		}
		e.mu.Unlock()
	}
}

// surus komutu 20 Hz yollar, köprünün cevabını ekrana iletir.
func (e *ekran) surus() {
	var c net.Conn
	bagliAdres := ""
	defer func() {
		if c != nil {
			e.mu.Lock()
			led := e.led
			e.mu.Unlock()
			for range 3 { // pencere kapandı: robot köprünün süresini beklemeden dursun
				fmt.Fprintf(c, "S,0,0,%d", led)
				time.Sleep(10 * time.Millisecond)
			}
			c.Close()
		}
	}()
	sayac := time.NewTicker(gonderme)
	defer sayac.Stop()
	var acilis, sonCevap time.Time
	var durum []int
	birak := true // bağlantı yeni kuruldu: tuşlar bir kez bırakılmadan robot yürümesin
	tampon := make([]byte, 256)
	for tur := 0; ; tur++ {
		select {
		case <-e.bitti:
			return
		case <-sayac.C:
		}
		if pi := e.adres(); pi != bagliAdres {
			if c != nil {
				fmt.Fprint(c, "S,0,0,0")
				c.Close()
			}
			c, bagliAdres, sonCevap = nil, pi, time.Time{}
		}
		// UDP soketi açıldığı andaki ağ kartına bağlı kalır. Robot kapalıyken açıldıysa
		// komutlar internet kartından gider ve robot açılınca da öyle kalır; bu yüzden
		// cevap gelmedikçe yeniden açılır.
		if c == nil || time.Since(acilis) > soketYenile && time.Since(sonCevap) > soketYenile {
			if c != nil {
				c.Close()
			}
			c, _ = net.Dial("udp", net.JoinHostPort(bagliAdres, kopruPortu)) // ağ yoksa nil
			acilis = time.Now()
		}
		e.mu.Lock()
		sol, sag, led := e.sol, e.sag, e.led
		if time.Since(e.sonKomut) > ekranSustu {
			sol, sag = 0, 0
		}
		e.mu.Unlock()
		if time.Since(sonCevap) > kopruSustu {
			birak = true
		} else if sol == 0 && sag == 0 {
			birak = false
		}
		if birak {
			sol, sag = 0, 0
		}
		if c != nil {
			fmt.Fprintf(c, "S,%d,%d,%d", sol, sag, led) // hata: kablo çekili, durum gösterir
			c.SetReadDeadline(time.Now().Add(5 * time.Millisecond))
			for range 20 {
				n, err := c.Read(tampon)
				if err != nil {
					var ag net.Error
					if errors.As(err, &ag) && ag.Timeout() {
						break
					}
					continue // Windows, ulaşılamayan porta gönderince okumada hata verir
				}
				if d := durumCoz(string(tampon[:n])); d != nil {
					durum, sonCevap = d, time.Now()
				}
			}
		}
		if tur%2 == 0 {
			bagli := time.Since(sonCevap) < kopruSustu
			m := map[string]any{"t": "durum", "kopru": bagli}
			if bagli {
				m["d"] = durum
			}
			e.json(m)
		}
	}
}

// durumCoz: T,<pico>,<failsafe>,<sol>,<sag>,<mV>,<sol mA>,<sag mA>
func durumCoz(s string) []int {
	alan := strings.Split(strings.TrimSpace(s), ",")
	if len(alan) != 8 || alan[0] != "T" {
		return nil
	}
	d := make([]int, 7)
	for i, a := range alan[1:] {
		if _, err := fmt.Sscanf(a, "%d", &d[i]); err != nil {
			return nil
		}
	}
	return d
}

func (s *sunucu) kaydet(w http.ResponseWriter, r *http.Request) {
	uzanti := map[string]string{"foto": "jpg", "video": "webm"}[r.URL.Query().Get("tur")]
	if r.Method != http.MethodPost || !s.bizden(r) || uzanti == "" {
		http.Error(w, "olmaz", http.StatusForbidden)
		return
	}
	klasor := kayitKlasoru()
	yol := filepath.Join(klasor, "robot-"+time.Now().Format("2006-01-02_15-04-05")+"."+uzanti)
	err := os.MkdirAll(klasor, 0o755)
	if err == nil {
		var f *os.File
		if f, err = os.Create(yol); err == nil {
			_, err = io.Copy(f, r.Body)
			err = errors.Join(err, f.Close())
		}
	}
	if err != nil {
		http.Error(w, err.Error(), http.StatusInternalServerError)
		return
	}
	fmt.Fprint(w, yol)
}

func kayitKlasoru() string {
	ev, _ := os.UserHomeDir()
	return filepath.Join(ev, "Videos", "Enkaz Robotu")
}

// pencereAc sayfayı adres çubuksuz bir uygulama penceresinde açar.
func pencereAc(url string) {
	veri, _ := os.UserCacheDir()
	secenek := []string{"--app=" + url, "--user-data-dir=" + filepath.Join(veri, "EnkazRobotu"),
		"--no-first-run", "--no-default-browser-check", "--window-size=1440,860"}
	for _, kok := range []string{"ProgramFiles(x86)", "ProgramFiles", "LocalAppData"} {
		for _, alt := range []string{`Microsoft\Edge\Application\msedge.exe`, `Google\Chrome\Application\chrome.exe`} {
			yol := filepath.Join(os.Getenv(kok), alt)
			if _, err := os.Stat(yol); err == nil && exec.Command(yol, secenek...).Start() == nil {
				return
			}
		}
	}
	exec.Command("rundll32", "url.dll,FileProtocolHandler", url).Start()
}

func main() {
	pi := flag.String("pi", "192.168.50.2", "Pi'nin adresi")
	pencere := flag.Bool("pencere", true, "pencereyi kendisi açsın")
	flag.Parse()

	s := &sunucu{varsayilan: *pi, sonEkran: time.Now().Add(25 * time.Second)}
	var dinle net.Listener
	for port := ilkPort; port < ilkPort+10; port++ {
		s.adres = fmt.Sprintf("127.0.0.1:%d", port)
		var err error
		if dinle, err = net.Listen("tcp", s.adres); err == nil {
			break
		}
		// Program zaten açıksa ikinci kez başlatma, yalnız penceresini aç
		c := http.Client{Timeout: time.Second}
		if r, err := c.Get("http://" + s.adres + "/kimlik"); err == nil {
			b, _ := io.ReadAll(io.LimitReader(r.Body, 64))
			r.Body.Close()
			if string(b) == "enkaz-robotu" {
				if *pencere {
					pencereAc("http://" + s.adres)
				}
				return
			}
		}
	}
	if dinle == nil {
		log.Fatal("boş port bulunamadı")
	}

	sayfa, _ := fs.Sub(web, "web")
	mux := http.NewServeMux()
	mux.Handle("/", http.FileServerFS(sayfa))
	mux.HandleFunc("/ws", s.wsAc)
	mux.HandleFunc("/kaydet", s.kaydet)
	mux.HandleFunc("/kimlik", func(w http.ResponseWriter, _ *http.Request) { fmt.Fprint(w, "enkaz-robotu") })
	go http.Serve(dinle, mux)

	if *pencere {
		pencereAc("http://" + s.adres)
	}
	for { // pencere kapanınca program da kapansın
		time.Sleep(500 * time.Millisecond)
		s.mu.Lock()
		bitti := s.aktif == nil && time.Since(s.sonEkran) > kapanmaSuresi
		s.mu.Unlock()
		if bitti && *pencere {
			return
		}
	}
}
