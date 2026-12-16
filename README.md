# UDS CAN OTA Lab

An executable, hardware independent OTA bootloader lab. It models a diagnostic tester and ECU over ISO-TP on classic CAN, then exercises a power loss safe A/B update flow.

> **Scope:** the Python ECU is a protocol and memory model for learning and portfolio demonstration. It is not production firmware and has not been validated on a vehicle or MCU. The security seed/key is intentionally a toy challenge; use a vetted cryptographic design and hardware backed keys in real products.

## What it demonstrates

- ISO 15765-2 normal addressing: Single Frame, First Frame, Flow Control and Consecutive Frame segmentation/reassembly.
- UDS services: `0x10` DiagnosticSessionControl, `0x27` SecurityAccess, `0x31` RoutineControl (erase/check), `0x34` RequestDownload, `0x36` TransferData, `0x37` TransferExit, `0x22` ReadDataByIdentifier, and `0x11` ECUReset.
- Inactive-slot-only writes, sequential block counters, image length and SHA-256 verification, atomic boot metadata switch, rollback after interrupted downloads.
- A deterministic scenario runner and unit tests for successful OTA and negative/fault paths.

## Run

Requires Python 3.10+; no third-party packages.

```bash
python -m unittest discover -s tests -v
python -m uds_ota.demo
```

See [docs/PORTFOLIO.md](docs/PORTFOLIO.md) for the project story, architecture, evidence, limitations, and interview talking points. Protocol scope and design decisions are in [docs/PROTOCOL.md](docs/PROTOCOL.md).

한국어 포트폴리오 문서는 [docs/PORTFOLIO_KO.md](docs/PORTFOLIO_KO.md)에서 확인할 수 있습니다.

## Repository map

```text
uds_ota/       ISO-TP transport, UDS server/client, flash model, demo
tests/         deterministic protocol and failure-mode tests
docs/          protocol notes and portfolio case study
```

## License

MIT. See [LICENSE](LICENSE).
