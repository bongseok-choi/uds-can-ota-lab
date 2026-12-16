# UDS over CAN-TP OTA Bootloader Lab

## One-line summary

Designed and exercised a hardware-independent ECU update path over ISO-TP and UDS, with an A/B flash model that keeps the prior application active until the candidate image passes length and SHA-256 checks.

## Problem

A bootloader that erases the running application before a download completes can leave an ECU without a bootable image after a bus interruption or power loss. The project focuses on the update state machine, transport boundaries, and negative-path evidence needed to explain and test that failure mode.

## My implementation

- Implemented an ISO-TP classic CAN codec for Single, First, and Consecutive Frames, with strict sequence validation and flow-control modeling.
- Implemented UDS DiagnosticSessionControl (`0x10`), SecurityAccess (`0x27`), RoutineControl (`0x31`), RequestDownload (`0x34`), TransferData (`0x36`), TransferExit (`0x37`), ReadDataByIdentifier (`0x22`), and ECUReset (`0x11`).
- Modeled ECU flash as two slots. Download bytes remain staged; the active-slot pointer moves only after the complete image matches the expected size and SHA-256.
- Added deterministic tests for success, interrupted transfer, invalid key, out-of-order transfer counter, digest mismatch, and malformed ISO-TP sequence.

## Architecture

```text
Tester / demo
    │ UDS payloads
    ▼
ISO-TP link model ── classic CAN frames (11-bit, 8-byte DLC)
    │
    ▼
UDS ECU state machine ── session + SecurityAccess + download state
    │
    ▼
Dual-slot flash model ── staging buffer → verify → atomic active-slot switch
```

## Verification evidence

GitHub Actions run #2 completed successfully on 2026-12-16 (commit `6acd9b12f7ed96a1c36fbb99649361b7395ea7b6`): all seven unit tests passed and the end-to-end demo printed `UDS CAN OTA demo: PASS`. The demo transferred a 173-byte image, verified SHA-256, and switched the active slot from 0 to 1. Reproduce with `python -m unittest discover -s tests -v` and `python -m uds_ota.demo`. The first CI run exposed a SecurityAccess key-subfunction parsing bug; it was fixed and the follow-up run passed.

## Limitations and next steps

This is a Python protocol and flash model, not a flash driver for AURIX TC234LP or STM32F103. It has not been connected to CAN hardware, CANoe/CAPL, or an automotive ECU. The seed/key is intentionally insecure, and the model does not implement cryptographic signatures, CAN-FD, physical addressing variants, session timeouts, NRC response-pending timing, or MCU-specific flash constraints. Next steps are a real CAN adapter, HIL tests with forced resets between erase/program/metadata writes, signed manifest verification, and a hardware-backed boot confirmation/rollback policy.

## Interview talking points

1. Why should the active image remain untouched until transfer verification completes?
2. What is the difference between ISO-TP segmentation and UDS TransferData block sequencing?
3. What would need to change to make the boot-slot commit safe across an actual flash power failure?
4. Why are image authenticity and confidentiality different requirements?
5. Which negative response should the ECU return when SecurityAccess fails or a block counter is unexpected?
