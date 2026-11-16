"""Exercise ESP-selected production Asio interrupter against a real select boundary."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from prepare_patched_component import prepare


class EspInterrupterTest(unittest.TestCase):
    def test_interrupter_descriptor_is_selectable_and_wakes_blocked_wait(self):
        component = 'espressif__esp-boost'
        with tempfile.TemporaryDirectory(prefix='espocket-esp-interrupter-') as temporary:
            directory = Path(temporary)
            patched = prepare(ROOT / 'firmware/managed_components' / component,
                              ROOT / 'firmware/patches' / component / '0.6.0/manifest.json', directory / 'boost')
            source = patched / 'src'
            virtual = (source / 'boost/config/src/esp32.cpp').read_text()
            fd_min = re.search(r'VIRTUAL_PIPE_FD_MIN\s*=\s*(\d+)', virtual)[1]
            def methods(name):
                text = (source / f'boost/asio/detail/impl/{name}.ipp').read_text()
                return text[text.index(f'{name}::{name}()'):text.index('} // namespace detail')]
            code = r'''
#include <atomic>
#include <cassert>
#include <cerrno>
#include <cstdint>
#include <fcntl.h>
#include <map>
#include <mutex>
#include <vector>
#include <thread>
#include <sys/select.h>
#include <unistd.h>
#include <boost/asio/detail/select_interrupter.hpp>
#include <boost/asio/detail/posix_fd_set_adapter.hpp>
#include <boost/asio/detail/impl/throw_error.ipp>
#include <boost/asio/impl/error.ipp>
#include <boost/system/system_error.hpp>
struct esp_vfs_eventfd_config_t {unsigned max_fds;};
constexpr int ESP_OK=0,ESP_ERR_INVALID_STATE=1;
int registrations=0;int registration_result=ESP_OK;bool fail_open=false;int open_errno=EMFILE;unsigned capacity=16;std::map<int,int> peers;std::mutex peer_mutex;
int esp_vfs_eventfd_register(const esp_vfs_eventfd_config_t* config){++registrations;assert(config->max_fds>=8);return registration_result;}
int test_eventfd(unsigned value,int flags){
 std::lock_guard guard(peer_mutex);assert(value==0&&flags==0);
 if(fail_open||peers.size()>=capacity){if(open_errno)errno=open_errno;return -1;}
 int fds[2];assert(::pipe(fds)==0);fcntl(fds[0],F_SETFL,O_NONBLOCK);peers[fds[0]]=fds[1];return fds[0];
}
// Replace only ESP platform I/O. A virtual descriptor cannot be selected;
// an IDF eventfd is represented by a real host descriptor with selectable I/O.
int test_pipe(int* fds){fds[0]=VIRTUAL_FD_MIN;fds[1]=VIRTUAL_FD_MIN+1;return 0;}
ssize_t test_write(int fd,const void* p,size_t n){std::lock_guard guard(peer_mutex);assert(peers.contains(fd));return ::write(peers.at(fd),p,n);}
ssize_t test_read(int fd,void* p,size_t n){uint64_t value=0,sum=0;ssize_t result;while((result=::read(fd,&value,sizeof(value)))>0)sum+=value;if(sum){*static_cast<uint64_t*>(p)=sum;return n;}return result;}
int test_close(int fd){std::lock_guard guard(peer_mutex);if(fd>=VIRTUAL_FD_MIN)return 0;if(peers.contains(fd)){::close(peers.at(fd));peers.erase(fd);}return ::close(fd);}
int test_fcntl(int,int,...){return 0;}
#define pipe test_pipe
#define eventfd test_eventfd
#define read test_read
#define write test_write
#define close test_close
#define fcntl test_fcntl
namespace boost::asio::detail {
#if defined(BOOST_ASIO_HAS_EVENTFD)
''' + methods('eventfd_select_interrupter') + r'''
#else
''' + methods('pipe_select_interrupter') + r'''
#endif
}
#undef pipe
#undef eventfd
#undef read
#undef write
#undef close
#undef fcntl
int main(int argc,char** argv){
 using boost::asio::detail::select_interrupter;
 int prior_attempts=0;
 if(argc>1 && argv[1][0]=='c'){
  std::atomic<int> ready=0;std::vector<std::thread> workers;
  for(int i=0;i<8;++i)workers.emplace_back([&]{select_interrupter item;++ready;while(ready<8)std::this_thread::yield();item.interrupt();item.interrupt();assert(item.reset());});
  for(auto& worker:workers)worker.join();assert(registrations==1&&peers.empty());return 0;
 }
 if(argc>1 && argv[1][0]=='f'){
  registration_result=2;bool threw=false;
  try{select_interrupter unavailable;}catch(const boost::system::system_error&){threw=true;}
  assert(threw && peers.empty() && registrations==1);
  registration_result=ESP_OK;threw=false;
  try{select_interrupter unavailable;}catch(const boost::system::system_error&){threw=true;}
  assert(threw&&peers.empty()&&registrations==1);return 0;
 }
 if(argc>1 && argv[1][0]=='e')registration_result=ESP_ERR_INVALID_STATE;
 if(argc>1 && argv[1][0]=='s'){registration_result=ESP_ERR_INVALID_STATE;capacity=2;open_errno=0;}
 {
  select_interrupter interrupt;
  boost::asio::detail::posix_fd_set_adapter fds;
  assert(fds.set(interrupt.read_descriptor()) && "ESP interrupter must fit the actual Asio fd_set");
  std::atomic<bool> entered=false;bool woke=false;
  std::thread waiter([&]{
   fd_set set;FD_ZERO(&set);FD_SET(interrupt.read_descriptor(),&set);
   timeval timeout{1,0};entered=true;
   woke=::select(interrupt.read_descriptor()+1,&set,nullptr,nullptr,&timeout)==1;
  });
  while(!entered)std::this_thread::yield();
  interrupt.interrupt();interrupt.interrupt();waiter.join();assert(woke);
  assert(interrupt.reset());
    fd_set cleared;FD_ZERO(&cleared);FD_SET(interrupt.read_descriptor(),&cleared);
  timeval immediate{0,0};assert(::select(interrupt.read_descriptor()+1,&cleared,nullptr,nullptr,&immediate)==0);
  interrupt.recreate();interrupt.interrupt();assert(interrupt.reset());
  select_interrupter second;assert(registrations==1+prior_attempts);
  if(capacity==2){bool exhausted=false;errno=0;try{select_interrupter third;}catch(const boost::system::system_error& error){exhausted=true;assert(error.code().value()==EMFILE);}assert(exhausted&&peers.size()==2);}
 }
 assert(peers.empty());
 fail_open=true;open_errno=0;errno=0;bool threw=false;
 try{select_interrupter unavailable;}catch(const boost::system::system_error&){threw=true;}
 assert(threw&&peers.empty()); // Never fall back to the unselectable virtual pipe.
 fail_open=false;{select_interrupter recovered;assert(registrations==1+prior_attempts);}
 assert(peers.empty());
}
'''
            cpp = directory / 'test.cpp'
            binary = directory / 'test'
            cpp.write_text(code.replace('VIRTUAL_FD_MIN', fd_min))
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread',
                            '-Wno-macro-redefined', '-DBOOST_NO_USER_CONFIG',
                            '-DBOOST_PLATFORM_CONFIG="boost/config/platform/esp32.hpp"',
                            '-DBOOST_ASIO_SEPARATE_COMPILATION', '-DBOOST_ASIO_DISABLE_KQUEUE', '-DBOOST_ASIO_DISABLE_EPOLL',
                            '-DESP_PLATFORM=1', '-DCONFIG_COMPILER_CXX_RTTI=1', '-DCONFIG_COMPILER_CXX_EXCEPTIONS=1',
                            '-DCONFIG_BOOST_ASIO_ENABLED=1', '-I', str(source), str(cpp), '-o', str(binary)], check=True)
            for mode in ("normal", "failed-registration", "existing-registration", "small-existing-capacity", "concurrent-first-use"):
                subprocess.run([str(binary), mode], check=True, timeout=5)


if __name__ == '__main__':
    unittest.main()
