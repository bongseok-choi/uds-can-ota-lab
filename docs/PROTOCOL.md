# Protocol and safety notes

## State flow

```mermaid
stateDiagram-v2
    [*] --> Default
    Default --> Extended: 10 02
    Extended --> Unlocked: 27 seed / key
    Unlocked --> Erased: 31 01 FF00
    Erased --> Downloading: 34 size + SHA-256
    Downloading --> Downloading: 36 block counter + data
    Downloading --> Verified: 37 length and digest match
    Verified --> NewActive: atomic boot-slot metadata update
    Downloading --> OldActive: power loss / abort / verification failure
```

## Services

| SID | Service | Lab behavior |
|---|---|---|
| `0x10` | DiagnosticSessionControl | default and extended programming session |
| `0x27` | SecurityAccess | deterministic seed/key fixture; rejects a wrong key |
| `0x31` | RoutineControl | erase staged image / report active slot |
| `0x34` | RequestDownload | accept expected image size and SHA-256 |
| `0x36` | TransferData | enforce next block counter and size bounds |
| `0x37` | RequestTransferExit | verify exact length and digest before slot switch |
| `0x22` | ReadDataByIdentifier | read simulated ECU serial, version, active slot |
| `0x11` | ECUReset | record reset request |

Positive responses are modeled for each service. Negative responses use the UDS `7F SID NRC` format for invalid service, unsupported subfunction, incorrect length, denied security, and invalid transfer sequencing.

## Transport

`uds_ota/isotp.py` segments payloads into 8-byte classic CAN frames using normal addressing and 11-bit identifiers. It implements SF, FF, and CF encoding plus strict payload reassembly and sequence-counter checks. `link.py` models a receiver's FC/CTS decision and drives both tester→ECU and ECU→tester segmentation deterministically. It is not a real-time CAN driver; timing, STmin delays, arbitration, retransmission, and hardware bus errors are outside this simulation.

## Update safety invariant

The boot metadata points to the last known good slot until the complete candidate image has arrived and its announced length and SHA-256 match. `verify_and_commit()` constructs the candidate slot first and changes `active` only after all checks pass. Partial transfer data lives in an uncommitted staging buffer. On modeled restart/abort, the active slot remains bootable. This provides a clear fault-containment invariant, not proof of MCU power-fail atomicity; a real target needs flash erase/program granularity, redundant metadata records with CRC/version, watchdog behavior, and reset-at-every-write hardware tests.

## Security boundary

The seed/key is fixed and the key transform is a public XOR so that tests are reproducible. It is deliberately unsuitable for authentication. Production designs should use a threat model, rate limiting/lockout policy, secure key provisioning, authenticated signed manifests (e.g. ECDSA or Ed25519 via a vetted library), anti-rollback version policy, and secure boot validation. Confidentiality is not required for firmware authenticity; encryption alone does not authenticate an image.
