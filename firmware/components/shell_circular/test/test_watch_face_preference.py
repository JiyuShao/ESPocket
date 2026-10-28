"""Exercise production preference Owner against delayed Storage acknowledgements."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[4]
class PreferenceTest(unittest.TestCase):
    def test_serial_selection_survives_view_and_session_retirement(self):
        component=ROOT/'firmware/components/shell_circular'
        with tempfile.TemporaryDirectory(prefix='espocket-face-owner-') as directory:
            temp=Path(directory)
            (temp/'test.cpp').write_text(r'''
#include "espocket/watch_face_preference.hpp"
#include <cassert>
#include <deque>
using namespace espocket;
int main(){
 struct Save{std::string id;WatchFacePreference::Completion done;};std::deque<Save> saves;std::string persisted="initial";
 auto owner=std::make_unique<WatchFacePreference>([&](auto id,auto done){saves.push_back({id,done});return true;});
 auto finish=[&](bool good){auto job=std::move(saves.front());saves.pop_front();if(good)persisted=job.id;job.done(good?WatchFacePreference::Result{}:std::unexpected("failed"));};
 const auto old=owner->request("tiger").value();const auto newer=owner->request("blue_arctic").value();
 assert(saves.size()==1 && owner->observe(old)->state==WatchFacePreference::State::Pending);
 finish(true);assert(persisted=="tiger" && saves.size()==1 && saves.front().id=="blue_arctic");
 assert(owner->observe(old)->state==WatchFacePreference::State::Uncertain);
 finish(true);assert(persisted=="blue_arctic" && owner->observe(newer)->state==WatchFacePreference::State::Succeeded);
 const auto failed=owner->request("tiger").value();finish(false);assert(owner->observe(failed)->state!=WatchFacePreference::State::Succeeded && persisted=="blue_arctic");
 const auto retry=owner->request("tiger").value();finish(true);assert(owner->observe(retry)->state==WatchFacePreference::State::Succeeded);
 owner->request("blue_arctic");owner->request("pokemon_companions");owner.reset(); // GUI/session cannot drop newer queued preference.
 auto replacement=std::make_unique<WatchFacePreference>([&](auto id,auto done){saves.push_back({id,done});return true;});
 replacement->request("blue_arctic"); // new Shell selection shares the same physical sequence.
 finish(true);assert(saves.size()==1 && saves.front().id=="blue_arctic");finish(true);assert(persisted=="blue_arctic");
 replacement->request("tiger");auto latest=replacement->request("pokemon_companions").value();finish(true);finish(false);
 assert(persisted=="tiger" && replacement->observe(latest)->state==WatchFacePreference::State::Uncertain);
 assert(saves.empty());replacement.reset();
 WatchFacePreference unavailable([](auto,auto){return false;});auto rejected=unavailable.request("tiger").value();assert(unavailable.observe(rejected)->state==WatchFacePreference::State::Uncertain && unavailable.observe(rejected)->detail=="storage_submission_failed");
}
''')
            binary=temp/'test'
            subprocess.run([os.environ.get('CXX','clang++'),'-std=c++23','-pthread','-I',str(component/'include'),str(component/'src/watch_face_preference.cpp'),str(temp/'test.cpp'),'-o',str(binary)],check=True)
            subprocess.run([str(binary)],check=True,timeout=10)
if __name__=='__main__':unittest.main()
