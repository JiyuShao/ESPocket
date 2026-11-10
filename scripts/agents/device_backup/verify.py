"""Independent offline verifier: no imports from collector or SDK."""
import hashlib
import json
import os
import stat
from pathlib import Path

SIZE=33554432
WINDOW=1048576

class VerificationError(RuntimeError): pass


def verify(a_path,b_path,coverage):
    paths=[Path(a_path),Path(b_path)]
    snapshots=[]
    for p in paths:
        s=p.lstat()
        snapshots.append((s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns))
        if not stat.S_ISREG(s.st_mode) or p.is_symlink() or s.st_size!=SIZE:
            raise VerificationError('not a full regular 32MiB image')
        if stat.S_IMODE(s.st_mode)!=0o600: raise VerificationError('image permissions')
    if os.path.samefile(*paths): raise VerificationError('same inode is not independent pass')
    expected=[(p,o) for p in range(2) for o in range(0,SIZE,WINDOW)]
    actual=[]
    for row in coverage:
        if row.get('complete') is not True or row.get('bytes')!=WINDOW or row.get('packets')!=256:
            raise VerificationError('coverage incomplete')
        actual.append((row.get('pass'),row.get('offset')))
    if actual!=expected: raise VerificationError('coverage ordering/missing/duplicate')
    sha=[hashlib.sha256(),hashlib.sha256()]
    with paths[0].open('rb') as a,paths[1].open('rb') as b:
        for window in range(32):
            digest=[hashlib.md5(),hashlib.md5()]
            for i in range(256):
                aa=a.read(4096);bb=b.read(4096)
                if len(aa)!=4096 or len(bb)!=4096 or aa!=bb:
                    raise VerificationError('short or unequal independent images')
                for n,v in enumerate((aa,bb)): sha[n].update(v);digest[n].update(v)
            for n in range(2):
                if digest[n].hexdigest()!=coverage[n*32+window].get('md5'):
                    raise VerificationError('independent MD5 mismatch')
        if a.read(1) or b.read(1): raise VerificationError('trailing bytes')
    witnesses=[]
    # Multiple disjoint windows spanning low/high halves; no invented bytes.
    with paths[0].open('rb') as f:
        for offset in (0x60100,0x60200,0x100000,0x400000,0x800000,0xc00000):
            f.seek(offset);lo=f.read(64);f.seek(offset+0x1000000);hi=f.read(64)
            rich=len(set(lo))>=8 and len(set(hi))>=8
            witnesses.append({'low':offset,'high':offset+0x1000000,
                              'low_sha256':hashlib.sha256(lo).hexdigest(),
                              'high_sha256':hashlib.sha256(hi).hexdigest(),
                              'nonuniform':rich,'different':lo!=hi})
    for p,before in zip(paths,snapshots):
        after=p.lstat()
        if (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)!=before:
            raise VerificationError('image changed during independent verification')
    good=sum(w['nonuniform'] and w['different'] for w in witnesses)
    # Conservative host criterion; independent final review must accept actual witnesses.
    if good<3: raise VerificationError('nonalias evidence UNKNOWN')
    return {'kind':'OFFLINE_TWO_IMAGE_VERIFICATION','bytes_each':SIZE,
            'sha256':[h.hexdigest() for h in sha],'coverage_windows':64,
            'nonalias_witnesses':witnesses,'nonalias_pairs':good,
            'scope':'T1/T2 bytes only; does not prove T3/T4 settings or device identity'}


def partitions(path, *, table_offset=0x8000):
    """Parse ESP-IDF binary table and hash bounded region bytes independently.

    NVS/LittleFS raw identity is verifiable; filesystem/key/value semantics remain
    UNKNOWN. An unrecognized layout is explicit UNKNOWN, never preservation PASS.
    """
    import struct
    with Path(path).open('rb') as f:
        f.seek(table_offset)
        table = f.read(0x1000)
        table_sha = hashlib.sha256(table).hexdigest()
        rows, occupied, prefix = [], [], bytearray()
        md5_seen = False
        for pos in range(0, len(table), 32):
            block = table[pos:pos+32]
            if block == b'\xff'*32:
                if table[pos:] != b'\xff'*(len(table)-pos):
                    raise VerificationError('partition bytes after terminator')
                break
            if block[:2] == b'\xeb\xeb':
                if md5_seen or block[2:16] != b'\xff'*14 or block[16:] != hashlib.md5(prefix).digest():
                    raise VerificationError('partition table MD5')
                md5_seen = True
                continue
            if md5_seen or len(block) != 32:
                raise VerificationError('partition entries after MD5')
            magic, kind, subtype, offset, length, label, flags = struct.unpack('<HBBII16sI', block)
            if magic != 0x50aa:
                return {'status': 'UNKNOWN', 'reason': 'unsupported binary partition format',
                        'partition_table_sha256': table_sha, 'regions': []}
            if (not length or offset < table_offset+0x1000 or offset+length > SIZE
                    or any(offset < end and start < offset+length for start, end in occupied)):
                raise VerificationError('partition bounds/overlap')
            occupied.append((offset, offset+length))
            try:
                label = label.split(b'\0', 1)[0].decode('ascii')
            except UnicodeDecodeError as error:
                raise VerificationError('partition label') from error
            h = hashlib.sha256()
            f.seek(offset)
            remaining = length
            while remaining:
                data = f.read(min(65536, remaining))
                if not data:
                    raise VerificationError('truncated partition')
                h.update(data)
                remaining -= len(data)
            rows.append({'label': label, 'type': kind, 'subtype': subtype,
                         'offset': offset, 'bytes': length, 'flags': flags,
                         'sha256': h.hexdigest(), 'semantics': 'UNKNOWN',
                         'role': 'NVS' if (kind, subtype) == (1, 2) else
                                 'LittleFS' if (kind, subtype) == (1, 0x83) else 'UNKNOWN'})
            prefix.extend(block)
        else:
            raise VerificationError('partition table missing terminator')
    if not rows or not md5_seen:
        return {'status': 'UNKNOWN', 'reason': 'missing entries or integrity marker',
                'partition_table_sha256': table_sha, 'regions': rows}
    return {'status': 'RAW_REGIONS_HASHED', 'semantic_status': 'UNKNOWN',
            'partition_table_sha256': table_sha, 'regions': rows}
