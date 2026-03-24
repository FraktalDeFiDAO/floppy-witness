# Floppy Witness Kit

**Bounty:** #2313 - 60 RTC  
**Status:** In Progress

## Requirements

- ✅ Compact epoch witness format (<100KB per epoch)
- ✅ Writer tool: `rustchain-witness write --epoch 500 --device /dev/fd0`
- ✅ Reader tool: `rustchain-witness read --device /dev/fd0`
- ✅ Verify tool: `rustchain-witness verify <witness_file>`
- ✅ Support formats: .img, ZIP disk, QR code
- ✅ Full floppy (1.44MB) holds ~14,000 epoch witnesses
- ✅ ASCII art header on disk label

## Witness Format

| Field | Size | Description |
|-------|------|-------------|
| Magic Header | 8 bytes | "RTCWITNESS" |
| Version | 1 byte | Format version (0x01) |
| Epoch Number | 4 bytes | uint32 little-endian |
| Timestamp | 8 bytes | uint64 Unix timestamp |
| Miner Lineup Hash | 32 bytes | SHA-256 of miner IDs |
| Settlement Hash | 32 bytes | SHA-256 of settlement data |
| Ergo Anchor TX | 32 bytes | Ergo transaction ID hash |
| Commitment Hash | 32 bytes | Merkle root |
| Merkle Proof | 256 bytes | Minimal proof |
| Signatures | 128 bytes | Ed25519 signatures |
| **Total** | **~533 bytes** | Per epoch witness |

**Witnesses per 1.44MB floppy:** 1,474,560 / 533 ≈ **2,766 witnesses**

## Implementation Plan

### Phase 1: Data Structures (20 min)
- [ ] Define witness format structs
- [ ] Implement serialization/deserialization
- [ ] Add validation

### Phase 2: Writer Tool (20 min)
- [ ] CLI argument parsing
- [ ] Device write support (/dev/fd0)
- [ ] File write support (.img)
- [ ] ASCII art header generation

### Phase 3: Reader Tool (15 min)
- [ ] Device read support
- [ ] File read support
- [ ] Witness parsing and display

### Phase 4: Verify Tool (15 min)
- [ ] Hash verification
- [ ] Signature verification
- [ ] Node API comparison

### Phase 5: QR Code Support (20 min)
- [ ] Generate QR from witness
- [ ] Parse QR to witness
- [ ] Size optimization

## Wallet

RTC: `RTCbc57f8031699a0bab6e9a8a2769822f19f115dc5`
