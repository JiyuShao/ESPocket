"""Execute the real capability parser against hostile and bounded product input."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[4]
class CapabilityArgumentsTest(unittest.TestCase):
    def test_strict_product_arguments(self):
        with tempfile.TemporaryDirectory(prefix='espocket-capability-') as directory:
            temp=Path(directory)
            (temp/'boost.cpp').write_text('#include <boost/json/src.hpp>\n')
            (temp/'test.cpp').write_text(r'''
#include "assistant_capability.hpp"
#include <cassert>
#include <set>
using namespace espocket;
int main(){
 std::set<std::string> names;
 for(const auto &capability:assistant_capabilities()) {
  assert(names.insert(std::string(capability.name)).second);
  auto request=parse_capability_arguments(capability.name,assistant_capability_example(capability.name));
  assert(request && request->operation==capability.operation);
  assert(capability_name(request->operation)==capability.name);
 }
 assert(names.size()==28);
 for(auto bad:{"", "[]", "null", "{\"percent\":false}", "{\"percent\":-1}", "{\"percent\":101}",
  "{\"percent\":10,\"percent\":20}", "{\"percent\":10,\"p\\u0065rcent\":20}", "{\"percent\":10,\"confirmed\":true}",
  "{\"percent\":1e999}", "{\"percent\":\"20\"}", "{\"percent\":[20]}"})
   assert(!parse_capability_arguments("audio.volume.set",bad));
 assert(!parse_capability_arguments("system.factory_reset","{}"));
 assert(!parse_capability_arguments("display.timeout.set",R"({"seconds":17})"));
 assert(!parse_capability_arguments("device.name.set",R"({"name":"   "})"));
 assert(!parse_capability_arguments("device.name.set",R"({"name":"bad\nname"})"));
 assert(!parse_capability_arguments("device.name.set",R"({"name":"abcdefghijklmnopqrstuvwxyz0123456"})"));
 assert(!parse_capability_arguments("audio.mute.set",R"({"muted":1})"));
 assert(!parse_capability_arguments("device.snapshot",R"({"caller":"system"})"));
 assert(!parse_capability_arguments("cards.set",R"({"left":[{"app_id":"a","app_id":"b","card_id":"x"}],"right":[]})"));
 assert(!parse_capability_arguments("cards.set",R"({"left":[{"app_id":"a","card_id":"x","unknown":1}],"right":[]})"));
 assert(parse_capability_arguments("device.name.set",R"({"name":"啊灰"})"));
 assert(!parse_capability_arguments("invocation.result",R"({"id":0})"));
 assert(!parse_capability_arguments("invocation.result",R"({"id":1.5})"));
 assert(!parse_capability_arguments("invocation.result",R"({"id":-1})"));
 assert(!parse_capability_arguments("invocation.result",R"({"id":1.0})"));
 assert(!parse_capability_arguments("invocation.result",R"({"id":18446744073709551616})"));
 assert(!parse_capability_arguments("audio.volume.set",R"({"percent":10} {})"));
 assert(!parse_capability_arguments("audio.volume.set",R"({"percent":NaN})"));
 assert(!parse_capability_arguments("audio.volume.set",R"({/* comment */"percent":20})"));
 assert(!parse_capability_arguments("audio.volume.set",R"({"percent":20,)"));
 assert(!parse_capability_arguments("device.name.set",R"({"name":"bad\u0000name"})"));
 assert(!parse_capability_arguments("device.name.set",std::string("{\"name\":\"")+char(0xff)+"\"}"));
 assert(!parse_capability_arguments("device.snapshot",std::string(2049,' ')));
 assert(!parse_capability_arguments("cards.set",R"({"left":[],"right":[],"left":[]})"));
 assert(!parse_capability_arguments("cards.set",R"({"left":[{"app_id":"a","card_id":"x","c\u0061rd_id":"y"}],"right":[]})"));
 assert(!parse_capability_arguments("cards.set",R"({"left":[[[[[[[[[]]]]]]]]],"right":[]})"));
 auto percent=parse_capability_arguments("display.brightness.set",R"({"percent":30.5})");
 assert(percent && std::get<Percent>(percent->arguments).value==30.5);
 auto mute=parse_capability_arguments("audio.mute.set",R"({"muted":false})");
 assert(mute && !std::get<Mute>(mute->arguments).value);
 auto timeout=parse_capability_arguments("display.timeout.set",R"({"seconds":30.0})");
 assert(timeout && std::get<Timeout>(timeout->arguments).seconds==30);
 auto name=parse_capability_arguments("device.name.set",R"({"name":"啊灰"})");
 assert(name && std::get<DeviceName>(name->arguments).value=="啊灰");
 auto zone=parse_capability_arguments("time.zone.set",R"({"timezone":"CST-8"})");
 assert(zone && std::get<TimeZone>(zone->arguments).value=="CST-8");
 auto preference=parse_capability_arguments("preferences.theme.set",R"({"id":"dark"})");
 assert(preference && std::get<PreferenceId>(preference->arguments).value=="dark");
 auto target=parse_capability_arguments("app.launch",R"({"manifest_id":"app.hello"})");
 assert(target && std::get<AppTarget>(target->arguments).manifest_id=="app.hello");
 auto page=parse_capability_arguments("settings.open_page",R"({"page_id":"settings.display"})");
 assert(page && std::get<SettingsPage>(page->arguments).page_id=="settings.display");
 auto face=parse_capability_arguments("watchface.select",R"({"id":"tiger"})");
 assert(face && std::get<WatchFaceId>(face->arguments).value=="tiger");
 auto cards=parse_capability_arguments("cards.set",R"({"right":[{"card_id":"battery","app_id":"system"}],"left":[{"app_id":"hello","card_id":"summary"}]})");
 assert(cards);
 const auto &configuration=std::get<CardConfiguration>(cards->arguments);
 assert((configuration.left==std::vector<CardKey>{{"hello","summary"}}));
 assert((configuration.right==std::vector<CardKey>{{"system","battery"}}));
 auto invocation=parse_capability_arguments("invocation.result",R"({"id":18446744073709551615})");
 assert(invocation && std::get<InvocationId>(invocation->arguments).value==UINT64_MAX);
 assert(std::holds_alternative<NoArguments>(parse_capability_arguments("device.snapshot","{}")->arguments));
 std::string items;
 for(int i=0;i<8;++i) items+=(i?",":"")+std::string(R"({"app_id":"a","card_id":"x"})");
 assert(parse_capability_arguments("cards.set","{\"left\":["+items+"],\"right\":[]}"));
 items+=R"(,{"app_id":"a","card_id":"x"})";
 assert(!parse_capability_arguments("cards.set","{\"left\":["+items+"],\"right\":[]}"));
}
''')
            component=ROOT/'firmware/components/espocket_system'
            subprocess.run([os.environ.get('CXX','clang++'),'-std=c++23','-DBOOST_NO_USER_CONFIG','-I',str(component/'src'),'-I',str(ROOT/'firmware/components/espocket_navigation/include'),'-I',str(ROOT/'firmware/managed_components/espressif__esp-boost/src'),str(component/'src/assistant_capability.cpp'),str(temp/'boost.cpp'),str(temp/'test.cpp'),'-o',str(temp/'test')],check=True)
            subprocess.run([str(temp/'test')],check=True)
if __name__=='__main__':unittest.main()
