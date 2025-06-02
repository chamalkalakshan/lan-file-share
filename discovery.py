"""UDP broadcast peer discovery for LAN File Share.

Devices announce themselves every few seconds via UDP broadcast.
Peers that have not been heard from recently are automatically evicted.
"""

import json
import socket
import threading
import time
import uuid


DISCOVERY_PORT = 55432
BROADCAST_INTERVAL = 2.5
PEER_TIMEOUT = 10.0
MSG_TYPE = "lan-share-v1"
MAX_MESSAGE_SIZE = 4096


class PeerDiscovery:
    def __init__(self, device_name: str, server_port: int):
        self.device_id = str(uuid.uuid4())
        self.device_name = device_name
        self.server_port = server_port
        self._peers: dict = {}
        self._lock = threading.Lock()
        self._running = False

    # ------------------------------------------------------------------ public

    def start(self) -> None:
        self._running = True
        threading.Thread(target=self._broadcast_loop, daemon=True, name="lan-broadcast").start()
        threading.Thread(target=self._listen_loop, daemon=True, name="lan-listen").start()

    def stop(self) -> None:
        self._running = False

    def get_peers(self) -> list:
        with self._lock:
            return [
                {k: v for k, v in peer.items() if k != "last_seen"}
                for peer in self._peers.values()
            ]

    # ----------------------------------------------------------------- private

    def _announce_payload(self) -> bytes:
        return json.dumps({
            "type": MSG_TYPE,
            "device_id": self.device_id,
            "device_name": self.device_name,
            "port": self.server_port,
        }).encode("utf-8")

    def _broadcast_loop(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        payload = self._announce_payload()
        while self._running:
            try:
                sock.sendto(payload, ("255.255.255.255", DISCOVERY_PORT))
            except OSError:
                pass
            time.sleep(BROADCAST_INTERVAL)
        sock.close()

    def _listen_loop(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("", DISCOVERY_PORT))
        except OSError as exc:
            print(f"[discovery] Could not bind port {DISCOVERY_PORT}: {exc}")
            return
        sock.settimeout(1.0)

        while self._running:
            try:
                data, addr = sock.recvfrom(MAX_MESSAGE_SIZE)
                self._handle(data, addr[0])
            except socket.timeout:
                self._evict_stale()
            except Exception:
                pass

        sock.close()

    def _handle(self, data: bytes, sender_ip: str) -> None:
        try:
            msg = json.loads(data.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return

        if msg.get("type") != MSG_TYPE:
            return
        peer_id = msg.get("device_id")
        if not peer_id or peer_id == self.device_id:
            return

        with self._lock:
            self._peers[peer_id] = {
                "device_id": peer_id,
                "device_name": msg.get("device_name", "Unknown"),
                "ip": sender_ip,
                "port": int(msg.get("port", 5000)),
                "last_seen": time.monotonic(),
            }

    def _evict_stale(self) -> None:
        cutoff = time.monotonic() - PEER_TIMEOUT
        with self._lock:
            stale = [k for k, v in self._peers.items() if v["last_seen"] < cutoff]
            for k in stale:
                del self._peers[k]
