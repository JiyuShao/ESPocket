"""Chat transcript events share one short UI flush window."""
from pathlib import Path
import subprocess
import unittest

APP = Path(__file__).resolve().parents[1]


class HistoryUpdateCoalescingTest(unittest.TestCase):
    def test_contiguous_transcript_events_use_one_gui_flush(self):
        script = r'''
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync(require('path').join(require('path').dirname(process.argv[1]),'operations.js'),'utf8').replace(/^export /gm,'')+'\n'+fs.readFileSync(process.argv[1],'utf8').replace(/^import[^\n]+\n/gm,'');
let nextTimer=10;const timers=new Map();let guiCalls=0;
const c=vm.createContext({createI18nBundle:()=>({}),brookesia:{print:()=>{}}});
vm.runInContext(source,c);
c.timerHandle=1;c.selectedAgentName='fixture';c.agentAttributes=[{Name:'fixture',support_general_events:['UserSpeakingTextGot']}];c.agentStarted=true;c.currentPage=c.PAGE_CHAT;
c.gui=()=>{++guiCalls;return {success:true}};
c.timer=(_name,params)=>{if(params.TimerId){timers.delete(params.TimerId);return {success:true}}const id=++nextTimer;timers.set(id,params.Name);return {success:true,data:id}};
c.appendHistory('User','first');c.appendHistory('Agent','second');
assert.equal(c.history.length,2);assert(c.history.every(item=>item.itemPath===''),'events must not render synchronously');assert.equal(guiCalls,0,'events must not call GUI synchronously');
assert.equal([...timers.values()].filter(name=>name===c.HISTORY_UPDATE_TIMER_NAME).length,1);
const update=[...timers.entries()].find(([,name])=>name===c.HISTORY_UPDATE_TIMER_NAME)[0];
c.brookesia_app.on_timer(update,c.HISTORY_UPDATE_TIMER_NAME);
assert(c.history.every(item=>item.itemPath.length>0));assert(guiCalls>0,'timer must flush transcript to GUI');
c.appendHistory('User','third');assert.equal(c.history[2].itemPath,'');c.brookesia_app.on_timer(c.historyUpdateTimerId,c.HISTORY_UPDATE_TIMER_NAME);assert(c.history[2].itemPath.length>0);
'''
        subprocess.run(['node', '-e', script, str(APP / 'src/app/chatbot/lifecycle.js')], check=True)


if __name__ == '__main__':
    unittest.main()
