#!/usr/bin/env python3
"""UDP yankı sunucusu (Raspberry Pi tarafı).

PC'deki rtt_test.py aracının gönderdiği her paketi olduğu gibi geri yollar.
Böylece PC, paketin gidiş-dönüş süresini (RTT) kendi saatiyle ölçebilir;
iki cihazın saatlerinin eşit olması gerekmez.

Kullanım:
    python3 echo_server.py            # 0.0.0.0:5005 dinler
    python3 echo_server.py --port 6000
"""
import argparse
import socket


def main() -> None:
    parser = argparse.ArgumentParser(description="UDP yankı sunucusu")
    parser.add_argument("--host", default="0.0.0.0", help="dinlenecek adres")
    parser.add_argument("--port", type=int, default=5005, help="UDP portu")
    args = parser.parse_args()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 20)
    sock.bind((args.host, args.port))
    print(f"Yankı sunucusu {args.host}:{args.port} üzerinde dinliyor (Ctrl+C ile çık)")

    count = 0
    try:
        while True:
            data, addr = sock.recvfrom(65535)
            sock.sendto(data, addr)
            count += 1
    except KeyboardInterrupt:
        print(f"\nKapatıldı. Geri gönderilen paket: {count}")


if __name__ == "__main__":
    main()
