package main

import (
	"bytes"
	"fmt"
	"net"
	"os/exec"
	"time"

	"github.com/gorilla/websocket"
)

// kamera, ekran açık kaldıkça Pi'nin H.264 yayınına bağlı kalır.
func (e *ekran) kamera() {
	for !e.kapandi() {
		e.mu.Lock()
		pi, disarida := e.pi, e.ffplay
		e.mu.Unlock()
		if !disarida {
			e.yayin(pi)
		}
		select {
		case <-e.bitti:
		case <-time.After(700 * time.Millisecond):
		}
	}
}

func (e *ekran) yayin(pi string) {
	c, err := net.DialTimeout("tcp", net.JoinHostPort(pi, kameraPortu), 2*time.Second)
	if err != nil {
		return
	}
	defer c.Close()
	var a ayirici
	a.kare = e.kareGonder()
	tampon := make([]byte, 64<<10)
	sure := 5 * time.Second // kamera ilk kareyi vermeden önce açılır, bu 2 saniyeyi geçebiliyor
	for {
		c.SetReadDeadline(time.Now().Add(sure))
		n, err := c.Read(tampon)
		sure = 2 * time.Second
		if err != nil || e.kapandi() {
			return
		}
		a.ekle(tampon[:n])
		e.mu.Lock()
		degisti := e.pi != pi || e.ffplay
		e.mu.Unlock()
		if degisti {
			return
		}
	}
}

// kareGonder kareleri ekrana yollar. Ekran yetişemezse gecikme biriktirmek yerine
// bir sonraki anahtar kareye kadar atlar.
func (e *ekran) kareGonder() func(kare, sps []byte) {
	kodek, atla := "", true
	return func(kare, sps []byte) {
		anahtar := len(sps) >= 4
		if anahtar {
			if k := fmt.Sprintf("avc1.%02X%02X%02X", sps[1], sps[2], sps[3]); k != kodek {
				kodek = k
				e.json(map[string]any{"t": "kodek", "k": k})
			}
			atla = false
		}
		if atla {
			return
		}
		paket := make([]byte, 1, len(kare)+1)
		if anahtar {
			paket[0] = 1
		}
		if !e.gonder(websocket.BinaryMessage, append(paket, kare...)) {
			atla = true
		}
	}
}

// ayirici, Annex B akışını tam karelere böler. sps yalnız anahtar karede doludur.
type ayirici struct {
	kare   func(kare, sps []byte)
	tampon []byte // henüz bitmemiş kare
	ara    int    // başlangıç kodu aramasının kaldığı yer
	resim  bool   // tamponda görüntü dilimi var
	sps    int    // SPS'in tampondaki yeri, yoksa 0
	idr    bool
}

func (a *ayirici) ekle(veri []byte) {
	a.tampon = append(a.tampon, veri...)
	for {
		i := bytes.Index(a.tampon[a.ara:], []byte{0, 0, 1})
		if i < 0 {
			a.ara = max(a.ara, len(a.tampon)-2)
			break
		}
		nal := a.ara + i + 3
		if nal+1 >= len(a.tampon) { // türü henüz gelmedi
			a.ara += i
			break
		}
		tur := a.tampon[nal] & 0x1F
		dilim := tur == 1 || tur == 5
		// Yeni kare: ilk makroblok 0'dan başlayan dilim ya da SPS/PPS/SEI/AUD
		if a.resim && (tur >= 6 && tur <= 9 || dilim && a.tampon[nal+1]&0x80 != 0) {
			bas := nal - 3
			if bas > 0 && a.tampon[bas-1] == 0 {
				bas--
			}
			a.bitir(bas)
			nal -= bas
		}
		switch {
		case dilim:
			a.resim = true
			a.idr = a.idr || tur == 5
		case tur == 7:
			a.sps = nal
		}
		a.ara = nal + 1
	}
	if len(a.tampon) > 4<<20 { // H.264 değil ya da bozuk
		*a = ayirici{kare: a.kare}
	}
}

func (a *ayirici) bitir(son int) {
	var sps []byte
	if a.idr && a.sps > 0 && a.sps+4 <= son {
		sps = a.tampon[a.sps : a.sps+4]
	}
	a.kare(a.tampon[:son], sps)
	a.tampon = append([]byte(nil), a.tampon[son:]...)
	a.resim, a.idr, a.sps = false, false, 0
}

// ffplayAc yedek yoldur: görüntüyü ilk sürüşteki gibi ayrı bir ffplay penceresinde açar.
func (e *ekran) ffplayAc(pi string) {
	time.Sleep(3 * time.Second) // Pi, içerideki yayını bırakıp yeniden dinlemeye geçsin
	err := exec.Command("ffplay", "-hide_banner", "-loglevel", "error", "-f", "h264",
		"-framerate", "30", "-fflags", "nobuffer", "-flags", "low_delay", "-framedrop",
		"-sync", "ext", "-vf", "setpts=0", "-window_title", "Enkaz Robotu - Kamera",
		"tcp://"+net.JoinHostPort(pi, kameraPortu)).Run()
	e.mu.Lock()
	e.ffplay = false
	e.mu.Unlock()
	m := map[string]any{"t": "ffplay", "acik": false}
	if err != nil {
		m["hata"] = "Ayrı pencere açılamadı ya da kapandı (ffplay)."
	}
	e.json(m)
}
