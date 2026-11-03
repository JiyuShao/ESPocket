"""Real Shell launch/loading methods with controlled public GUI/LVGL boundaries.

These are Host presentation and resource checks, not rendered visual or PWR timing
acceptance. Core admission and actual System launch ownership remain separate.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
OWNER = ROOT / 'firmware/components/shell_circular'


class CircularStartupResources(unittest.TestCase):
    def test_actual_cmake_stages_the_core_startup_document(self):
        system = (ROOT / 'firmware/components/espocket_system/src/system.cpp').read_text()
        path = re.search(r'config.startup_overlay.root_path = "([^"]+)";', system).group(1)
        self.assertIn('config.startup_overlay.enabled = true;', system)
        self.assertIn('config.startup_overlay.min_present_ms = 0;', system)
        self.assertIn('config.app_launch_transition.enabled = false;', system)
        with tempfile.TemporaryDirectory(prefix='circular-startup-stage-') as temp:
            stage = Path(temp) / 'system'
            script = Path(temp) / 'stage.cmake'
            script.write_text(f'include("{OWNER}/tools/stage_startup.cmake")\n'
                              f'espocket_stage_circular_startup("{stage}")\n')
            subprocess.run(['cmake', '-P', str(script)], check=True)
            self.assertEqual((stage / path).read_bytes(), (OWNER / 'resources/startup.json').read_bytes())
        document = json.loads((OWNER / 'resources/startup.json').read_text())
        screen = next(a for a in document['assets'] if a['id'] == 'startup')
        self.assertFalse(screen['commonProps']['clickable'])
        self.assertFalse(screen['commonProps']['scrollable'])
        self.assertEqual(screen['placement']['width'], '${env.widthDp}')
        self.assertEqual(screen['placement']['height'], '${env.heightDp}')
        self.assertEqual(screen['style']['bgColor'], '#10161F')
        self.assertEqual(screen['style']['radius'], '999dp')

    def test_round_launch_resource_and_existing_fallback_artwork(self):
        assets = json.loads((OWNER / 'resources/gui.json').read_text())['assets']
        launch = next(a['node'] for a in assets if a['id'] == 'startup_launch')
        def check_input(node):
            self.assertFalse(node['commonProps']['clickable'])
            self.assertFalse(node['commonProps']['scrollable'])
            self.assertNotIn('events', node)
            for child in node.get('children', []):
                check_input(child)
        check_input(launch)
        surface, box, title = launch['children']
        self.assertEqual(surface['style']['radius'], '999dp')
        self.assertEqual(box['children'][1]['imageProps']['src'],
                         '${image.espocket.shell.circular.launcher.fallback}')
        self.assertIn('espocket.shell.circular.launcher.fallback',
                      (OWNER / 'src/launcher_icons_generated.hpp').read_text())
        self.assertEqual(title['id'], 'title')


class CircularStartupOwner(unittest.TestCase):
    def test_actual_loading_launch_and_revocation_scenarios(self):
        code = r'''
#include "espocket/circular_shell.hpp"
#include "lvgl.h"
#include <iostream>
using namespace espocket;
using namespace esp_brookesia::system::core;
int live_pills() {int n=0;for(auto* p:layer.children)if(!p->deleted)++n;return n;}
int main() {
 AppContext context; ShellHost host;
 int launch_requests=0;
 host.launch_app=[&](auto,auto)->std::expected<void,std::string>{++launch_requests;return {};};
 host.launcher_apps=[](auto)->std::expected<std::vector<LauncherApp>,std::string>{return std::vector<LauncherApp>{
  {7,"org.app","Example","artwork",true,true,true,false},
  {8,"org.other","Missing","lost",true,true,true,false}};};
 CircularShell shell(0,host);assert(shell.on_start(context));auto& gui=context.gui();
 assert(shell.show_loading(7,true));assert(gui.animation_starts==8 && gui.views.size()==1);
 assert(gui.image_leases["artwork"]==1 && live_pills()==1);
 auto path=*gui.views.begin();
 assert(gui.bindings[path+"/icon_box/image:src"]=="artwork");
 assert(gui.bindings[path+"/icon_box/launch_fallback:hidden"]=="true");
 assert(shell.show_loading(7,true));assert(gui.animation_starts==8 && gui.image_leases["artwork"]==1);
 assert(!shell.show_loading(8,true)); // One accepted presentation Owner.
 assert(shell.show_loading(7));shell.hide_loading(7);
 assert(gui.views.size()==1 && live_pills()==1); // App wait cannot clear startup.
 shell.hide_loading(8,true);assert(gui.views.size()==1); // Wrong Owner cannot revoke.
 shell.hide_loading(7,true);assert(gui.views.empty() && gui.animations.empty());
 assert(gui.image_leases["artwork"]==0 && live_pills()==0);
 assert(shell.show_loading(7,true));assert(shell.show_loading(7));
 shell.hide_loading(7,true);assert(gui.views.empty() && live_pills()==1); // Startup cannot clear App wait.
 shell.hide_loading(7);assert(live_pills()==0);
 gui.fail_preload=true;assert(shell.show_loading(8,true));path=*gui.views.begin();
 assert(gui.bindings[path+"/icon_box/image:hidden"]=="true" && gui.bindings[path+"/icon_box/launch_fallback:hidden"]=="false");
 assert(gui.image_leases["lost"]==0);shell.hide_loading(8,true);gui.fail_preload=false;
 // Failed GUI cleanup retains the exact view/icon and blocks replacement.
 assert(shell.show_loading(7,true));gui.fail_destroy=true;shell.hide_loading(7,true);
 assert(gui.views.size()==1 && gui.animations.empty() && gui.image_leases["artwork"]==1);
 assert(!shell.show_loading(8,true));gui.fail_destroy=false;
 assert(shell.on_timer(context,1,"espocket.home_intent"));
 assert(gui.views.empty() && gui.image_leases["artwork"]==0 && live_pills()==0);
 // Resource release can fail after view removal; retain that lease for retry.
 assert(shell.show_loading(7,true));gui.fail_release=true;shell.hide_loading(7,true);
 assert(gui.views.empty() && gui.image_leases["artwork"]==1 && live_pills()==1);
 assert(!shell.show_loading(8,true));gui.fail_release=false;
 assert(shell.on_timer(context,1,"espocket.home_intent"));
 assert(gui.image_leases["artwork"]==0 && live_pills()==0);
 // Failed startup view creation leaves the original noninteractive Loading pill.
 gui.fail=true;assert(!shell.show_loading(7,true));assert(live_pills()==1);
 gui.fail=false;shell.hide_loading(7,true);assert(live_pills()==0);
 gui.fail_bindings=true;assert(!shell.show_loading(7,true));
 assert(gui.views.empty() && gui.image_leases["artwork"]==0);
 gui.fail_bindings=false;shell.hide_loading(7,true);
 // Failure of all animations snaps final static geometry rather than leaving a tiny launch surface.
 gui.fail_animation=true;assert(shell.show_loading(7,true));path=*gui.views.begin();
 assert(gui.bindings[path+"/surface:width"]=="466" && gui.bindings[path+"/surface:height"]=="466");
 assert(gui.bindings[path+"/icon_box:width"]=="102");
 shell.hide_loading(7,true);gui.fail_animation=false;
 // Home deletes the animation target. No completion callback can re-admit work.
 assert(shell.show_loading(7,true));assert(shell.show_watch_face());
 assert(gui.views.empty() && gui.animations.empty() && gui.image_leases["artwork"]==0);
 shell.hide_loading(7,true);assert(launch_requests==0);
 assert(shell.show_loading(7,true));assert(shell.show_surface(ShellSurface::QuickSettings));
 assert(gui.views.empty() && gui.animations.empty() && gui.image_leases["artwork"]==0);
 assert(shell.dismiss_quick_settings());shell.hide_loading(7,true);
 assert(shell.show_loading(7,true));assert(shell.on_stop(context));
 assert(gui.views.empty() && gui.animations.empty() && gui.image_leases["artwork"]==0 && live_pills()==0);
 assert(shell.on_start(context));assert(shell.show_loading(8,true));shell.hide_loading(7,true);
 assert(gui.views.size()==1);shell.hide_loading(8,true);assert(shell.on_stop(context));
 assert(gui.views.empty() && gui.animations.empty() && launch_requests==0);
 std::cout<<"15 real Shell presentation/Owner scenarios passed; no animation admission callbacks\n";
}
'''
        with tempfile.TemporaryDirectory(prefix='circular-startup-owner-') as temp:
            folder = Path(temp)
            main = folder / 'main.cpp'
            main.write_text(code)
            binary = folder / 'test'
            support = OWNER / 'test/support/overlay'
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread',
                            '-I', str(support), '-I', str(OWNER / 'include'), '-I', str(OWNER / 'src'),
                            *[str(OWNER / 'src' / name) for name in
                              ('shell_overlay.cpp', 'shell_keyboard.cpp', 'shell_message_dialog.cpp', 'shell_gesture.cpp')],
                            str(support / 'shell_host_fixture.cpp'), str(main), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=15)


if __name__ == '__main__':
    unittest.main()
