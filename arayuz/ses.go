package main

import (
	"encoding/binary"
	"encoding/json"
	"io"
	"net"
	"time"

	"github.com/gorilla/websocket"
)

const sesPortu = "5001"

// sesPaketi, Pi'deki ses.py'nin paket düzeni: tür, 2 bayt uzunluk, veri.
func sesPaketi(tur byte, veri []byte) []byte {
	p := make([]byte, 3, 3+len(veri))
	p[0] = tur
	binary.BigEndian.PutUint16(p[1:], uint16(len(veri)))
	return append(p, veri...)
}

// sesYolla robota gidecek sesi kuyruğa koyar. Kuyruk doluysa ses atılır: ses
// bağlantısı takılsa bile sürüş komutlarını okuyan döngü beklememeli.
func (e *ekran) sesYolla(paket []byte) {
	select {
	case e.sesKuyruk <- paket:
	default:
	}
}

// ses, ekran açık kaldıkça robotun ses servisine bağlı kalır.
func (e *ekran) ses() {
	for !e.kapandi() {
		e.sesBaglan(e.adres())
		e.json(map[string]any{"t": "ses", "servis": false})
		select {
		case <-e.bitti:
		case <-time.After(time.Second):
		}
	}
}

func (e *ekran) sesBaglan(pi string) {
	c, err := net.DialTimeout("tcp", net.JoinHostPort(pi, sesPortu), 2*time.Second)
	if err != nil {
		return
	}
	defer c.Close()
	for len(e.sesKuyruk) > 0 { // bağlantı yokken biriken eski ses çalınmasın
		<-e.sesKuyruk
	}
	e.mu.Lock()
	dinle := e.dinle
	e.mu.Unlock()
	c.Write(dinlePaketi(dinle))

	koptu := make(chan struct{})
	defer close(koptu)
	go func() {
		for {
			select {
			case <-koptu:
				return
			case <-e.bitti:
				c.Close()
				return
			case p := <-e.sesKuyruk:
				c.SetWriteDeadline(time.Now().Add(2 * time.Second))
				if _, err := c.Write(p); err != nil {
					c.Close()
					return
				}
			}
		}
	}()

	bas := make([]byte, 3)
	for {
		// Pi saniyede bir durum yollar; susarsa bağlantı kopmuştur
		c.SetReadDeadline(time.Now().Add(3 * time.Second))
		if _, err := io.ReadFull(c, bas); err != nil {
			return
		}
		veri := make([]byte, 1+int(binary.BigEndian.Uint16(bas[1:])))
		if _, err := io.ReadFull(c, veri[1:]); err != nil {
			return
		}
		switch bas[0] {
		case 'M':
			veri[0] = 2 // ekrana giden ikili paketin türü: 0 ve 1 görüntü, 2 ses
			e.gonder(websocket.BinaryMessage, veri)
		case 'D':
			m := map[string]any{}
			if json.Unmarshal(veri[1:], &m) == nil {
				m["t"], m["servis"] = "ses", true
				e.json(m)
			}
		}
		if e.adres() != pi {
			return
		}
	}
}

func dinlePaketi(acik bool) []byte  { return acKapaPaketi('L', acik) }
func piyasaPaketi(acik bool) []byte { return acKapaPaketi('P', acik) }

func acKapaPaketi(tur byte, acik bool) []byte {
	if acik {
		return sesPaketi(tur, []byte("1"))
	}
	return sesPaketi(tur, []byte("0"))
}
