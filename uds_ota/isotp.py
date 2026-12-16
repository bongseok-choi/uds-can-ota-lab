"""Small ISO-TP normal-addressing codec for classic CAN (8-byte frames)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CanFrame:
    can_id: int
    data: bytes

    def __post_init__(self) -> None:
        if not 0 <= self.can_id <= 0x7FF:
            raise ValueError("only 11-bit CAN identifiers are supported")
        if not 1 <= len(self.data) <= 8:
            raise ValueError("classic CAN payload must contain 1..8 bytes")


def segment(payload: bytes, can_id: int, block_size: int = 0, st_min: int = 0) -> list[CanFrame]:
    """Segment a UDS payload. FC is emitted by the receiver, not this pure codec."""
    if not payload or len(payload) > 0xFFF:
        raise ValueError("ISO-TP payload length must be in 1..4095")
    if len(payload) <= 7:
        return [CanFrame(can_id, bytes([len(payload)]) + payload)]
    frames = [CanFrame(can_id, bytes([0x10 | (len(payload) >> 8), len(payload) & 0xFF]) + payload[:6])]
    offset, seq = 6, 1
    while offset < len(payload):
        chunk = payload[offset:offset + 7]
        frames.append(CanFrame(can_id, bytes([0x20 | (seq & 0x0F)]) + chunk.ljust(7, b"\x00")))
        offset += len(chunk)
        seq = (seq + 1) & 0x0F
    return frames


def reassemble(frames: list[CanFrame]) -> bytes:
    """Reassemble an already flow-controlled message; reject malformed sequences."""
    if not frames:
        raise ValueError("no frames")
    first = frames[0].data
    kind = first[0] >> 4
    if kind == 0:
        size = first[0] & 0x0F
        if size == 0 or size > len(first) - 1 or len(frames) != 1:
            raise ValueError("malformed single frame")
        return first[1:1 + size]
    if kind != 1 or len(first) < 2:
        raise ValueError("expected single or first frame")
    size = ((first[0] & 0x0F) << 8) | first[1]
    if size <= 7:
        raise ValueError("invalid first-frame length")
    data = bytearray(first[2:])
    expected = 1
    for frame in frames[1:]:
        pci = frame.data[0]
        if pci >> 4 != 2 or (pci & 0x0F) != expected:
            raise ValueError("unexpected consecutive-frame sequence number")
        data.extend(frame.data[1:])
        expected = (expected + 1) & 0x0F
        if len(data) >= size:
            break
    if len(data) < size:
        raise ValueError("truncated ISO-TP message")
    return bytes(data[:size])
