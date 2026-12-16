"""Two-slot flash and boot metadata model."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib


@dataclass
class Slot:
    image: bytes = b""
    valid: bool = False
    version: int = 0


class DualSlotFlash:
    def __init__(self, slot_capacity: int = 256 * 1024) -> None:
        self.slots = [Slot(), Slot()]
        self.active = 0
        self.capacity = slot_capacity
        self.pending = bytearray()
        self.expected_size = 0
        self.expected_digest = b""
        self.next_block = 1
        self.download_open = False

    @property
    def inactive(self) -> int:
        return 1 - self.active

    def begin(self, size: int, digest: bytes) -> None:
        if not 0 < size <= self.capacity or len(digest) != 32:
            raise ValueError("invalid image size or SHA-256 digest")
        self.pending.clear()
        self.expected_size, self.expected_digest = size, digest
        self.next_block = 1
        self.download_open = True

    def write_block(self, counter: int, chunk: bytes) -> None:
        if not self.download_open:
            raise RuntimeError("download is not open")
        if counter != self.next_block:
            raise ValueError("unexpected TransferData block counter")
        if not chunk or len(self.pending) + len(chunk) > self.expected_size:
            raise ValueError("empty or oversized transfer block")
        self.pending.extend(chunk)
        self.next_block = (self.next_block + 1) & 0xFF

    def verify_and_commit(self) -> int:
        if not self.download_open or len(self.pending) != self.expected_size:
            raise ValueError("download length mismatch")
        if hashlib.sha256(self.pending).digest() != self.expected_digest:
            raise ValueError("image digest mismatch")
        target = self.inactive
        self.slots[target] = Slot(bytes(self.pending), True, self.slots[self.active].version + 1)
        # Atomic metadata update is modeled as one assignment after full verification.
        self.active = target
        self.download_open = False
        self.pending.clear()
        return target

    def abort(self) -> None:
        self.pending.clear()
        self.download_open = False

