"""Exercise gameplay object visibility through the production LVGL content."""
import unittest
from test_gravity_maze_model import ROOT, run


class GravityMazeContentTest(unittest.TestCase):
    def test_marble_and_target_are_visible_at_model_coordinates(self):
        header = (ROOT / 'src/gravity_maze_content.hpp').read_text()
        header = header[header.index('namespace espocket {'):]
        methods = (ROOT / 'src/gravity_maze_content.cpp').read_text()
        methods = methods[methods.index('namespace espocket {'):]
        run(r'''
#include <cassert>
#include <cmath>
#include <expected>
#include <string>
#include "espocket/gravity_maze_model.hpp"
struct lv_obj_t { int w=0,h=0,x=0,y=0,opacity=0; unsigned color=0; };
lv_obj_t objects[8];int count=0,writes=0;
constexpr int LV_OBJ_FLAG_CLICKABLE=1,LV_OPA_COVER=255,LV_RADIUS_CIRCLE=32767,LV_PART_MAIN=0,LV_ALIGN_CENTER=0;
lv_obj_t*lv_obj_create(lv_obj_t*){assert(count<8);return &objects[count++];}
auto lv_arc_create(lv_obj_t*p){return lv_obj_create(p);}auto lv_label_create(lv_obj_t*p){return lv_obj_create(p);}
// LVGL's initial background opacity after removing all styles is transparent.
void lv_obj_remove_style_all(lv_obj_t*o){o->opacity=0;}
void lv_obj_remove_flag(lv_obj_t*,int){}
void lv_obj_set_size(lv_obj_t*o,int w,int h){o->w=w;o->h=h;}
void lv_obj_set_pos(lv_obj_t*o,int x,int y){++writes;o->x=x;o->y=y;}
void lv_obj_center(lv_obj_t*){}void lv_obj_align(lv_obj_t*,int,int,int){}
void lv_arc_set_bg_angles(lv_obj_t*,int,int){}void lv_arc_set_value(lv_obj_t*,int){}
unsigned lv_color_hex(unsigned c){return c;}unsigned lv_color_white(){return 0xffffff;}
void lv_obj_set_style_bg_color(lv_obj_t*o,unsigned c,int){o->color=c;}
void lv_obj_set_style_bg_opa(lv_obj_t*o,int opacity,int){o->opacity=opacity;}
void lv_obj_set_style_radius(lv_obj_t*,int,int){}void lv_obj_set_style_arc_width(lv_obj_t*,int,int){}
void lv_obj_set_style_arc_color(lv_obj_t*,unsigned,int){}void lv_obj_set_style_text_color(lv_obj_t*,unsigned,int){}
void lv_label_set_text(lv_obj_t*,const char*){}void lv_label_set_text_fmt(lv_obj_t*,const char*,...){++writes;}
namespace esp_brookesia::gui::lvgl {struct NativeContent {
 virtual ~NativeContent()=default;virtual std::expected<void,std::string>attach(lv_obj_t*)=0;virtual void detach()noexcept=0;
};}
''' + header + methods + r'''
int main(){
 lv_obj_t root;espocket::GravityMazeContent content;espocket::gravity_maze::Model model;
 assert(content.attach(&root));content.paint(model);
 const int first=writes;content.paint(model);assert(writes==first);
 int gameplay_objects=0;
 for(int i=0;i<count;++i){
  const auto&o=objects[i];
  if(o.w!=22&&o.w!=34)continue;
  ++gameplay_objects;
  assert(o.opacity==LV_OPA_COVER&&o.color!=objects[0].color);
  const auto&s=model.state();const bool marble=o.w==22;
  assert(o.x==static_cast<int>((marble?s.marble_x:s.hole_x)-o.w/2));
  assert(o.y==static_cast<int>((marble?s.marble_y:s.hole_y)-o.h/2));
 }
 assert(gameplay_objects==2);content.detach();
}
''')


if __name__ == '__main__':
    unittest.main()
