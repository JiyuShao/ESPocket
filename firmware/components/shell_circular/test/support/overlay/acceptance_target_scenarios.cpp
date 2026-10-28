#include "espocket/circular_shell.hpp"
#include "espocket/touch_input_sequence.hpp"
#include "lvgl.h"
#include <cstdio>
using namespace espocket; using namespace esp_brookesia::system::core;
int main(){
 AppContext context;ShellHost host;CircularShell* shell_ptr=nullptr;
 int results=0,admissions=0,clicks=0,cleanups=0;bool retry=false;
 host.display_on=[] {return true;};
 host.message_dialog_valid=[](AppId,uint64_t){return true;};
 host.message_dialog_result=[&](auto app,auto id,auto index,auto reason){
  assert(lock_depth==0);assert(app==7&&id==23&&index==0&&reason==MessageDialogCloseReason::Button);++results;
 };
 TestInputQueue queue;lv_obj_t* target_button=nullptr;
 TouchInputSequence sequence(queue,[&](const TouchInputStep& step,bool)->std::expected<void,std::string>{
   if(!step.pressed){click(target_button);++clicks;}return {};
 },[&](bool cancelled)->std::expected<void,std::string>{assert(!cancelled);++cleanups;return {};},
 [](const TouchInputStep&)->std::expected<void,std::string>{return {};});
 host.tick=[&]{if(!retry)return;retry=false;
  // This is the real ordering: host tick asks the acceptance target before Core polls dialog results.
  const auto target=shell_ptr->message_dialog_acceptance_target();
  if(target){assert(sequence.start({{target->first,target->second,0,true},{target->first,target->second,80,false}},466,466,800));++admissions;}
  std::fprintf(stderr,"pending retry admitted=%d results=%d original_clicks=%d\n",admissions,results,clicks);
  assert(!target && "result_pending dialog must not admit another acceptance trace");
  assert(!sequence.active()&&!queue.busy());assert(results==0);
 };
 CircularShell shell(1,host);shell_ptr=&shell;assert(shell.on_start(context));
 MessageDialogOptions options;options.text="Confirm";options.buttons={{"Yes"},{"No"}};
 assert(shell.show_message_dialog(7,23,options));auto* dialog=layer.children.back();target_button=dialog->children[0]->children[1];
 auto target=shell.message_dialog_acceptance_target();assert(target);
 assert(sequence.start({{target->first,target->second,0,true},{target->first,target->second,80,false}},466,466,0));
 for(uint64_t time:{0,40,80,160,200})assert(sequence.tick(time));
 assert(clicks==1&&cleanups==1&&!sequence.active()&&!queue.busy());assert(!dialog->deleted&&results==0);
 retry=true;now=800000;assert(shell.on_timer(context,1,"espocket.home_intent"));
 assert(dialog->deleted&&results==1&&admissions==0);
 assert(shell.on_timer(context,1,"espocket.home_intent"));assert(results==1);
 assert(shell.show_message_dialog(7,24,options));assert(shell.message_dialog_acceptance_target());
 assert(shell.show_surface(ShellSurface::QuickSettings));assert(!shell.message_dialog_acceptance_target());
 assert(shell.dismiss_quick_settings());assert(shell.message_dialog_acceptance_target());
 lock_fail=true;shell.hide_message_dialog(7,24);lock_fail=false;assert(!shell.message_dialog_acceptance_target());
 assert(shell.on_stop(context));assert(results==1);
 std::puts("actual Shell target/callback/shared-state + actual TouchInputSequence PASS");
}
