"""Run a complete UDS OTA transaction and print a compact trace."""
import hashlib

from .flash import DualSlotFlash
from .link import IsoTpLink
from .server import UdsEcu


def main() -> None:
    flash = DualSlotFlash()
    flash.slots[0].image = b"known-good-v1"
    flash.slots[0].valid = True
    flash.slots[0].version = 1
    ecu = UdsEcu(flash)
    link = IsoTpLink(ecu)
    image = bytes((i * 37 + 11) % 256 for i in range(173))
    trace = []

    def tx(name: str, req: bytes) -> bytes:
        rsp = link.request(req)
        trace.append(f"{name:<18} {req.hex(' ')} -> {rsp.hex(' ')}")
        if rsp[:1] == b"\x7f": raise RuntimeError(f"negative response: {rsp.hex()}")
        return rsp

    tx("extended session", b"\x10\x02")
    seed = tx("seed request", b"\x27\x01")[2:]
    unlock = tx("key response", b"\x27\x02" + ecu.security_key(int.from_bytes(seed, "big")))
    tx("erase inactive", b"\x31\x01\xFF\x00")
    tx("request download", b"\x34\x00" + len(image).to_bytes(4, "big") + hashlib.sha256(image).digest())
    block_size = 48
    for offset in range(0, len(image), block_size):
        chunk = image[offset:offset + block_size]
        tx("transfer data", b"\x36" + bytes((offset // block_size + 1,)) + chunk)
    tx("transfer exit", b"\x37")
    tx("read active slot", b"\x22\xF1\x8C")
    tx("reset", b"\x11\x01")
    print("UDS CAN OTA demo: PASS")
    print(f"active slot={flash.active}, image bytes={len(flash.slots[flash.active].image)}, sha256={hashlib.sha256(flash.slots[flash.active].image).hexdigest()}")
    print("\n".join(trace))


if __name__ == "__main__":
    main()
