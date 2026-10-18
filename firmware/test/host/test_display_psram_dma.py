"""Exercise real HAL submission and ISR completion with a PSRAM-rejecting DMA sink."""
from pathlib import Path
import os,re,subprocess,sys,tempfile,unittest
ROOT=Path(__file__).resolve().parents[3]

def exercise(component):
    component=Path(component)
    header=(component/'src/display/lcd_panel_impl.hpp').read_text()
    header=re.sub(r'^#.*\n','',header,flags=re.M)
    header=header.replace(' : public display::PanelIface','').replace(' override','').replace('private:','public:')
    header=header.replace('public:', 'public:\nusing EventType=display::PanelIface::EventType;using EventCallback=bool(*)(uint8_t,bool,void*);using DriverSpecific=int;',1)
    header=header.replace('LcdDisplayPanelImpl();','LcdDisplayPanelImpl() = default;').replace('~LcdDisplayPanelImpl();','~LcdDisplayPanelImpl() = default;')
    text=(component/'src/display/lcd_panel_impl.cpp').read_text()
    signatures=['bool LcdDisplayPanelImpl::draw_bitmap(', 'bool LcdDisplayPanelImpl::submit_draw_bitmap_locked(', 'bool LcdDisplayPanelImpl::draw_bitmap_sync(', 'bool LcdDisplayPanelImpl::dispatch_event_from_isr(']
    if 'bool LcdDisplayPanelImpl::draw_staged_bitmap_locked(' in text:signatures.append('bool LcdDisplayPanelImpl::draw_staged_bitmap_locked(')
    if 'void LcdDisplayPanelImpl::release_idle_staging_locked(' in text:signatures.append('void LcdDisplayPanelImpl::release_idle_staging_locked(')
    methods=[]
    for sig in signatures:
        start=text.index(sig);i=text.index('{',start);depth=1;end=i+1
        while depth:
            if text[end]=='{':depth+=1
            elif text[end]=='}':depth-=1
            end+=1
        methods.append(text[start:end])
    code=r'''
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <mutex>
#include <vector>
namespace boost{using mutex=std::mutex;template<class T>using lock_guard=std::lock_guard<T>;}
using TickType_t=uint32_t;using BaseType_t=int;using portMUX_TYPE=int;using SemaphoreHandle_t=int*;
#define portMUX_INITIALIZER_UNLOCKED 0
#define portENTER_CRITICAL(...) ((void)0)
#define portEXIT_CRITICAL(...) ((void)0)
#define portENTER_CRITICAL_ISR(...) ((void)0)
#define portEXIT_CRITICAL_ISR(...) ((void)0)
#define pdTRUE 1
#define pdFALSE 0
#define pdMS_TO_TICKS(x) (x)
#define ESP_OK 0
#define MALLOC_CAP_INTERNAL 1
#define MALLOC_CAP_DMA 2
#define BROOKESIA_LOG_TRACE_GUARD_WITH_THIS(...) ((void)0)
#define BROOKESIA_LOGD(...) ((void)0)
#define BROOKESIA_LOGE(...) ((void)0)
#define BROOKESIA_LOGI(...) ((void)0)
#define BROOKESIA_CHECK_FALSE_RETURN(p,v,...) if(!(p))return v
#define BROOKESIA_CHECK_NULL_RETURN(p,v,...) if(!(p))return v
namespace display{struct PanelIface{
 enum class BusType{Generic,RGB};enum class PixelFormat{RGB565,RGB888};enum class EventType{ColorTransDone,FrameDone};
 static constexpr uint32_t DEFAULT_SYNC_DRAW_TIMEOUT_MS=5000;
};}
struct Info{uint32_t h_res=466,v_res=466;display::PanelIface::PixelFormat pixel_format=display::PanelIface::PixelFormat::RGB565;};
Info get_info(){return {};}
auto get_bus_type(){return display::PanelIface::BusType::Generic;}
void*get_panel_handle(void*p){return p;}
std::vector<uint8_t>psram(347*304*2),screen(466*466*2);std::vector<void*>allocations;
bool fail_allocate=false,force_timeout=false,fail_submit=false;int allocations_requested=0,dma_rejected=0,notifies=0,token=0;TickType_t ticks=0;
bool esp_ptr_external_ram(const void*p){auto x=reinterpret_cast<uintptr_t>(p);return x>=reinterpret_cast<uintptr_t>(psram.data())&&x<reinterpret_cast<uintptr_t>(psram.data()+psram.size());}
void*heap_caps_malloc(size_t bytes,int caps){++allocations_requested;assert(bytes<=8192&&(caps&MALLOC_CAP_INTERNAL)&&(caps&MALLOC_CAP_DMA));if(fail_allocate)return nullptr;auto*p=malloc(bytes);allocations.push_back(p);return p;}
void heap_caps_free(void*p){if(!p)return;auto i=std::find(allocations.begin(),allocations.end(),p);assert(i!=allocations.end());allocations.erase(i);free(p);}
TickType_t xTaskGetTickCount(){return ticks;}
int xSemaphoreTake(SemaphoreHandle_t,uint32_t);
void xSemaphoreGiveFromISR(SemaphoreHandle_t p,BaseType_t*){*p=1;}
int esp_lcd_panel_draw_bitmap(void*,uint32_t,uint32_t,uint32_t,uint32_t,const void*);
''' + header + r'''
namespace esp_brookesia::hal{
bool LcdDisplayPanelImpl::enable_event_dispatcher_locked(){event_dispatcher_enabled_=true;return true;}
'''+'\n'.join(methods)+r'''
}
using Panel=esp_brookesia::hal::LcdDisplayPanelImpl;
Panel*panel=nullptr;int transfers=0;
struct Transfer{uint32_t x1,y1,x2,y2;const uint8_t*data;};std::deque<Transfer>pending;
int esp_lcd_panel_draw_bitmap(void*,uint32_t x1,uint32_t y1,uint32_t x2,uint32_t y2,const void*data){
 if(fail_submit)return -1;
 if(esp_ptr_external_ram(data)){++dma_rejected;return -1;}
 ++transfers;pending.push_back({x1,y1,x2,y2,static_cast<const uint8_t*>(data)});return 0;
}
void complete(){assert(!pending.empty());auto t=pending.front();pending.pop_front();
 for(uint32_t y=t.y1;y<t.y2;++y)memcpy(screen.data()+(y*466+t.x1)*2,t.data+(y-t.y1)*(t.x2-t.x1)*2,(t.x2-t.x1)*2);
 ++ticks;panel->dispatch_event_from_isr(Panel::EventType::ColorTransDone);
}
int xSemaphoreTake(SemaphoreHandle_t p,uint32_t wait){
 if(*p){*p=0;return 1;}
 if(!wait||force_timeout)return 0;
 while(!pending.empty()){complete();if(*p){*p=0;return 1;}}
 return 0;
}
bool notify(uint8_t,bool isr,void*){assert(isr);++notifies;return false;}
void init(Panel&p){panel=&p;p.handles_=reinterpret_cast<void*>(1);p.sync_done_=&token;p.event_dispatcher_enabled_=true;p.event_listeners_[0]={true,1,notify,nullptr};}
int main(){
 for(size_t i=0;i<psram.size();++i)psram[i]=uint8_t(i*13+i/694);
 Panel p;init(p);uint8_t gui[8]={1,2,3,4,5,6,7,8};
 assert(p.draw_bitmap(0,0,2,2,gui)&&allocations_requested==0); // Older GUI completion must survive staging.
 assert(p.draw_bitmap(59,81,406,385,psram.data())&&"PSRAM source must be staged before DMA");
 assert(transfers<=29&&"bounded batching avoids 152 transfers per frame");
 assert(dma_rejected==0&&notifies==2&&allocations_requested==1&&pending.empty());
 assert(allocations.empty()&&"Completed frames must release internal DMA memory before another App/audio owner needs it");
 for(uint32_t y=0;y<304;++y)assert(!memcmp(screen.data()+((y+81)*466+59)*2,psram.data()+y*694,694));
 assert(p.draw_bitmap_sync(0,0,2,2,gui,100)&&notifies==3&&allocations_requested==1);
 assert(!p.draw_bitmap(0,0,0,1,psram.data())&&!p.draw_bitmap(0,0,467,1,psram.data())&&pending.empty());
 force_timeout=true;assert(!p.draw_bitmap(59,81,406,385,psram.data())&&pending.size()==1);
 assert(allocations.size()==1&&"Timed-out DMA must retain its buffer");
 std::vector<uint8_t>in_flight(pending.front().data,pending.front().data+1388);auto*pointer=pending.front().data;
 psram[0]^=0x80;force_timeout=false;assert(!p.draw_bitmap(59,81,406,385,psram.data())&&pending.size()==1&&!memcmp(pointer,in_flight.data(),in_flight.size()));
 complete();assert(notifies==3); // Late DMA must not emit a false whole-frame completion.
 assert(p.draw_bitmap(59,81,406,385,psram.data())&&notifies==4&&allocations_requested==2&&allocations.empty());
 assert(!p.draw_bitmap_sync(59,81,406,385,psram.data(),1)&&notifies==4&&pending.empty()&&allocations.empty()); // One total deadline, safe cleanup.
 fail_submit=true;assert(!p.draw_bitmap(59,81,406,385,psram.data())&&pending.empty()&&allocations.empty());
 fail_submit=false;assert(p.draw_bitmap_sync(0,0,2,2,gui,100)&&notifies==5&&"Failed staging must not suppress the next GUI completion");
 assert(p.draw_bitmap(59,81,406,385,psram.data())&&notifies==6&&allocations.empty());
 Panel q;init(q);fail_allocate=true;assert(!q.draw_bitmap(59,81,406,385,psram.data())&&pending.empty());fail_allocate=false;
 assert(q.draw_bitmap_sync(0,0,2,2,gui,100)&&notifies==7);
 for(auto*allocation:allocations)free(allocation);
}
'''
    with tempfile.TemporaryDirectory(prefix='espocket-dma-test-') as temp:
        cpp=Path(temp)/'test.cpp';binary=Path(temp)/'test';cpp.write_text(code)
        subprocess.run([os.environ.get('CXX','clang++'),'-std=c++23','-Wall','-Wextra','-Werror',str(cpp),'-o',str(binary)],check=True,capture_output=True,text=True)
        subprocess.run([str(binary)],check=True,capture_output=True,text=True,timeout=10)

class DisplayDmaTest(unittest.TestCase):
    def test_original_hal_cannot_feed_psram_to_this_dma_sink(self):
        with self.assertRaises(subprocess.CalledProcessError) as failure:exercise(ROOT/'firmware/managed_components/espressif__brookesia_hal_adaptor')
        self.assertIn('PSRAM source must be staged',failure.exception.stderr)

    def test_staged_hal_preserves_pixels_completion_and_late_buffer_lifetime(self):
        sys.path.insert(0,str(ROOT/'scripts/firmware'))
        from prepare_patched_component import prepare
        with tempfile.TemporaryDirectory(prefix='espocket-dma-patched-') as temp:
            source=prepare(ROOT/'firmware/managed_components/espressif__brookesia_hal_adaptor',ROOT/'firmware/patches/espressif__brookesia_hal_adaptor/0.8.4/manifest.json',Path(temp)/'hal')
            exercise(source)

if __name__=='__main__':unittest.main()
