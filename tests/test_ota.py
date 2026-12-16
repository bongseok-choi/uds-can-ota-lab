import hashlib
import unittest

from uds_ota.flash import DualSlotFlash
from uds_ota.isotp import CanFrame, reassemble, segment
from uds_ota.link import IsoTpLink
from uds_ota.server import UdsEcu


class IsoTpTests(unittest.TestCase):
    def test_single_and_multiframe_roundtrip(self):
        for payload in (b"\x10\x02", bytes(range(128))):
            self.assertEqual(reassemble(segment(payload, 0x7E0)), payload)

    def test_wrong_sequence_rejected(self):
        frames = segment(bytes(range(20)), 0x7E0)
        bad = [frames[0], CanFrame(0x7E0, b"\x22" + frames[1].data[1:])]
        with self.assertRaisesRegex(ValueError, "sequence"):
            reassemble(bad)


class OtaTests(unittest.TestCase):
    def setUp(self):
        self.flash = DualSlotFlash()
        self.flash.slots[0].image = b"known-good-v1"
        self.flash.slots[0].valid = True
        self.flash.slots[0].version = 1
        self.ecu = UdsEcu(self.flash)
        self.link = IsoTpLink(self.ecu)

    def unlock(self):
        self.link.request(b"\x10\x02")
        seed = int.from_bytes(self.link.request(b"\x27\x01")[2:], "big")
        return self.link.request(b"\x27\x02" + self.ecu.security_key(seed))

    def test_complete_download_switches_slot_after_digest_check(self):
        image = bytes((i * 13) % 256 for i in range(111))
        self.unlock()
        self.link.request(b"\x31\x01\xFF\x00")
        self.link.request(b"\x34\x00" + len(image).to_bytes(4, "big") + hashlib.sha256(image).digest())
        for i, offset in enumerate(range(0, len(image), 32), start=1):
            self.link.request(b"\x36" + bytes([i]) + image[offset:offset + 32])
        self.assertEqual(self.link.request(b"\x37"), b"\x77")
        self.assertEqual(self.flash.active, 1)
        self.assertEqual(self.flash.slots[0].image, b"known-good-v1")
        self.assertEqual(self.flash.slots[1].image, image)

    def test_interrupted_transfer_preserves_active_application(self):
        original = self.flash.slots[self.flash.active].image
        image = b"partial-firmware" * 8
        self.unlock()
        self.link.request(b"\x31\x01\xFF\x00")
        self.link.request(b"\x34\x00" + len(image).to_bytes(4, "big") + hashlib.sha256(image).digest())
        self.link.request(b"\x36\x01" + image[:20])
        # Power loss: RAM staging is discarded on restart; boot metadata remains unchanged.
        restarted = UdsEcu(self.flash)
        self.flash.abort()
        self.assertEqual(restarted.flash.active, 0)
        self.assertEqual(restarted.flash.slots[0].image, original)
        self.assertFalse(restarted.flash.slots[1].valid)

    def test_wrong_key_denied(self):
        self.link.request(b"\x10\x02")
        self.link.request(b"\x27\x01")
        self.assertEqual(self.link.request(b"\x27\x02\x00\x00\x00\x00"), b"\x7F\x27\x35")

    def test_out_of_order_block_is_rejected(self):
        self.unlock()
        self.link.request(b"\x34\x00\x00\x00\x00\x04" + hashlib.sha256(b"data").digest())
        self.assertEqual(self.link.request(b"\x36\x02data"), b"\x7F\x36\x24")

    def test_digest_mismatch_never_activates_slot(self):
        self.unlock()
        self.link.request(b"\x34\x00\x00\x00\x00\x04" + b"\x00" * 32)
        self.link.request(b"\x36\x01data")
        self.assertEqual(self.link.request(b"\x37"), b"\x7F\x37\x24")
        self.assertEqual(self.flash.active, 0)


if __name__ == "__main__":
    unittest.main()
