"""Execute the backend's sampling application and all image-sizing branches."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from prepare_patched_component import prepare


class GuiImageSamplingTest(unittest.TestCase):
    def test_source_and_layout_do_not_override_nearest_neighbor(self):
        with tempfile.TemporaryDirectory(prefix='gui-image-sampling-') as name:
            directory = Path(name)
            component = 'espressif__brookesia_gui_lvgl'
            patched = prepare(ROOT / 'firmware/managed_components' / component,
                              ROOT / 'firmware/patches' / component / '0.8.5/manifest.json',
                              directory / 'patched')
            source = (patched / 'src/props.cpp').read_text()
            sizing = source[source.index('void apply_image_sizing('):source.index('void refresh_text_input_inner_layout(')]
            start = source.index('    case NodeType::Image:', source.index('void apply_props('))
            image = source[start:source.index('    case NodeType::FrameView:', start)]
            harness = r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <optional>
#include <string>
enum class NodeType{Image,FrameView};
enum class SizeMode{Fixed,Wrap,Match};
enum class PropsApplyMask{ImageSource,ImageInnerAlign,ImageRecolor,ImageAngle,ImageOffsetX,ImageOffsetY,ImageZoom,ImagePivot};
constexpr int LV_PART_MAIN=0,LV_STYLE_IMAGE_RECOLOR=0,LV_STYLE_IMAGE_RECOLOR_OPA=0,LV_SCALE_NONE=256;
using lv_opa_t=uint8_t;
struct Object{bool antialias=true;int width=37,height=38,zoom=768;};
struct Dimension{SizeMode mode=SizeMode::Fixed;int value=37;};
struct Placement{Dimension width,height;std::optional<int> aspect_ratio;};
struct Record{struct ImagePayload{int width=37,height=38;};NodeType type=NodeType::Image;Object* object;ImagePayload image;
 template<class T>const T* get_type_payload(){return &image;}};
struct Node{struct Image{bool antialias=true;std::string recolor;int recolor_opacity=255,angle=0,offset_x=0,offset_y=0,zoom=768,pivot_x=0,pivot_y=0;}image_props;Placement placement;};
bool has_mask(PropsApplyMask a,PropsApplyMask b){return a==b;}
void lv_image_set_antialias(Object* o,bool value){o->antialias=value;}
void lv_obj_set_size(Object* o,int w,int h){o->width=w;o->height=h;}
void lv_image_set_scale(Object* o,unsigned scale){o->zoom=scale;}
unsigned calculate_scale(int value,int original){return value*256/original;}
unsigned apply_scale(int value,unsigned scale){return value*scale/256;}
int to_image_inner_align(const auto&){return 0;}
void lv_image_set_inner_align(Object*,int){}
std::optional<int> parse_color(const auto&){return {};}
int lv_color_hex(int value){return value;}
void lv_obj_set_style_image_recolor(Object*,int,int){}
void lv_obj_set_style_image_recolor_opa(Object*,int,int){}
void lv_obj_remove_local_style_prop(Object*,int,int){}
void lv_image_set_rotation(Object*,int){}
void lv_image_set_offset_x(Object*,int){}
void lv_image_set_offset_y(Object*,int){}
void lv_image_set_pivot(Object*,int,int){}
int resolve_pivot_value(int value,int){return value;}
int lv_obj_get_width(Object* o){return o->width;}
int lv_obj_get_height(Object* o){return o->height;}
''' + sizing + r'''
void apply_image_source(int&,Record& record,const Node& node){apply_image_sizing(record,node.placement);}
void apply(int& impl,Record& record,const Node& node,PropsApplyMask mask){switch(record.type){
''' + image + r'''
default:break;}}
int main(){Object object;Record record{.object=&object};Node node;int impl=0;
 for(bool sampling:{false,true})for(auto mask:{PropsApplyMask::ImageSource,PropsApplyMask::ImageZoom,PropsApplyMask::ImagePivot}){
  node.image_props.antialias=sampling;apply(impl,record,node,mask);assert(object.antialias==sampling);
  for(auto w:{SizeMode::Fixed,SizeMode::Wrap,SizeMode::Match})for(auto h:{SizeMode::Fixed,SizeMode::Wrap,SizeMode::Match}){
   node.placement.width.mode=w;node.placement.height.mode=h;apply_image_sizing(record,node.placement);
   assert(object.antialias==sampling);
  }
 }
}
'''
            # inner_align participates in the same production image switch.
            harness = harness.replace('bool antialias=true;std::string recolor;',
                                      'bool antialias=true;std::string inner_align,recolor;')
            cpp = directory / 'test.cpp'; binary = directory / 'test'
            cpp.write_text(harness)
            subprocess.run(['c++', '-std=c++20', str(cpp), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=10)
