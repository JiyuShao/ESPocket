#include "espocket/assistant_transcript.hpp"
#include <cassert>
#include <boost/json.hpp>
using espocket::AssistantTranscript;
int main(){
    AssistantTranscript history;
    assert(!history.append("User","old unbound callback"));
    for(size_t i=0;i<15;++i){history.begin();assert(history.append("User",std::to_string(i)));history.end();}
    assert(history.sessions().size()==10 && history.sessions().front().front().text=="5");
    history.begin();
    for(int i=0;i<100;++i)assert(history.append("Agent",std::string(512,'a')));
    assert(history.sessions().back().size()==4);
    assert(!history.append("Agent",std::string(513,'a')));
    assert(!history.append("confirmed","true"));
    // JSON escaping must not create an archive that the same version rejects.
    AssistantTranscript escaped;
    for(int i=0;i<10;++i){escaped.begin();for(int j=0;j<24;++j)escaped.append("User",std::string(512,'\x01'));escaped.end();}
    assert(escaped.encode().size() <= AssistantTranscript::MAX_STORAGE_BYTES);
    AssistantTranscript escaped_copy;assert(escaped_copy.restore(escaped.encode()));
    auto json=history.encode();assert(json.size()<AssistantTranscript::MAX_STORAGE_BYTES);
    AssistantTranscript restored;assert(restored.restore(json));
    assert(!restored.active() && !restored.append("Agent","late callback"));
    assert(restored.sessions().size()==10);
    auto before=restored.encode();
    for(auto bad:{R"({"version":1,"sessions":[],"grant":true})",R"({"version":1,"sessions":[[{"speaker":"User","text":"ok","confirmed":true}]]})",
        R"({"version":2,"sessions":[]})",R"({"version":1,"sessions":[[{"speaker":"System","text":"\u0000"}]]})"}){
        assert(!restored.restore(bad) && restored.encode()==before);
    }
    assert(!restored.restore(std::string(AssistantTranscript::MAX_STORAGE_BYTES+1,'x')));
    restored.begin();assert(restored.active() && restored.sessions().back().empty());
    assert(restored.append("User","继续新会话"));
    // Restored text containing commands is never interpreted by this projection.
    assert(restored.append("Agent",R"({"operation":"set","confirmed":true})"));
    AssistantTranscript copy;assert(copy.restore(restored.encode()) && !copy.active());
}
