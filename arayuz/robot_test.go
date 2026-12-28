package main

import (
	"archive/tar"
	"bytes"
	"compress/gzip"
	"context"
	"crypto/ed25519"
	"crypto/rand"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"slices"
	"strings"
	"testing"

	"golang.org/x/crypto/ssh"
)

func TestRobotDosyalari(t *testing.T) {
	d := robotDosyalari()
	for _, ad := range []string{"guncelle.py", "kur.sh", "kopru.py", "ses.py", "kamera_yayin.sh", "pico_calistir.py", "main.py"} {
		if len(d[ad]) == 0 {
			t.Errorf("%s programın içinde yok (cp ../pi/*.py ../pi/*.sh ../pico/main.py robot/)", ad)
		}
		if bytes.Contains(d[ad], []byte("\r")) {
			t.Errorf("%s içinde Windows satır sonu var", ad)
		}
	}
	if _, var_ := d["ayar.py"]; var_ {
		t.Error("ayar.py pakette olmamalı, motor yönlerini ezer")
	}
}

// robotCiktisi robotun halCoz'a yollayacağı metni kurar.
func robotCiktisi(surum, pico string, piyasa bool, dosyalar map[string][]byte) string {
	b, _ := json.Marshal(map[string]any{"surum": surum, "pico": pico, "piyasa": piyasa})
	metin := string(b) + "\n"
	for ad, veri := range dosyalar {
		metin += ozet(veri) + "  " + ad + "\n"
	}
	return metin
}

func TestHalCoz(t *testing.T) {
	d := map[string][]byte{"ses.py": []byte("a"), "kur.sh": []byte("b"), "main.py": []byte("c")}
	eski := map[string][]byte{"ses.py": []byte("eski"), "kur.sh": []byte("b")}
	pico := ozet(d["main.py"])
	for ad, v := range map[string]struct {
		cikti string
		eksik []string
		yeni  bool
	}{
		"guncel":        {robotCiktisi("1.0.0", pico, true, d), nil, false},
		"elle kurulmus": {"\n" + strings.SplitN(robotCiktisi("", "", false, d), "\n", 2)[1], []string{"motor kartı", "ses paketleri"}, false},
		"eski":          {robotCiktisi("1.0.0", pico, true, eski), []string{"Pi"}, false},
		"pico kalmis":   {robotCiktisi(surum, "", true, d), []string{"motor kartı"}, false},
		"robot yeni":    {robotCiktisi("99.0.0", "", false, eski), nil, true},
	} {
		if h := halCoz(v.cikti, d); !slices.Equal(h.Eksik, v.eksik) || h.Yeni != v.yeni {
			t.Errorf("%s: %+v", ad, h)
		}
	}
}

// sahtePi, robotun yerini tutan SSH sunucusudur; bilgisayarın gerçek ssh'ı bağlanır.
type sahtePi struct {
	port  string
	calis func(komut string, giris io.Reader, cikis io.Writer, b *ssh.ServerConn) uint32
}

func (p *sahtePi) ac(t *testing.T) {
	_, ozel, _ := ed25519.GenerateKey(rand.Reader)
	anahtar, err := ssh.NewSignerFromKey(ozel)
	if err != nil {
		t.Fatal(err)
	}
	ayar := &ssh.ServerConfig{NoClientAuth: true}
	ayar.AddHostKey(anahtar)
	dinle, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { dinle.Close() })
	_, p.port, _ = net.SplitHostPort(dinle.Addr().String())
	go func() {
		for {
			c, err := dinle.Accept()
			if err != nil {
				return
			}
			go p.konus(c, ayar)
		}
	}()
}

func (p *sahtePi) konus(c net.Conn, ayar *ssh.ServerConfig) {
	b, kanallar, istekler, err := ssh.NewServerConn(c, ayar)
	if err != nil {
		return
	}
	go func() {
		for i := range istekler {
			i.Reply(i.Type == "tcpip-forward", nil)
		}
	}()
	for yeni := range kanallar {
		k, istek, err := yeni.Accept()
		if err != nil {
			return
		}
		go func() {
			for i := range istek {
				i.Reply(i.Type == "exec", nil)
				if i.Type == "exec" {
					go func() {
						kod := p.calis(string(i.Payload[4:]), k, k, b)
						k.SendRequest("exit-status", false, binary.BigEndian.AppendUint32(nil, kod))
						k.Close()
					}()
				}
			}
		}()
	}
}

// internettenAl, robotun yaptığı gibi 1080'deki SOCKS5 vekilinden bir sayfa indirir.
func internettenAl(b *ssh.ServerConn, adres string) (string, error) {
	k, istek, err := b.OpenChannel("forwarded-tcpip", ssh.Marshal(struct {
		Adres  string
		Port   uint32
		Kimden string
		KPort  uint32
	}{"127.0.0.1", 1080, "127.0.0.1", 40000}))
	if err != nil {
		return "", err
	}
	defer k.Close()
	go ssh.DiscardRequests(istek)
	ev, kapi, _ := net.SplitHostPort(adres)
	port, _ := net.LookupPort("tcp", kapi)
	k.Write([]byte{5, 1, 0})
	cevap := make([]byte, 10)
	if _, err = io.ReadFull(k, cevap[:2]); err != nil {
		return "", err
	}
	k.Write(append(append([]byte{5, 1, 0, 3, byte(len(ev))}, ev...), byte(port>>8), byte(port)))
	if _, err = io.ReadFull(k, cevap); err != nil || cevap[1] != 0 {
		return "", fmt.Errorf("SOCKS cevabı %v %v", cevap, err)
	}
	fmt.Fprintf(k, "GET / HTTP/1.0\r\nHost: %s\r\n\r\n", adres)
	metin, err := io.ReadAll(k)
	return string(metin), err
}

func TestRobotGuncelleme(t *testing.T) {
	internet := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) { fmt.Fprint(w, "paket burada") }))
	defer internet.Close()
	kurulu := map[string][]byte{}
	senaryo := ""
	p := &sahtePi{}
	p.calis = func(komut string, giris io.Reader, cikis io.Writer, b *ssh.ServerConn) uint32 {
		if strings.Contains(komut, "sha256sum") {
			fmt.Fprint(cikis, robotCiktisi(surum, ozet(kurulu["main.py"]), true, kurulu))
			return 0
		}
		if !strings.Contains(komut, `{ tar -xzf - -C "$d" || { rm -rf "$d"; exit 1; }; } && exec python3 -u "$d/guncelle.py" `+surum+" ") {
			t.Errorf("komut bozuk gitti: %s", komut)
		}
		if senaryo == "hata" {
			fmt.Fprint(cikis, "ADIM 10 Yeni dosyalar hazırlanıyor\nHATA Yeni programlar çalışmadı. Robot eski sürüme geri döndü.\n")
			return 1
		}
		gz, err := gzip.NewReader(giris)
		if err != nil {
			t.Error(err)
			return 1
		}
		for r := tar.NewReader(gz); ; {
			g, err := r.Next()
			if err != nil {
				break
			}
			kurulu[g.Name], _ = io.ReadAll(r)
		}
		fmt.Fprint(cikis, "ADIM 30 Robotun programları yenileniyor\n")
		if senaryo == "kopma" {
			b.Close()
			return 1
		}
		if metin, err := internettenAl(b, strings.TrimPrefix(internet.URL, "http://")); err != nil || !strings.Contains(metin, "paket burada") {
			t.Errorf("robot bilgisayarın internetine çıkamadı: %q %v", metin, err)
		}
		fmt.Fprint(cikis, "  bir satır\nSON\n")
		return 0
	}
	p.ac(t)

	bilinen := filepath.ToSlash(filepath.Join(t.TempDir(), "bilinen"))
	s := &sunucu{sshEk: []string{"-p", p.port, "-o", "UserKnownHostsFile=" + bilinen}}
	e := &ekran{kuyruk: make(chan mesaj, 60), bitti: make(chan struct{}), pi: "127.0.0.1", sunucu: s}
	iletiler := func() (hepsi []map[string]any) {
		for {
			select {
			case m := <-e.kuyruk:
				v := map[string]any{}
				json.Unmarshal(m.veri, &v)
				hepsi = append(hepsi, v)
			default:
				return hepsi
			}
		}
	}

	s.robotBak(e)
	if m := iletiler(); len(m) != 1 || m[0]["eksik"] == nil || m[0]["hata"] != nil {
		t.Fatalf("boş robot eski görünmeli: %v", m)
	}
	for _, d := range []struct{ senaryo, hata string }{
		{"hata", "eski sürüme geri döndü"}, {"kopma", "bağlantı koptu"}, {"", ""},
	} {
		senaryo = d.senaryo
		clear(kurulu)
		s.robotGuncelle(e)
		var bitti, hal map[string]any
		for _, m := range iletiler() {
			if m["bitti"] == true {
				bitti = m
			}
			if m["t"] == "robot" {
				hal = m
			}
		}
		hata, _ := bitti["hata"].(string)
		if bitti == nil || (hata == "") != (d.hata == "") || !strings.Contains(hata, d.hata) {
			t.Errorf("%q: sonuç %v", d.senaryo, bitti)
		}
		if d.senaryo == "" && (hal == nil || hal["eksik"] != nil || hal["surum"] != surum) {
			t.Errorf("güncellemeden sonra robot güncel görünmüyor: %v", hal)
		}
	}
	if s.guncelleniyor.Load() {
		t.Error("güncelleme bitti ama sürüş kilitli kaldı")
	}
	if cikti, err := s.sshKomutu(context.Background(), "127.0.0.1", "sha256sum").CombinedOutput(); err != nil {
		t.Errorf("%v %s", err, cikti)
	}
}

func TestIsiCoz(t *testing.T) {
	d := isiCoz("H,52.1,")
	if d == nil || d[0] == nil || *d[0] != 52.1 || d[1] != nil {
		t.Fatalf("Pico bilinmiyorken: %v", d)
	}
	if d := isiCoz("H,52.1,38.5"); d == nil || d[1] == nil || *d[1] != 38.5 {
		t.Fatalf("ikisi de varken: %v", d)
	}
	for _, s := range []string{"", "T,1,0,0,0,12000,0,0", "H,1"} {
		if isiCoz(s) != nil {
			t.Fatalf("%q kabul edildi", s)
		}
	}
	if durumCoz("H,52.1,38.5") != nil {
		t.Fatal("sıcaklık paketi sürüş durumu sanıldı")
	}
}
