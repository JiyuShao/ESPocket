"""Locked-pixel asset round trips and the production ROM-call boundary contract."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import zlib
from test_orbit import ROOT, run


def generator():
    spec=importlib.util.spec_from_file_location('orbit_pack',ROOT/'tools/pack_textures.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


class TextureCompressionTest(unittest.TestCase):
    def test_all_locked_maps_round_trip_deterministically_and_source_drift_is_rejected(self):
        pack=generator();up=ROOT.parent/'badge/upstream';lock=ROOT.parent/'badge/upstream.lock.json'
        with tempfile.TemporaryDirectory() as directory:
            temp=Path(directory)
            for index in range(2):pack.generate(up,lock,temp/f'{index}.hpp',temp/f'{index}.json')
            self.assertEqual((temp/'0.hpp').read_bytes(),(temp/'1.hpp').read_bytes())
            self.assertEqual((temp/'0.json').read_bytes(),(temp/'1.json').read_bytes())
            report=json.loads((temp/'0.json').read_text())
            self.assertEqual(len(report['textures']),4)
            for (_,compressed,identity), recorded in zip(pack.pack(up,lock),report['textures']):
                raw=zlib.decompress(compressed)
                self.assertEqual(identity,recorded)
                self.assertEqual(len(raw),512*256*2)
                self.assertEqual(hashlib.sha256(raw).hexdigest(),recorded['rawSha256'])
            self.assertEqual(sum(x['rawBytes'] for x in report['textures']),1048576)
            self.assertLess(sum(x['compressedBytes'] for x in report['textures']),450000)
            bad=json.loads(lock.read_text());bad['files']['main/assets/orb_tex_moon.h']['sha256']='0'*64
            (temp/'bad.json').write_text(json.dumps(bad))
            with self.assertRaisesRegex(ValueError,'Locked texture source differs'):
                pack.pack(up,temp/'bad.json')

    def test_production_rom_branch_exact_lengths_errors_oom_and_state_release(self):
        # The ROM call is a declared hardware boundary, backed by real zlib on
        # host. This checks production ownership/parameters, not S3 ROM behavior.
        files={'esp_heap_caps.h':'''#pragma once
#include <cstddef>
constexpr int MALLOC_CAP_SPIRAM=1,MALLOC_CAP_8BIT=2;
void*heap_caps_malloc(size_t,int);void heap_caps_free(void*);
'''}
        short=zlib.compress(bytes(512*256*2-2));long=zlib.compress(bytes(512*256*2+2))
        def values(data):return ','.join(str(x) for x in data)
        run(r'''
#include <array>
#include <cassert>
#include <cstdlib>
#include <vector>
#include "orbit_textures.hpp"
#include "orbit_texture_data.hpp"
#include "miniz.h"
int live=0,calls=0;bool fail=false;
void*heap_caps_malloc(size_t n,int caps){++calls;assert(n>6144 && caps==3);if(fail)return nullptr;auto*p=std::malloc(n);if(p)++live;return p;}
void heap_caps_free(void*p){if(p){--live;std::free(p);}}
int main(){using namespace espocket::orbit;
 std::array<uint16_t,texture_pixels+2> pixels{};pixels.front()=0x1234;pixels.back()=0xabcd;
 auto output=std::span(pixels).subspan(1,texture_pixels);
 for(auto kind:{Kind::Moon,Kind::Earth,Kind::Sun,Kind::Jupiter}){assert(load_texture(kind,output));assert(live==0);}
 auto packed=detail::packed_texture(Kind::Earth);std::vector<uint8_t> corrupt(packed.begin(),packed.end());
 corrupt[corrupt.size()/2]^=1;assert(!detail::inflate_texture(corrupt,output));assert(live==0);
 assert(!detail::inflate_texture(packed.first(packed.size()-1),output));assert(live==0);
 corrupt.assign(packed.begin(),packed.end());corrupt.push_back(0);assert(!detail::inflate_texture(corrupt,output));assert(live==0);
 assert(!detail::inflate_texture({},output));assert(!detail::inflate_texture(packed,output.first(output.size()-1)));
 assert(!load_texture(static_cast<Kind>(99),output));
 const int before=calls;fail=true;assert(!load_texture(Kind::Moon,output));assert(calls==before+1 && live==0);fail=false;
 for(int status:{-1,1,2}){orbit_test_rom_status=status;assert(!load_texture(Kind::Moon,output));assert(live==0);}orbit_test_rom_status=0;
 orbit_test_rom_consumed_delta=-1;assert(!load_texture(Kind::Moon,output));orbit_test_rom_consumed_delta=0;
 orbit_test_rom_produced_delta=-2;assert(!load_texture(Kind::Moon,output));orbit_test_rom_produced_delta=0;
 const uint8_t shorter[]={SHORTER};const uint8_t longer[]={LONGER};
 assert(!detail::inflate_texture(shorter,output));assert(!detail::inflate_texture(longer,output));
 assert(pixels.front()==0x1234 && pixels.back()==0xabcd && live==0);
}
'''.replace('SHORTER',values(short)).replace('LONGER',values(long)),
            sources=('orbit_textures.cpp',),extra_files=files,
            flags=('-DESP_PLATFORM','-fsanitize=address,undefined','-fno-omit-frame-pointer'))


if __name__=='__main__':unittest.main()
