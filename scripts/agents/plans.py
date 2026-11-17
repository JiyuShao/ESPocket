"""Frozen single-task offline command construction. Does not send any bytes.
Dynamic register values must come from fresh same-FD replies, not CLI arguments.
All generated commands require a later independently reviewed transport adapter.
"""
import base64,hashlib,json,struct,importlib.util,os,sys
from pathlib import Path
from controls import Refused,STUB_SHA

def _stub_path():
    """Resolve the pinned esptool stub from the active Python environment.

    The previous absolute path only worked on one developer machine.  An
    explicit override remains available for a reviewed offline fixture, while
    normal execution follows the interpreter that launched this module.
    """
    override = os.getenv('ESPOCKET_ESPTOOL_STUB_PATH')
    if override:
        return Path(override).expanduser().resolve()
    spec = importlib.util.find_spec('esptool')
    if spec is not None and spec.origin:
        package = Path(spec.origin).resolve().parent
        candidate = package / 'targets' / 'stub_flasher' / '2' / 'esp32s3.json'
        if candidate.is_file():
            return candidate
    version = f'python{sys.version_info.major}.{sys.version_info.minor}'
    return Path(sys.prefix) / 'lib' / version / 'site-packages' / 'esptool' / 'targets' / 'stub_flasher' / '2' / 'esp32s3.json'

STUB_PATH=_stub_path()
TEXT_SHA='d0f85e42389e8f5fba03e47444d9fab43e59c2dcd6649059fb22ab69c54f5cdd'
DATA_SHA='2e3e3dfd8d7e9f7f9571618b4a1b8b116652a75715f819f46d21d9f481daba28'


def security(data, *, allowed_api_versions=None):
    if len(data)!=20:raise Refused('S3 security response length; no 12B fallback')
    flags,count,*rest=struct.unpack('<IBBBBBBBBII',data)
    chip,api=rest[-2:]
    if allowed_api_versions is not None and (type(allowed_api_versions) is not set or any(type(v) is not int or not 0<=v<=0xffffffff for v in allowed_api_versions)):
        raise Refused('invalid reviewed security API/eco policy')
    if chip!=9 or flags & ~0x7ff or flags&5 or count.bit_count()%2 or (allowed_api_versions is not None and api not in allowed_api_versions):
        raise Refused('unsupported secure download/boot/encryption/chip')
    return {'flags':flags,'flash_crypt_cnt':count,'chip_id':chip,'api_version':api}


def ram_plan():
    if STUB_PATH.is_symlink():raise Refused('stub symlink')
    raw=STUB_PATH.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=STUB_SHA:raise Refused('stub pin drift')
    obj=json.loads(raw);plan=[]
    for role,start,size,sha in [('text',0x40378000,7644,TEXT_SHA),('data',0x3fcb2dbc,264,DATA_SHA)]:
        data=base64.b64decode(obj[role],validate=True)
        if len(data)!=size or hashlib.sha256(data).hexdigest()!=sha or obj[role+'_start']!=start:
            raise Refused('RAM segment drift')
        blocks=(size+6143)//6144
        plan.append((5,struct.pack('<IIII',size,blocks,6144,start),0))
        for seq,offset in enumerate(range(0,size,6144)):
            block=data[offset:offset+6144];checksum=0xef
            for b in block:checksum^=b
            plan.append((7,struct.pack('<IIII',len(block),seq,0,0)+block,checksum))
    if obj['entry']!=0x40379474:raise Refused('entry drift')
    plan.append((6,struct.pack('<II',0,0x40379474),0))
    return plan


def rdid_plan(saved_usr,saved_usr2):
    for value in (saved_usr,saved_usr2):
        if type(value) is not int or not 0<=value<=0xffffffff:raise Refused('fresh register value')
    return [
        {'kind':'write','address':0x60002028,'value':23,'mask':0xffffffff,'delay':0},
        {'kind':'write','address':0x60002018,'value':0x90000000,'mask':0xffffffff,'delay':0},
        {'kind':'write','address':0x60002020,'value':0x7000009f,'mask':0xffffffff,'delay':0},
        {'kind':'write','address':0x60002058,'value':0,'mask':0xffffffff,'delay':0},
        {'kind':'write','address':0x60002000,'value':0x40000,'mask':0xffffffff,'delay':0},
        {'kind':'poll','address':0x60002000,'mask':0x40000,'value':0,'max_reads':10},
        {'kind':'read','address':0x60002058,'require_low24':0x1940c8},
        {'kind':'write','address':0x60002018,'value':saved_usr,'mask':0xffffffff,'delay':0},
        {'kind':'write','address':0x60002020,'value':saved_usr2,'mask':0xffffffff,'delay':0},
    ]

# Opaque ROM attach and stub internal flash_init remain disclosed side effects.
# This does NOT use cmds.attach_flash() and cannot generate66/99/EN4B/reset fallbacks.
ATTACH_ROM=(0x0d,struct.pack('<II',0,0),0)
ATTACH_STUB=(0x0d,struct.pack('<I',0),0)


def command_wire(op,payload,checksum,allowed_exact):
    if (op,payload,checksum) not in allowed_exact:
        raise Refused('command not in fixed exact phase plan')
    # Encode one command only; no arbitrary concatenation / retry / reconnect.
    from controls import slip_encode
    return slip_encode(struct.pack('<BBHI',0,op,len(payload),checksum)+payload)

GEOMETRY=(0x0b,struct.pack('<IIIIII',0,33554432,65536,4096,256,65535),0)


def execute_rdid(read_reg,write_reg,record,remaining):
    """Exact contracted callbacks; failures preserve state, never extra restore/retry.
    This is NOT a live device entry. Callback caller must supply audited ROM RPCs.
    """
    def read(address):
        value=read_reg(address,remaining())
        record({'op':'READ_REG','address':address,'value':value})
        if type(value) is not int or not 0<=value<=0xffffffff:raise Refused('register response')
        return value
    saved_usr=read(0x60002018);saved_usr2=read(0x60002020)
    for step in rdid_plan(saved_usr,saved_usr2):
        if step['kind']=='write':
            ack=write_reg(step['address'],step['value'],step['mask'],0,remaining())
            record(dict(step,ack=ack))
            if ack is not True:raise Refused('RDID register ACK unclear')
        elif step['kind']=='poll':
            for _ in range(10):
                if read(step['address'])&step['mask']==0:break
            else:raise Refused('RDID poll bound')
        else:
            observed=read(step['address'])
            if observed!=0x1940c8:raise Refused('JEDEC identity drift')
    return 0x1940c8


def register_identity(read_reg,remaining):
    lo=read_reg(0x60007044,remaining());hi=read_reg(0x60007048,remaining())
    if any(type(x) is not int or not 0<=x<=0xffffffff for x in (lo,hi)):
        raise Refused('MAC register reply')
    mac=struct.pack('>II',hi,lo)[2:]
    if mac!=bytes.fromhex('a0f262e30b68'):raise Refused('eFuse MAC drift')
    secure=read_reg(0x60007038,remaining())
    crypt=read_reg(0x60007034,remaining())
    if type(secure) is not int or type(crypt) is not int:
        raise Refused('security register reply')
    if secure&0x100000 or (crypt&0x1c0000).bit_count()%2:
        raise Refused('eFuse security unsupported')
    return {'mac':mac.hex(':'),'secure_boot':False,'flash_encryption':False}
