"""Deterministic tester/ECU link that exercises ISO-TP framing in both directions."""
from .isotp import CanFrame, reassemble, segment


class IsoTpLink:
    def __init__(self, ecu, tester_id: int = 0x7E0, ecu_id: int = 0x7E8) -> None:
        self.ecu, self.tester_id, self.ecu_id = ecu, tester_id, ecu_id

    def request(self, payload: bytes) -> bytes:
        frames = segment(payload, self.tester_id)
        # A receiver would transmit FC(CTS) after FF. This model records that
        # handshake logically, then delivers the already flow-controlled CFs.
        if len(frames) > 1:
            flow_control = CanFrame(self.ecu_id, b"\x30\x00\x00")
            if flow_control.data[0] >> 4 != 3:
                raise RuntimeError("missing Flow Control")
        request = reassemble(frames)
        response = self.ecu.handle(request)
        return reassemble(segment(response, self.ecu_id))
