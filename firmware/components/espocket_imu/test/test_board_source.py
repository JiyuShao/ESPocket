"""Execute the board Source AND locked QMI driver; fake only Board/I2C/time."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class BoardSourceTest(unittest.TestCase):
    def test_driver_bytes_match_audited_lock(self):
        lock = json.loads((ROOT.parents[1] / 'native_apps/badge/upstream.lock.json').read_text())['driver_reference']
        for name in ('qmi8658.c', 'include/qmi8658.h', 'license.txt'):
            self.assertEqual(hashlib.sha256((ROOT / 'upstream' / name).read_bytes()).hexdigest(), lock['files'][name])

    def test_shared_leases_units_freshness_partial_failure_and_retry(self):
        with tempfile.TemporaryDirectory(prefix='board-imu-test-') as d:
            d = Path(d)
            includes = ['-I', str(ROOT/'test/fakes'), '-I', str(ROOT/'upstream/include'), '-I', str(ROOT/'include')]
            obj = d / 'driver.o'
            subprocess.run(['clang', '-std=c11', *includes, '-c', str(ROOT/'src/qmi8658_bounded.c'), '-o', str(obj)], check=True)
            source = d/'test.cpp'
            source.write_text(r'''
#include <array>
#include <cassert>
#include <cmath>
#include <cstring>
#include "espocket/sampling_session.hpp"
#include "driver/i2c_master.h"
using namespace espocket::imu;
std::array<uint8_t,256> regs{};
int refs=0,devices=0,transactions=0,fail_at=0;bool fail_remove=false;
uint64_t now=1000000;
int64_t esp_timer_get_time(){return now;}
int esp_board_periph_ref_handle(const char*n,void**p){assert(std::strcmp(n,"i2c_master")==0);++refs;*p=(void*)1;return 0;}
int esp_board_periph_unref_handle(const char*){assert(devices==0&&refs==1);--refs;return 0;}
extern "C" {
int i2c_master_bus_add_device(void*b,const i2c_device_config_t*c,void**d){assert(b==(void*)1&&c->device_address==0x6b&&devices==0);++devices;*d=(void*)2;return 0;}
int i2c_master_bus_rm_device(void*d){assert(d==(void*)2);if(fail_remove)return -1;--devices;return 0;}
int i2c_master_transmit(void*,const uint8_t*b,size_t n,int timeout){assert(n==2&&timeout==20);if(++transactions==fail_at)return -1;regs[b[0]]=b[1];return 0;}
int i2c_master_transmit_receive(void*,const uint8_t*b,size_t n,uint8_t*out,size_t count,int timeout){assert(n==1&&timeout==20);if(++transactions==fail_at)return -1;std::memcpy(out,regs.data()+b[0],count);return 0;}
}
void tick(){++regs[0x30];now+=10000;}
int main(){
 regs[0]=5;regs[0x2e]=3;regs[0x36]=0x20;regs[0x3e]=0x01; // 1g at 4g range; 4dps at 512dps range.
 auto a=create_board_source();auto g=create_board_source(Channels::acceleration_and_gyro);
 assert(!a->read()&&a->read().error()==Error::not_started);
 assert(a->start()&&refs==1&&devices==1&&regs[8]==1);
 assert(a->start()&&refs==1);assert(a->read().error()==Error::not_ready);tick();auto s=a->read();assert(s&&s->accel_valid&&!s->gyro_valid&&std::fabs(s->accel_x_mg-1000)<.01);
 assert(!a->read()&&a->read().error()==Error::not_ready);
 // A failed new gyro lease must restore the existing acceleration-only lease.
 fail_at=transactions+2;assert(!g->start()&&regs[8]==1&&refs==1);fail_at=0;
 assert(g->start()&&refs==1&&regs[8]==3);tick();auto gs=g->read();assert(gs&&gs->gyro_valid&&std::fabs(gs->gyro_y_dps-4)<.01);
 auto same=a->read();assert(same&&!same->gyro_valid&&same->timestamp_us==gs->timestamp_us);
 assert(g->pause()&&regs[8]==1&&refs==1);assert(g->read().error()==Error::paused);
 assert(a->pause()&&refs==0&&devices==0&&regs[8]==0);
 assert(g->resume()&&regs[8]==3);tick();assert(g->read()->generation>gs->generation);
 assert(g->stop()&&refs==0);assert(a->stop()&&a->stop());
 // A failure AFTER add_device must remove its partial handle and release the bus.
 for(int offset=1;offset<=14;++offset){transactions=0;fail_at=offset;auto bad=create_board_source();auto result=bad->start();bad->stop();assert(refs==0&&devices==0);if(!result){fail_at=0;assert(bad->start());assert(bad->stop());}}
 fail_at=0;assert(a->start());fail_remove=true;assert(!a->stop());assert(refs==1&&devices==1);assert(!a->start());fail_remove=false;assert(a->start());assert(a->stop()&&refs==0);
 // Real consumer session: retry is bounded, fresh generation is required, pause is quiescent.
 SamplingSession session(create_board_source());session.start();fail_at=transactions+1;assert(!session.read(now));fail_at=0;int before=transactions;assert(!session.read(now+1)&&transactions==before);
 now+=1000000;assert(!session.read(now));tick();auto first=session.read(now);assert(first&&session.available());
 assert(!session.read(now));regs[0x2e]=0;now+=200000;assert(!session.read(now)&&!session.available());regs[0x2e]=3;
 assert(session.stop()&&refs==0);before=transactions;assert(!session.read(now)&&transactions==before);
}
''')
            binary = d/'test'
            subprocess.run([os.environ.get('CXX','clang++'), '-std=c++23', '-Wall', '-Wextra', '-Werror', '-DESP_PLATFORM', *includes,
                            str(source), str(ROOT/'src/board_source.cpp'), str(ROOT/'src/imu_source.cpp'), str(obj), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=10)


if __name__ == '__main__':
    unittest.main()
