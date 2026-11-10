"""Strict serial-equivalent offline transport. Never imports or enumerates serial.

Data is generated one 4KiB packet at a time. The synthetic partition table is a
fixture, not evidence of the retained physical device's partition layout.
"""
import hashlib
import struct
from . import controls, plans
from .controls import Refused

TABLE_OFFSET = 0x8000
TABLE_SIZE = 0x1000


def partition_table():
    rows = b''.join(struct.pack('<HBBII16sI', 0x50aa, 1, subtype, offset, size,
                               label.encode().ljust(16, b'\0'), 0)
                    for subtype, offset, size, label in
                    ((2, 0x9000, 0x6000, 'nvs'), (0x83, 0x100000, 0x100000, 'littlefs')))
    rows += b'\xeb\xeb'+b'\xff'*14+hashlib.md5(rows).digest()
    return rows.ljust(TABLE_SIZE, b'\xff')


def packet(offset, *, alias=False):
    address = offset % 0x1000000 if alias else offset
    data = hashlib.shake_256(struct.pack('<I', address)).digest(controls.FRAME)
    if offset == TABLE_OFFSET:
        data = partition_table()
    return data


class Serial:
    """Port=None constructs closed; records every property before one open.

    Fault names: configure, open, fileno, read, write, close, corrupt, alias.
    close failure deliberately leaves is_open true so cleanup remains HOLD.
    """
    def __init__(self, *, port=None, fault=None):
        if port is not None:
            raise Refused('fake requires unopened construction')
        object.__setattr__(self, 'history', [])
        self.is_open = False
        self.fault = fault
        self.opens = self.closes = 0
        self.pending = bytearray()
        self.stub = False
        self.window = None
        self.offset = 0
        self.ack = 0
        self.need_ack = False
        self.expected_port = '/dev/offline-backup'
        self.registers = {0x60007044: 0x62e30b68, 0x60007048: 0xa0f2, 0x60007038: 0, 0x60007034: 0, 0x60002018: 0x1234, 0x60002020: 0x5678, 0x60002000: 0, 0x60002058: 0x1940c8}
        self.ram = iter(plans.ram_plan())
        self.ram_end = False

    def __setattr__(self, name, value):
        if name in {'baudrate', 'bytesize', 'parity', 'stopbits', 'exclusive', 'timeout', 'write_timeout', 'rtscts', 'dsrdtr', 'xonxoff', 'dtr', 'rts', 'port'}:
            if not self.is_open or name not in ('timeout', 'write_timeout'):
                self.history.append({'name': name, 'value': value, 'open': self.is_open})
            if name == 'baudrate' and self.fault == 'configure':
                raise Refused('injected configure failure')
            if name in {'dtr', 'rts', 'port'} and self.is_open:
                raise Refused('line/port configured after opening')
        object.__setattr__(self, name, value)

    def open(self):
        self.opens += 1
        if self.opens != 1 or self.is_open:
            raise Refused('duplicate open')
        required = {'baudrate': 115200, 'bytesize': 8, 'parity': 'N', 'stopbits': 1, 'exclusive': True, 'timeout': .05, 'write_timeout': 1,
                    'rtscts': False, 'dsrdtr': False, 'xonxoff': False,
                    'dtr': False, 'rts': False, 'port': self.expected_port}
        if any(getattr(self, k, None) != v for k, v in required.items()):
            raise Refused('properties not configured before open')
        self.is_open = True  # open may partially succeed before raising
        if self.fault == 'open':
            raise Refused('injected partial open failure')

    def fileno(self):
        if self.fault == 'fileno':
            raise Refused('injected fileno failure')
        if not self.is_open:
            raise Refused('closed serial')
        return 1701

    def close(self):
        self.closes += 1
        if self.fault == 'close':
            raise Refused('injected close failure')
        self.is_open = False

    def setDTR(self, value):
        object.__setattr__(self, 'dtr', value)
        self.history.append({'api': 'setDTR', 'value': value})

    def setRTS(self, value):
        object.__setattr__(self, 'rts', value)
        self.history.append({'api': 'setRTS', 'value': value})

    @property
    def in_waiting(self):
        return len(self.pending) or 4096

    def response(self, op, data=b'', value=0, count=1):
        status = b'\0'*(2 if self.stub else 4)
        wire = controls.slip_encode(struct.pack('<BBHI', 1, op, len(data)+len(status), value)+data+status)
        self.pending.extend(wire*count)

    def write(self, wire):
        if self.fault == 'write':
            return len(wire)-1
        data = controls.slip_decode(wire, 8192)
        if self.window is not None and len(data) == 4:
            if not self.need_ack or struct.unpack('<I', data)[0] != self.ack:
                raise Refused('incorrect data ACK')
            self.need_ack = False
            return len(wire)
        if len(data) < 8:
            raise Refused('short request')
        direction, op, length, checksum = struct.unpack('<BBHI', data[:8])
        body = data[8:]
        if direction or length != len(body):
            raise Refused('request header')
        if op == 8:
            if body != b'\x07\x07\x12\x20'+b'\x55'*32:
                raise Refused('SYNC request')
            self.response(op, value=1, count=8)
        elif op == 20:
            self.response(op, struct.pack('<IBBBBBBBBII', 0, 0, 0, 0, 0, 0, 0, 0, 0, 9, 0))
        elif op in (5, 6, 7):
            if (op, body, checksum) != next(self.ram):
                raise Refused('RAM plan drift')
            self.response(op)
            if op == 6:
                self.pending.extend(controls.slip_encode(b'OHAI'))
                self.stub = True
        elif op == 0xd2:
            if not self.stub or self.window is not None:
                raise Refused('READ_FLASH state')
            offset, size, frame, inflight = struct.unpack('<IIII', body)
            if (size, frame, inflight) != (controls.WINDOW, controls.FRAME, 1):
                raise Refused('READ_FLASH shape')
            self.response(op)
            self.window = offset
            self.offset = self.ack = 0
            self.md5 = hashlib.md5()
        elif op == 10:
            address, = struct.unpack('<I', body)
            if address not in self.registers:
                raise Refused('unexpected register address')
            self.response(op, value=self.registers[address])
        elif op == 9:
            address, value, mask, delay = struct.unpack('<IIII', body)
            if delay != 0 or mask != 0xffffffff or address not in (0x60002028, 0x60002018, 0x60002020, 0x60002058, 0x60002000):
                raise Refused('unexpected RDID register write')
            self.registers[address] = value
            if address == 0x60002000:
                self.registers[address] = 0
                self.registers[0x60002058] = 0x1940c8
            self.response(op)
        elif op in (11, 13):
            expected = plans.GEOMETRY if op == 11 else plans.ATTACH_ROM
            if (op, body, checksum) != expected:
                raise Refused('attach/geometry request drift')
            self.response(op)
        else:
            raise Refused('unsupported fake request')
        return len(wire)

    def read(self, maximum):
        if self.fault == 'timeout':
            import time
            time.sleep(min(self.timeout, .001))
            return b''
        if self.fault in ('read', 'close'):
            raise Refused('injected read failure')
        if not self.pending and self.window is not None:
            if self.need_ack:
                raise Refused('missing ACK')
            if self.offset < controls.WINDOW:
                address = self.window+self.offset
                data = packet(address, alias=self.fault == 'alias')
                # Second pass differs while its own wire digest remains internally valid.
                if self.fault == 'corrupt' and self.window == 0 and getattr(self, 'passes', 0) == 1:
                    data = bytes([data[0] ^ 1])+data[1:]
                self.md5.update(data)
                self.pending.extend(controls.slip_encode(data))
                self.offset += len(data)
                self.ack = self.offset
                self.need_ack = True
            else:
                self.pending.extend(controls.slip_encode(self.md5.digest()))
                if self.window == controls.SIZE-controls.WINDOW:
                    self.passes = getattr(self, 'passes', 0)+1
                self.window = None
        data = bytes(self.pending[:maximum])
        del self.pending[:maximum]
        return data
