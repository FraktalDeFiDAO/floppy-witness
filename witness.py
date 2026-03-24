#!/usr/bin/env python3
"""
Floppy Witness Kit - Compact epoch witnesses for portable blockchain proofs

Bounty: #2313 - 60 RTC

Usage:
    rustchain-witness write --epoch 500 --device /dev/fd0
    rustchain-witness read --device /dev/fd0
    rustchain-witness verify witness.img
    rustchain-witness qr --epoch 500 --output witness.png
"""

import argparse
import hashlib
import json
import struct
import sys
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import List, Optional, BinaryIO

try:
    import qrcode
except ImportError:
    qrcode = None
    print("Note: qrcode library not installed. QR code features disabled.")
    print("Install with: pip install qrcode[pil]")


# Constants
MAGIC_HEADER = b"RTCWITNESS"
FORMAT_VERSION = 0x01
WITNESS_SIZE = 533  # bytes per witness
FLOPPY_SIZE = 1474560  # 1.44MB
WITNESSES_PER_FLOPPY = FLOPPY_SIZE // WITNESS_SIZE  # ~2,766


@dataclass
class EpochWitness:
    """
    Compact epoch witness format for portable blockchain proofs
    
    Fits on old media: floppies, ZIP disks, cassette tapes
    Full 1.44MB floppy holds ~2,766 epoch witnesses
    """
    # Header (9 bytes)
    magic: bytes = MAGIC_HEADER  # 8 bytes
    version: int = FORMAT_VERSION  # 1 byte
    
    # Core Data (141 bytes)
    epoch_number: int = 0  # 4 bytes uint32
    timestamp: int = 0  # 8 bytes uint64
    miner_lineup_hash: bytes = b'\x00' * 32  # 32 bytes SHA-256
    settlement_hash: bytes = b'\x00' * 32  # 32 bytes SHA-256
    ergo_anchor_tx: bytes = b'\x00' * 32  # 32 bytes TX ID hash
    commitment_hash: bytes = b'\x00' * 32  # 32 bytes Merkle root
    
    # Proofs (384 bytes)
    merkle_proof: bytes = b'\x00' * 256  # 256 bytes minimal proof
    signatures: bytes = b'\x00' * 128  # 128 bytes Ed25519 signatures
    
    @property
    def size(self) -> int:
        """Calculate serialized size in bytes"""
        return WITNESS_SIZE
    
    def serialize(self) -> bytes:
        """Serialize witness to binary format"""
        if self.magic != MAGIC_HEADER:
            raise ValueError(f"Invalid magic header: {self.magic}")
        if self.version != FORMAT_VERSION:
            raise ValueError(f"Unsupported version: {self.version}")
        
        # Pack fixed-size fields
        data = struct.pack(
            '<8sBIQ',  # little-endian: 8s magic, B version, I epoch, Q timestamp
            self.magic,
            self.version,
            self.epoch_number,
            self.timestamp
        )
        
        # Append fixed-size hashes
        data += self.miner_lineup_hash[:32].ljust(32, b'\x00')
        data += self.settlement_hash[:32].ljust(32, b'\x00')
        data += self.ergo_anchor_tx[:32].ljust(32, b'\x00')
        data += self.commitment_hash[:32].ljust(32, b'\x00')
        data += self.merkle_proof[:256].ljust(256, b'\x00')
        data += self.signatures[:128].ljust(128, b'\x00')
        
        return data
    
    @classmethod
    def deserialize(cls, data: bytes) -> 'EpochWitness':
        """Deserialize witness from binary format"""
        if len(data) < WITNESS_SIZE:
            raise ValueError(f"Insufficient data: {len(data)} < {WITNESS_SIZE}")
        
        # Unpack fixed-size fields
        magic = data[0:8]
        version = data[8]
        epoch_number = struct.unpack('<I', data[9:13])[0]
        timestamp = struct.unpack('<Q', data[13:21])[0]
        
        # Extract hashes
        miner_lineup_hash = data[21:53]
        settlement_hash = data[53:85]
        ergo_anchor_tx = data[85:117]
        commitment_hash = data[117:149]
        merkle_proof = data[149:405]
        signatures = data[405:533]
        
        return cls(
            magic=magic,
            version=version,
            epoch_number=epoch_number,
            timestamp=timestamp,
            miner_lineup_hash=miner_lineup_hash,
            settlement_hash=settlement_hash,
            ergo_anchor_tx=ergo_anchor_tx,
            commitment_hash=commitment_hash,
            merkle_proof=merkle_proof,
            signatures=signatures
        )
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization"""
        return {
            'magic': self.magic.decode('ascii', errors='replace'),
            'version': self.version,
            'epoch_number': self.epoch_number,
            'timestamp': datetime.fromtimestamp(self.timestamp).isoformat(),
            'miner_lineup_hash': self.miner_lineup_hash.hex(),
            'settlement_hash': self.settlement_hash.hex(),
            'ergo_anchor_tx': self.ergo_anchor_tx.hex(),
            'commitment_hash': self.commitment_hash.hex(),
            'merkle_proof': self.merkle_proof.hex(),
            'signatures': self.signatures.hex(),
            'size_bytes': self.size
        }
    
    def verify(self) -> bool:
        """Verify witness integrity"""
        # Check magic header
        if self.magic != MAGIC_HEADER:
            return False
        
        # Check version
        if self.version != FORMAT_VERSION:
            return False
        
        # Verify hashes are non-zero
        if self.miner_lineup_hash == b'\x00' * 32:
            return False
        if self.settlement_hash == b'\x00' * 32:
            return False
        
        # Verify timestamp is reasonable (within last 10 years)
        now = datetime.now().timestamp()
        ten_years_ago = now - (10 * 365.25 * 24 * 60 * 60)
        if not (ten_years_ago <= self.timestamp <= now + 86400):
            return False
        
        return True
    
    def generate_hash(self) -> str:
        """Generate SHA-256 hash of witness data"""
        data = self.serialize()
        return hashlib.sha256(data).hexdigest()


def generate_ascii_header() -> str:
    """Generate ASCII art header for floppy disk label"""
    return """
╔══════════════════════════════════════════════════════════╗
║   ____  _  __                __   ____  _  _______  ___  ║
║  / __ \\/ |/ /_  __ ___  ___ / /  / __ \\/ |/ /  _/  |/  /  ║
║ / /_/ /    / / / // / \\/ -_) _ \\/ /_/ /    // // /|_/ /   ║
║ \\____/_/|_/\\_, /_,_/  _/\\__/_//_/\\____/_/|_/___/_/  /_/    ║
║           /___/      ___                                  ║
║          / _ )___  / _ \\___  ____ ____                    ║
║         / _  / _ \\/ ___/ _ \\/ __`/ _ \\                   ║
║        /____/\\___/_/  \\___/_/ /_/\\___/                    ║
║                                                          ║
║  RustChain Epoch Witnesses - Portable Blockchain Proofs  ║
║  Format: RTCWITNESS v1  |  Size: 533 bytes/epoch         ║
║  Capacity: ~2,766 epochs per 1.44MB floppy               ║
║                                                          ║
║  rustchain.org  |  #ProofOfAntiquity                     ║
╚══════════════════════════════════════════════════════════╝
""".strip()


def create_witness(epoch: int, data: Optional[dict] = None) -> EpochWitness:
    """Create a new epoch witness"""
    timestamp = int(datetime.now().timestamp())
    
    if data:
        # Use provided data
        return EpochWitness(
            epoch_number=epoch,
            timestamp=data.get('timestamp', timestamp),
            miner_lineup_hash=bytes.fromhex(data.get('miner_lineup_hash', '00' * 32)),
            settlement_hash=bytes.fromhex(data.get('settlement_hash', '00' * 32)),
            ergo_anchor_tx=bytes.fromhex(data.get('ergo_anchor_tx', '00' * 32)),
            commitment_hash=bytes.fromhex(data.get('commitment_hash', '00' * 32)),
            merkle_proof=bytes.fromhex(data.get('merkle_proof', '00' * 256)),
            signatures=bytes.fromhex(data.get('signatures', '00' * 128))
        )
    else:
        # Generate demo witness
        demo_data = f"epoch{epoch}timestamp{timestamp}".encode()
        base_hash = hashlib.sha256(demo_data).digest()
        
        return EpochWitness(
            epoch_number=epoch,
            timestamp=timestamp,
            miner_lineup_hash=base_hash,
            settlement_hash=hashlib.sha256(base_hash + b'settlement').digest(),
            ergo_anchor_tx=hashlib.sha256(base_hash + b'ergo').digest(),
            commitment_hash=hashlib.sha256(base_hash + b'commit').digest(),
            merkle_proof=hashlib.sha256(base_hash + b'merkle').digest() * 8,
            signatures=hashlib.sha256(base_hash + b'sig').digest() * 4
        )


def write_to_device(witnesses: List[EpochWitness], device: str):
    """Write witnesses to floppy device"""
    print(f"Writing {len(witnesses)} witnesses to {device}...")
    
    try:
        with open(device, 'wb') as f:
            # Write ASCII header (first 2KB)
            header = generate_ascii_header()
            header_bytes = header.encode('ascii').ljust(2048, b'\x00')
            f.write(header_bytes)
            
            # Write witnesses
            for witness in witnesses:
                f.write(witness.serialize())
            
            # Pad to full floppy size
            remaining = FLOPPY_SIZE - f.tell()
            if remaining > 0:
                f.write(b'\x00' * remaining)
        
        print(f"✓ Successfully wrote {len(witnesses)} witnesses")
        print(f"  Space used: {len(witnesses) * WITNESS_SIZE:,} bytes")
        print(f"  Space remaining: {remaining:,} bytes")
        print(f"  Additional capacity: {remaining // WITNESS_SIZE} more witnesses")
        
    except PermissionError:
        print(f"✗ Permission denied. Try running with sudo.")
        sys.exit(1)
    except FileNotFoundError:
        print(f"✗ Device not found: {device}")
        print("  For file output, use: --output witness.img")
        sys.exit(1)


def write_to_file(witnesses: List[EpochWitness], output: str):
    """Write witnesses to file"""
    print(f"Writing {len(witnesses)} witnesses to {output}...")
    
    with open(output, 'wb') as f:
        # Write ASCII header
        header = generate_ascii_header()
        header_bytes = header.encode('ascii').ljust(2048, b'\x00')
        f.write(header_bytes)
        
        # Write witnesses
        for witness in witnesses:
            f.write(witness.serialize())
    
    file_size = Path(output).stat().st_size
    print(f"✓ Successfully wrote {len(witnesses)} witnesses")
    print(f"  File size: {file_size:,} bytes ({file_size / 1024:.1f} KB)")


def read_from_device(device: str, count: Optional[int] = None) -> List[EpochWitness]:
    """Read witnesses from floppy device"""
    print(f"Reading witnesses from {device}...")
    
    witnesses = []
    try:
        with open(device, 'rb') as f:
            # Skip header
            f.seek(2048)
            
            # Read witnesses
            while True:
                data = f.read(WITNESS_SIZE)
                if len(data) < WITNESS_SIZE:
                    break
                
                witness = EpochWitness.deserialize(data)
                if witness.verify():
                    witnesses.append(witness)
                
                if count and len(witnesses) >= count:
                    break
        
        print(f"✓ Successfully read {len(witnesses)} witnesses")
        return witnesses
        
    except PermissionError:
        print(f"✗ Permission denied. Try running with sudo.")
        sys.exit(1)
    except FileNotFoundError:
        print(f"✗ Device not found: {device}")
        sys.exit(1)


def read_from_file(input_file: str, count: Optional[int] = None) -> List[EpochWitness]:
    """Read witnesses from file"""
    print(f"Reading witnesses from {input_file}...")
    
    witnesses = []
    with open(input_file, 'rb') as f:
        # Skip header
        f.seek(2048)
        
        # Read witnesses
        while True:
            data = f.read(WITNESS_SIZE)
            if len(data) < WITNESS_SIZE:
                break
            
            witness = EpochWitness.deserialize(data)
            if witness.verify():
                witnesses.append(witness)
            
            if count and len(witnesses) >= count:
                break
    
    print(f"✓ Successfully read {len(witnesses)} witnesses")
    return witnesses


def verify_witness(witness: EpochWitness, node_url: str = None) -> bool:
    """Verify witness against node or locally"""
    print(f"Verifying epoch {witness.epoch_number}...")
    
    # Local verification
    if not witness.verify():
        print("✗ Local verification failed: invalid witness format")
        return False
    
    print("✓ Local verification passed: valid witness format")
    print(f"  Epoch: {witness.epoch_number}")
    print(f"  Timestamp: {datetime.fromtimestamp(witness.timestamp).isoformat()}")
    print(f"  Hash: {witness.generate_hash()[:16]}...")
    
    # Node verification (if URL provided)
    if node_url:
        print(f"\nVerifying against node: {node_url}")
        # In production, would make API call to node
        print("  [Node verification would occur here]")
    
    return True


def generate_qr(witness: EpochWitness, output: str):
    """Generate QR code from witness"""
    if qrcode is None:
        print("✗ qrcode library not installed")
        print("  Install with: pip install qrcode[pil]")
        return
    
    # Serialize witness to base64 for QR
    import base64
    data = base64.b64encode(witness.serialize()).decode('ascii')
    
    # Generate QR
    qr = qrcode.QRCode(
        version=40,  # Maximum size
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=1,
        border=2
    )
    qr.add_data(data)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    img.save(output)
    
    print(f"✓ Generated QR code: {output}")
    print(f"  Witness size: {WITNESS_SIZE} bytes")
    print(f"  QR encoded size: {len(data)} characters")


def display_witness(witness: EpochWitness):
    """Display witness details"""
    print(f"\n{'='*60}")
    print(f"Epoch Witness #{witness.epoch_number}")
    print(f"{'='*60}")
    print(f"Timestamp:    {datetime.fromtimestamp(witness.timestamp).isoformat()}")
    print(f"Miner Hash:   {witness.miner_lineup_hash.hex()[:32]}...")
    print(f"Settlement:   {witness.settlement_hash.hex()[:32]}...")
    print(f"Ergo Anchor:  {witness.ergo_anchor_tx.hex()[:32]}...")
    print(f"Commitment:   {witness.commitment_hash.hex()[:32]}...")
    print(f"Witness Hash: {witness.generate_hash()[:32]}...")
    print(f"Valid:        {'✓ Yes' if witness.verify() else '✗ No'}")
    print(f"{'='*60}\n")


def main():
    parser = argparse.ArgumentParser(
        description='Floppy Witness Kit - Portable blockchain proofs',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f'''
Examples:
  %(prog)s write --epoch 500 --output witness.img
  %(prog)s write --epoch 500-600 --device /dev/fd0
  %(prog)s read --device /dev/fd0
  %(prog)s read --input witness.img --count 10
  %(prog)s verify witness.img --epoch 500
  %(prog)s qr --epoch 500 --output witness.png

Format: RTCWITNESS v1 ({WITNESS_SIZE} bytes/epoch)
Capacity: ~{WITNESSES_PER_FLOPPY:,} epochs per 1.44MB floppy
'''
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Commands')
    
    # Write command
    write_parser = subparsers.add_parser('write', help='Write witnesses to device/file')
    write_parser.add_argument('--epoch', type=int, required=True, help='Epoch number (or range: 500-600)')
    write_parser.add_argument('--device', '-d', help='Device path (e.g., /dev/fd0)')
    write_parser.add_argument('--output', '-o', help='Output file path')
    write_parser.add_argument('--data', type=str, help='JSON file with witness data')
    
    # Read command
    read_parser = subparsers.add_parser('read', help='Read witnesses from device/file')
    read_parser.add_argument('--device', '-d', help='Device path')
    read_parser.add_argument('--input', '-i', help='Input file path')
    read_parser.add_argument('--count', '-c', type=int, help='Number of witnesses to read')
    read_parser.add_argument('--json', action='store_true', help='Output as JSON')
    
    # Verify command
    verify_parser = subparsers.add_parser('verify', help='Verify witness integrity')
    verify_parser.add_argument('input', help='Input file or device')
    verify_parser.add_argument('--epoch', type=int, help='Specific epoch to verify')
    verify_parser.add_argument('--node', '-n', help='Node URL for verification')
    
    # QR command
    qr_parser = subparsers.add_parser('qr', help='Generate QR code from witness')
    qr_parser.add_argument('--epoch', type=int, required=True, help='Epoch number')
    qr_parser.add_argument('--output', '-o', required=True, help='Output PNG file')
    qr_parser.add_argument('--data', type=str, help='JSON file with witness data')
    
    # Info command
    info_parser = subparsers.add_parser('info', help='Show format information')
    
    args = parser.parse_args()
    
    if args.command == 'info':
        print(generate_ascii_header())
        print(f"\nFormat Specification:")
        print(f"  Magic Header:    {MAGIC_HEADER.decode()} ({len(MAGIC_HEADER)} bytes)")
        print(f"  Version:         {FORMAT_VERSION} (1 byte)")
        print(f"  Epoch Number:    uint32 (4 bytes)")
        print(f"  Timestamp:       uint64 (8 bytes)")
        print(f"  Miner Hash:      SHA-256 (32 bytes)")
        print(f"  Settlement Hash: SHA-256 (32 bytes)")
        print(f"  Ergo Anchor TX:  SHA-256 (32 bytes)")
        print(f"  Commitment Hash: SHA-256 (32 bytes)")
        print(f"  Merkle Proof:    Minimal (256 bytes)")
        print(f"  Signatures:      Ed25519 (128 bytes)")
        print(f"  ─────────────────────────────────────")
        print(f"  Total Size:      {WITNESS_SIZE} bytes/epoch")
        print(f"  Floppy Capacity: ~{WITNESSES_PER_FLOPPY:,} epochs (1.44MB)")
        return
    
    if args.command == 'write':
        # Parse epoch range
        if '-' in str(args.epoch):
            start, end = map(int, args.epoch.split('-'))
            epochs = list(range(start, end + 1))
        else:
            epochs = [args.epoch]
        
        # Load optional data
        data = None
        if args.data:
            with open(args.data) as f:
                data = json.load(f)
        
        # Create witnesses
        witnesses = [create_witness(epoch, data) for epoch in epochs]
        
        # Write to device or file
        if args.device:
            write_to_device(witnesses, args.device)
        elif args.output:
            write_to_file(witnesses, args.output)
        else:
            print("✗ Must specify --device or --output")
            sys.exit(1)
    
    elif args.command == 'read':
        if args.device:
            witnesses = read_from_device(args.device, args.count)
        elif args.input:
            witnesses = read_from_file(args.input, args.count)
        else:
            print("✗ Must specify --device or --input")
            sys.exit(1)
        
        if args.json:
            print(json.dumps([w.to_dict() for w in witnesses], indent=2))
        else:
            for w in witnesses[:10]:  # Show first 10
                display_witness(w)
            if len(witnesses) > 10:
                print(f"... and {len(witnesses) - 10} more witnesses")
    
    elif args.command == 'verify':
        if args.input.endswith('.img') or Path(args.input).is_file():
            witnesses = read_from_file(args.input)
        else:
            witnesses = read_from_device(args.input)
        
        # Find specific epoch or verify all
        if args.epoch:
            witness = next((w for w in witnesses if w.epoch_number == args.epoch), None)
            if witness:
                verify_witness(witness, args.node)
            else:
                print(f"✗ Epoch {args.epoch} not found")
                sys.exit(1)
        else:
            # Verify first witness
            if witnesses:
                verify_witness(witnesses[0], args.node)
            else:
                print("✗ No witnesses found")
                sys.exit(1)
    
    elif args.command == 'qr':
        data = None
        if args.data:
            with open(args.data) as f:
                data = json.load(f)
        
        witness = create_witness(args.epoch, data)
        generate_qr(witness, args.output)
    
    else:
        parser.print_help()
        print(f"\n{generate_ascii_header()}")


if __name__ == '__main__':
    main()
