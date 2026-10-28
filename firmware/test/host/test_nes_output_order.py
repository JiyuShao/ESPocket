"""Compile production output selection, palette encoding and RGB565 conversion."""
from pathlib import Path
import subprocess,sys,tempfile,unittest
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/firmware'))
from prepare_patched_component import prepare
COMPONENT='espressif__brookesia_emulation_nes'

def exercise(component):
    text=(component/'src/private/nes_impl.hpp').read_text()
    selection=text[text.index('        output_name_ = output_it->output.name;'):text.index('        auto area_result = resolve_render_area();')]
    palette=text[text.index('        std::memcpy(palette_.data(), built_palette.get(), palette_bytes);'):text.index('        for (size_t i = 0; i < nes_vidbufs_.size(); ++i)')]
    start=text.index('    void convert_frame_to(');end=text.index('{',start)+1;depth=1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}');end+=1
    code=r'''
#include <array>
#include <bit>
#include <cassert>
#include <cstdint>
#include <cstring>
#include <limits>
#include <memory>
#include <string>
#include <vector>
int small_copies=0;
extern "C" void *memcpy(void *dest,const void *source,size_t n) {
 if(n==4)++small_copies;
 auto *out=static_cast<volatile unsigned char*>(dest);
 const auto *in=static_cast<const volatile unsigned char*>(source);
 for(size_t i=0;i<n;++i)out[i]=in[i];return dest;
}
namespace dataflow {enum class VisualByteOrder{Native,LittleEndian,BigEndian,Swap16};enum class VisualOutputSlot{Buffer,Panel};}
constexpr uint32_t NES_NATIVE_WIDTH=256,NES_NATIVE_HEIGHT=240,NES_VISIBLE_HEIGHT=224,NES_VISIBLE_Y_OFFSET=8,NES_SCREEN_PITCH=272,NES_SCREEN_OVERDRAW=8,RGB565_BYTES_PER_PIXEL=2;
struct Output{struct{std::string name="panel";int width=466,height=466;}output;dataflow::VisualByteOrder byte_order;dataflow::VisualOutputSlot slot=dataflow::VisualOutputSlot::Panel;};
struct Probe{
 std::string output_name_;int output_width_,output_height_;bool output_is_buffer_;dataflow::VisualByteOrder output_byte_order_=dataflow::VisualByteOrder::Native;
 uint32_t render_width_=256,render_height_=224;
 std::vector<uint16_t>palette_=std::vector<uint16_t>(256),x_src_map_,row_src_offset_map_;
 void setup(Output*output_it){
''' + selection + r'''
 auto built_palette=std::make_unique<uint16_t[]>(256);constexpr size_t palette_bytes=512;
 const uint16_t colors[]{0xf800,0x07e0,0x001f,0xffff,0};
 for(size_t i=0;i<256;++i)built_palette[i]=colors[i%5];
''' + palette + '\n}\n' + text[start:end]+ r'''
};
int main(){
 for(auto order:{dataflow::VisualByteOrder::Native,dataflow::VisualByteOrder::Swap16,dataflow::VisualByteOrder::LittleEndian,dataflow::VisualByteOrder::BigEndian})
 for(bool scaled:{false,true})for(size_t offset:{0,2})for(size_t padding:{0,6})for(auto slot:{dataflow::VisualOutputSlot::Buffer,dataflow::VisualOutputSlot::Panel}){
 Probe p;Output output{.byte_order=order,.slot=slot};p.setup(&output);
 if(scaled){p.render_width_=347;p.render_height_=304;p.x_src_map_.resize(347);p.row_src_offset_map_.resize(304);
 for(int x=0;x<347;++x)p.x_src_map_[x]=x*256/347;
 for(int y=0;y<304;++y)p.row_src_offset_map_[y]=(8+y*224/304)*272+8;}
 std::vector<uint8_t>input(272*240);for(int y=0;y<240;++y)for(int x=0;x<256;++x)input[y*272+8+x]=x%5;
 const size_t stride=p.render_width_*2+padding;std::vector<uint8_t>storage(offset+stride*p.render_height_+8,0x5a);auto *out=storage.data()+offset;small_copies=0;p.convert_frame_to(input.data(),out,stride);
 assert(small_copies==0&&"native pixels must not make a library call per pair");
 for(size_t i=0;i<offset;++i)assert(storage[i]==0x5a);
 for(size_t i=offset+stride*p.render_height_;i<storage.size();++i)assert(storage[i]==0x5a);
 const uint16_t colors[]{0xf800,0x07e0,0x001f,0xffff,0};
 bool little=std::endian::native==std::endian::little;
 if(order==dataflow::VisualByteOrder::Swap16)little=!little;
 if(order==dataflow::VisualByteOrder::LittleEndian)little=true;
 if(order==dataflow::VisualByteOrder::BigEndian)little=false;
 for(uint32_t y=0;y<p.render_height_;++y){for(uint32_t x=0;x<p.render_width_;++x){auto color=colors[(x*256/p.render_width_)%5];
 assert(out[y*stride+x*2]==(little?(color&255):(color>>8))&&"output byte order must match declared sink contract");
 assert(out[y*stride+x*2+1]==(little?(color>>8):(color&255)));}
 for(size_t pad=p.render_width_*2;pad<stride;++pad)assert(out[y*stride+pad]==0x5a);}
 }
}
'''
    with tempfile.TemporaryDirectory(prefix='nes-order-') as temp:
        cpp=Path(temp)/'test.cpp';binary=Path(temp)/'test';cpp.write_text(code)
        subprocess.run(['c++','-std=c++23','-O2','-fno-builtin-memcpy',str(cpp),'-o',str(binary)],check=True,capture_output=True,text=True)
        subprocess.run([str(binary)],check=True,capture_output=True,text=True,timeout=10)

class NesOutputOrderTest(unittest.TestCase):
    def test_original_ignores_output_order(self):
        with self.assertRaises(subprocess.CalledProcessError) as failure:exercise(ROOT/'firmware/managed_components'/COMPONENT)
        self.assertIn('output byte order',failure.exception.stderr)
    def test_patched_native_swap16_explicit_endian_and_scaled_pixels(self):
        with tempfile.TemporaryDirectory(prefix='nes-output-patched-') as temp:
            exercise(prepare(ROOT/'firmware/managed_components'/COMPONENT,ROOT/'firmware/patches'/COMPONENT/'0.8.2/manifest.json',Path(temp)/'nes'))

if __name__=='__main__':unittest.main()
