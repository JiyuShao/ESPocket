"""Run the actual hash-verified HAL patch with only NimBLE transport/store fakes."""
import os
import json
import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
REPO=ROOT.parents[2]


class MouseProfileTest(unittest.TestCase):
    def test_gatt_security_sessions_control_release_and_bonds(self):
        with tempfile.TemporaryDirectory(prefix='hid-profile-test-') as directory:
            d=Path(directory); patched=d/'hal'
            readonly = os.environ.get('ESPOCKET_HID_HAL_ROOT')
            if readonly:
                patched = Path(readonly)
                manifest = json.loads((REPO/'firmware/patches/espressif__brookesia_hal_adaptor/0.8.4/manifest.json').read_text())
                for relative in ['include/brookesia/hal_adaptor/bluetooth/ble/mouse.hpp',
                                 'src/bluetooth/ble/mouse_profile.cpp', 'src/bluetooth/ble/mouse_profile.hpp']:
                    self.assertEqual(hashlib.sha256((patched/relative).read_bytes()).hexdigest(), manifest['patched_files'][relative])
            else:
                subprocess.run(['python3',str(REPO/'scripts/firmware/prepare_patched_component.py'),
                                '--source',str(ROOT.parent.parent/'managed_components/espressif__brookesia_hal_adaptor'),
                                '--manifest',str(ROOT.parent.parent/'patches/espressif__brookesia_hal_adaptor/0.8.4/manifest.json'),
                                '--output',str(patched)],check=True,stdout=subprocess.DEVNULL)
            source=d/'test.cpp';source.write_text(r'''
#include <cassert>
#include "mouse_profile.hpp"
#include "nimble_fake.hpp"
using esp_brookesia::hal::MouseProfile;
int main(){
 MouseProfile p;assert(p.register_services());assert(ble_uuid_u16(registered->uuid)==0x1812);
 unsigned callbacks=0,failed_callbacks=0;
 notify_callback=[&](ble_gap_event*event){
  assert(event->type==BLE_GAP_EVENT_NOTIFY_TX);++callbacks;
  if(event->notify_tx.status)++failed_callbacks;
  p.gap(event); // Real backend forwards even events the profile does not consume.
 };
 const auto*c=registered->characteristics;
 assert(ble_uuid_u16(c[0].uuid)==0x2a4a&&ble_uuid_u16(c[1].uuid)==0x2a4b);
 assert(ble_uuid_u16(c[2].uuid)==0x2a4c&&ble_uuid_u16(c[3].uuid)==0x2a4d&&!c[4].uuid);
 assert(c[3].flags&BLE_GATT_CHR_F_NOTIFY);assert(c[3].flags&BLE_GATT_CHR_F_READ_ENC);
 assert(ble_uuid_u16(c[3].descriptors[0].uuid)==0x2908);
 p.begin();assert(!p.send(p.status().session,{1,0,0,0}));
 // No unsolicited pairing outside an explicit window.
 ble_gap_event e{};e.type=BLE_GAP_EVENT_CONNECT;e.connect.conn_handle=7;p.gap(&e);assert(terminations==1&&!p.status().ready());
 e.type=BLE_GAP_EVENT_DISCONNECT;e.disconnect.conn=connection;p.gap(&e);
 assert(p.prepare_advertising(true,{}));p.set_advertising(true);assert(p.status().pairing);
 e.type=BLE_GAP_EVENT_CONNECT;p.gap(&e);assert(security_requests==1);auto session=p.status().session;
 e.type=BLE_GAP_EVENT_SUBSCRIBE;e.subscribe={7,42,1};p.gap(&e);assert(!p.status().ready());assert(!p.send(session,{1,0,0,0}));
 connection.sec_state={true,true};bonds.push_back(connection.peer_id_addr);
 e.type=BLE_GAP_EVENT_ENC_CHANGE;e.enc_change={0,7};p.gap(&e);assert(p.status().ready());session=p.status().session;
 assert(p.send(session,{1,12,13,0}));assert(notifications.size()==2&&notifications[0][0]==0&&notifications[1][0]==1);
 assert(callbacks==2&&notify_attempts==2);
 // Descriptor/map reads are the bytes advertised by this production profile.
 os_mbuf buffer;ble_gatt_access_ctxt ctx{BLE_GATT_ACCESS_OP_READ_DSC,&buffer,&c[3],&c[3].descriptors[0]};
 assert(c[3].descriptors[0].access_cb(7,0,&ctx,c[3].arg)==0);assert((buffer.bytes==std::vector<uint8_t>{1,1}));
 buffer.bytes.clear();ctx.op=BLE_GATT_ACCESS_OP_READ_CHR;ctx.chr=&c[1];assert(c[1].access_cb(7,0,&ctx,c[1].arg)==0);
 assert(buffer.bytes.size()==54); // one four-byte report, signed X/Y/wheel and ID1.
 // Lost notification never leaves an accepted held button in local state.
 fail_notify=true;assert(!p.send(session,{1,1,0,0}));assert(!p.release());assert(failed_callbacks==2);fail_notify=false;
 auto before=notifications.size();assert(p.send(session,{0,1,0,0}));assert(notifications.size()==before+2&&notifications[before][0]==0);
 fail_alloc=true;assert(!p.send(session,{}));fail_alloc=false;
 // HID suspend invalidates in-flight reports; resume requires a fresh session.
 buffer.bytes={0};ctx.op=BLE_GATT_ACCESS_OP_WRITE_CHR;ctx.chr=&c[2];assert(c[2].access_cb(7,0,&ctx,c[2].arg)==0);assert(!p.status().ready());
 buffer.bytes={1};assert(c[2].access_cb(7,0,&ctx,c[2].arg)==0);assert(p.status().ready()&&!p.send(session,{1,0,0,0}));
 session=p.status().session;assert(p.send(session,{1,0,0,0}));assert(p.release()&&notifications.back()[0]==0);
 assert(!p.forget(p.status().peer_identity));assert(p.disconnect());assert(!p.send(session,{1,0,0,0}));
 e.type=BLE_GAP_EVENT_DISCONNECT;e.disconnect.conn=connection;p.gap(&e);assert(!p.status().connected);
 // Late security/subscription events for another connection cannot make this one ready.
 e.type=BLE_GAP_EVENT_ENC_CHANGE;e.enc_change.conn_handle=8;p.gap(&e);assert(!p.status().ready());
 e.type=BLE_GAP_EVENT_SUBSCRIBE;e.subscribe={8,42,1};p.gap(&e);assert(!p.status().ready());
 auto peers=p.peers();assert(peers.size()==1&&peers[0].identity=="0:00:00:00:00:00:00");assert(p.forget(peers[0].identity)&&p.peers().empty());
 p.end();const auto ended=p.status().session;assert(!p.send(session,{}));
 e.type=BLE_GAP_EVENT_CONNECT;e.connect.conn_handle=7;p.gap(&e);
 e.type=BLE_GAP_EVENT_SUBSCRIBE;e.subscribe={7,42,1};p.gap(&e);
 e.type=BLE_GAP_EVENT_ENC_CHANGE;e.enc_change={0,7};p.gap(&e);
 e.type=BLE_GAP_EVENT_NOTIFY_TX;p.gap(&e);e.type=999;p.gap(&e);
 assert(p.status().session==ended&&!p.status().connected&&!p.status().ready());
 p.begin();fake_now+=31000000;assert(!p.status().pairing);
 // Consumed error/disconnect events still revoke readiness and held sessions.
 assert(p.prepare_advertising(true,{}));
 e.type=BLE_GAP_EVENT_CONNECT;e.connect={0,7};p.gap(&e);
 e.type=BLE_GAP_EVENT_SUBSCRIBE;e.subscribe={7,42,1};p.gap(&e);assert(p.status().ready());
 session=p.status().session;assert(p.send(session,{1,0,0,0}));
 const auto terminated=terminations;
 e.type=BLE_GAP_EVENT_ENC_CHANGE;e.enc_change={1,7};p.gap(&e);
 assert(terminations==terminated+1&&!p.status().encrypted&&!p.send(session,{}));
 e.type=BLE_GAP_EVENT_DISCONNECT;e.disconnect.conn=connection;e.disconnect.conn.conn_handle=8;p.gap(&e);
 assert(p.status().connected); // An unrelated late disconnect cannot revoke this connection.
 e.disconnect.conn.conn_handle=7;p.gap(&e);assert(!p.status().connected&&!p.status().ready());
 p.end();
}
''')
            binary=d/'test'
            subprocess.run([os.environ.get('CXX','clang++'),'-std=c++23','-Wall','-Wextra','-Werror',
                            '-I',str(ROOT/'test/fakes'),'-I',str(patched/'include'),'-I',str(patched/'src/bluetooth/ble'),
                            str(source),str(patched/'src/bluetooth/ble/mouse_profile.cpp'),'-o',str(binary)],check=True)
            subprocess.run([str(binary)],check=True,timeout=10)


if __name__=='__main__':unittest.main()
