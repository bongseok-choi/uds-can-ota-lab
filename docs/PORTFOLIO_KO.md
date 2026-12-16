# UDS over CAN-TP OTA 부트로더 실습

## 프로젝트 요약

ISO-TP로 분할된 CAN 진단 메시지를 UDS ECU 상태 머신에 전달하고, A/B 플래시 모델에서 새 펌웨어를 검증한 뒤 활성 슬롯을 전환하는 재현 가능한 OTA 부트로더 실습 프로젝트입니다. 다운로드가 끊기거나 이미지 검증이 실패하면 기존 Application 슬롯을 계속 활성 상태로 유지합니다.

## 해결하려는 문제

업데이트 전에 실행 중인 Application을 지우면 통신 단절이나 전원 손실 때 ECU가 부팅 가능한 이미지를 잃을 수 있습니다. 이 프로젝트는 업데이트 수신, 블록 순서 확인, 무결성 검증, 부팅 슬롯 전환의 순서를 분리하고 실패 경로를 자동으로 확인합니다.

## 구현 내용

- Classic CAN 8바이트 프레임의 ISO 15765-2 Single Frame, First Frame, Consecutive Frame 인코딩과 재조립, sequence counter 검사 구현
- UDS `0x10` DiagnosticSessionControl, `0x27` SecurityAccess, `0x31` RoutineControl, `0x34` RequestDownload, `0x36` TransferData, `0x37` TransferExit, `0x22` ReadDataByIdentifier, `0x11` ECUReset 처리
- A/B 플래시 모델에 다운로드 이미지 임시 저장, 블록 카운터·이미지 길이·SHA-256 검증 후 활성 슬롯 변경
- 정상 업데이트, 업데이트 중단, 잘못된 SecurityAccess 키, 잘못된 블록 번호, digest 불일치, ISO-TP sequence 오류에 대한 자동 테스트
- GitHub Actions에서 테스트와 전체 업데이트 데모를 실행

## 구조

```text
진단 Tester / 시나리오 데모
        │ UDS 요청
        ▼
ISO-TP link 모델 ── Classic CAN 프레임 (11-bit ID, 최대 8-byte DLC)
        │
        ▼
UDS ECU 상태 머신 ── 진단 세션 / SecurityAccess / 다운로드 상태
        │
        ▼
A/B 플래시 모델 ── 임시 저장 → 이미지 검증 → 활성 슬롯 전환
```

## 검증 결과

- GitHub Actions Run #2, 2026-12-16, 커밋 `6acd9b12f7ed96a1c36fbb99649361b7395ea7b6`: **테스트 7개 통과**, 데모 통과
- 데모에서 173바이트 이미지를 4개의 UDS TransferData 블록으로 전송
- SHA-256 검증 뒤 활성 슬롯이 0에서 1로 변경됐고, 기존 슬롯 0 이미지는 그대로 유지
- 첫 CI 실행에서 SecurityAccess 키 요청의 payload 길이 검사 결함을 발견했고, 수정 후 전체 검증을 다시 통과

재현 명령:

```bash
python -m unittest discover -s tests -v
python -m uds_ota.demo
```

## 안전 설계

부팅 메타데이터는 후보 이미지 전체가 도착해 길이와 SHA-256을 통과할 때까지 마지막 정상 슬롯을 가리킵니다. 후보 이미지는 임시 버퍼에 기록하고 검증이 끝난 뒤 활성 슬롯 인덱스를 한 번 변경합니다. 이 방식은 소프트웨어 모델의 업데이트 중단 시나리오를 검증하지만, MCU의 실제 플래시 쓰기 원자성을 입증하지는 않습니다.

## 한계와 다음 단계

현재 결과물은 Python 기반의 프로토콜·메모리 시뮬레이터이며 AURIX TC234LP 또는 STM32F103의 실제 펌웨어가 아닙니다. CAN 트랜시버, CANoe/CAPL, 실차 ECU에서 검증하지 않았습니다. SecurityAccess seed/key는 재현성을 위한 고정 XOR 예제로서 보안 기능이 아닙니다. 실제 제품에는 서명된 이미지 매니페스트, 키 보호, anti-rollback, 세션 타임아웃, MCU별 플래시 제약, 중복 CRC 부팅 메타데이터 및 전원 차단 HIL 테스트가 필요합니다.

다음 확장 방향은 SocketCAN 또는 USB-CAN 어댑터 연결, 실제 ISO-TP Flow Control 타이밍 시험, 서명 검증, 리셋 지점별 HIL fault injection입니다.

## 면접 설명 포인트

1. 업데이트 중 기존 Application을 지우지 않으려면 메모리와 부팅 메타데이터를 어떻게 나눠야 하는가?
2. ISO-TP 프레임 sequence와 UDS TransferData 블록 카운터는 각각 어떤 오류를 검출하는가?
3. 실제 플래시에서 전원 손실 중에도 슬롯 전환을 안전하게 하려면 어떤 메타데이터 구조가 필요한가?
4. 펌웨어 이미지 인증과 암호화는 어떤 요구사항 차이가 있는가?
5. 인증 실패와 잘못된 전송 블록에 각각 어떤 UDS Negative Response Code를 반환하는가?
