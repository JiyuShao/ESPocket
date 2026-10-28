"""The Chat view must leave microphone and session control with System."""
from pathlib import Path
import subprocess
import unittest

APP = Path(__file__).resolve().parents[1]

class SystemAssistantTest(unittest.TestCase):
    def test_native_session_detach_and_generation_fencing(self):
        script = r'''
const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const source=fs.readFileSync(path.join(path.dirname(process.argv[1]),'operations.js'),'utf8').replace(/^export /gm,'')+'\n'+fs.readFileSync(process.argv[1],'utf8').replace(/^import[^\n]+\n/gm,'');
function fixture(){
 const calls=[],pending=[];
 const c=vm.createContext({createI18nBundle:()=>({}),brookesia:{print:()=>{}},espocketAssistant:{dispatch:raw=>{calls.push(JSON.parse(raw).operation);return new Promise((resolve,reject)=>pending.push({resolve,reject}));}}});
 vm.runInContext(source,c);c.navigationAlive=true;c.navigationEpoch=1;c.agentReady=true;c.agentStarted=true;
 c.refreshUi=()=>{};c.scheduleLatestHistoryScroll=()=>{};c.scheduleHistoryUiRefresh=()=>{};
 c.agent=()=>{throw Error('native mode bypassed System')};c.callAsync=c.agent;
 for(const name of ['stopTimer','cancelHistoryUiRefresh','clearHistory','clearAgentOptions','stopSupportServices'])c[name]=()=>{};
 return {c,calls,pending};
}
const flush=async()=>{for(let i=0;i<12;i++)await Promise.resolve()};
(async()=>{
 const f=fixture();f.c.startAgent();assert.deepEqual(f.calls,['start']);
 f.pending.shift().resolve('{}');await flush();
 f.c.suspendAgentIfStarted();assert.deepEqual(f.calls,['start','pause']);
 f.pending.shift().resolve('{}');await flush();
 assert(f.c.agentSuspendedByApp);f.c.resumeAgentIfSuspended();assert.equal(f.calls.at(-1),'start');
 f.pending.shift().resolve('{}');await flush();
 f.c.agentSleeping=true;f.c.wakeSleepingAgent();assert.equal(f.calls.at(-1),'start');
 f.pending.shift().resolve('{}');await flush();
 f.c.brookesia_app.on_stop();assert.equal(f.calls.at(-1),'detach');assert(!f.calls.includes('end'));
 const stale=fixture();const old=stale.c.attachSystemAssistant();
 ++stale.c.navigationEpoch;stale.c.detachSystemAssistant();
 stale.pending.shift().resolve(JSON.stringify({agent_started:true,suspended:false,history:[{speaker:'Agent',text:'old'}]}));
 assert.equal(await old,false);assert.equal(stale.c.systemAssistantAttached,false);assert.equal(stale.c.history.length,0);
 // A native start failure cannot change the status of a later Running Instance.
 const failure=fixture();failure.c.startAgent();++failure.c.navigationEpoch;
 const before=failure.c.statusText;failure.pending.shift().reject(Error('old'));await flush();
 assert.equal(failure.c.statusText,before);
 // Ending an interaction invalidates cached attachment so future starts attach again.
 const end=fixture();end.c.systemAssistantAttached=true;end.c.stopAgent();
 assert.equal(end.calls.at(-1),'end');assert.equal(end.c.systemAssistantAttached,false);
})().catch(e=>{console.error(e);process.exitCode=1});
'''
        subprocess.run(['node','-e',script,str(APP/'src/app/chatbot/lifecycle.js')],check=True)

if __name__ == '__main__':
    unittest.main()
