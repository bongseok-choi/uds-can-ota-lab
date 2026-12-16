"""UDS ECU state machine for the OTA services used by this lab."""
from __future__ import annotations

import hashlib

from .flash import DualSlotFlash

POSITIVE = 0x40
NRC = 0x7F


class UdsEcu:
    def __init__(self, flash: DualSlotFlash | None = None) -> None:
        self.flash = flash or DualSlotFlash()
        self.session = 1  # default session
        self.unlocked = False
        self.seed: int | None = None
        self.last_error = 0
        self.reset_requested = False

    @staticmethod
    def _negative(sid: int, code: int) -> bytes:
        return bytes((NRC, sid, code))

    def handle(self, request: bytes) -> bytes:
        if not request:
            return b""
        sid, p = request[0], request[1:]
        try:
            if sid == 0x10:
                if len(p) != 1 or p[0] not in (1, 2): return self._negative(sid, 0x12)
                self.session = p[0]
                return bytes((sid + POSITIVE, p[0], 0, 50, 1, 244))
            if sid == 0x27:
                return self._security(p)
            if sid == 0x31:
                return self._routine(p)
            if sid == 0x34:
                if self.session != 2: return self._negative(sid, 0x7F)
                if not self.unlocked: return self._negative(sid, 0x33)
                if len(p) != 37 or p[0] != 0x00: return self._negative(sid, 0x13)
                size = int.from_bytes(p[1:5], "big")
                self.flash.begin(size, p[5:37])
                return bytes((0x74, 0x20, 0x04, 0x00))
            if sid == 0x36:
                if not self.unlocked: return self._negative(sid, 0x33)
                if len(p) < 2: return self._negative(sid, 0x13)
                self.flash.write_block(p[0], p[1:])
                return bytes((0x76, p[0]))
            if sid == 0x37:
                if len(p) != 0: return self._negative(sid, 0x13)
                self.flash.verify_and_commit()
                return bytes((0x77,))
            if sid == 0x22:
                if len(p) != 2: return self._negative(sid, 0x13)
                did = int.from_bytes(p, "big")
                values = {0xF190: b"SIM-ECU-0001", 0xF188: b"UDS-OTA-LAB-1.0", 0xF18C: bytes((self.flash.active,))}
                if did not in values: return self._negative(sid, 0x31)
                return bytes((0x62,)) + p + values[did]
            if sid == 0x11:
                self.reset_requested = True
                return bytes((0x51, p[0] if p else 1))
            return self._negative(sid, 0x11)
        except PermissionError:
            return self._negative(sid, 0x33)
        except (ValueError, RuntimeError):
            return self._negative(sid, 0x24)

    def _security(self, p: bytes) -> bytes:
        if not p: return self._negative(0x27, 0x13)
        sub = p[0]
        if sub == 1:
            if len(p) != 1: return self._negative(0x27, 0x13)
            self.seed = 0x12345678  # deterministic fixture only
            self.unlocked = False
            return bytes((0x67, 1)) + self.seed.to_bytes(4, "big")
        if sub == 2:
            if self.seed is None: return self._negative(0x27, 0x24)
            if len(p) != 5: return self._negative(0x27, 0x13)
            return self.security_unlock(p[1:])
        return self._negative(0x27, 0x12)

    def security_key(self, seed: int) -> bytes:
        """Toy challenge response, explicitly not a production security algorithm."""
        return (seed ^ 0xA5C39E71).to_bytes(4, "big")

    def security_unlock(self, key: bytes) -> bytes:
        expected = self.security_key(self.seed or 0)
        if self.seed is None or key != expected:
            return self._negative(0x27, 0x35)
        self.seed, self.unlocked = None, True
        return bytes((0x67, 2))

    def _routine(self, p: bytes) -> bytes:
        if len(p) < 3: return self._negative(0x31, 0x13)
        control, rid = p[0], int.from_bytes(p[1:3], "big")
        if rid != 0xFF00: return self._negative(0x31, 0x31)
        if control == 1:
            if not self.unlocked: return self._negative(0x31, 0x33)
            self.flash.abort()  # erase staged inactive image only
            return bytes((0x71, 1, 0xFF, 0))
        if control == 3:
            return bytes((0x71, 3, 0xFF, 0, self.flash.active))
        return self._negative(0x31, 0x12)
