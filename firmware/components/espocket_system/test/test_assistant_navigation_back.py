"""Real Navigator + production System Back routing and Assistant completion.

Core/Settings ports are doubled; no full GUI or physical input claim.
"""
import unittest
from test_assistant_system_owner import run_system_owner

BACK_TEST = r'''
using namespace espocket;
using Outcome=AssistantOutcome;
using Result=AssistantOwnerWork::Result;
void install(System &system,unsigned depth=2,BackPresentation presentation=BackPresentation::Framework,
             PageNavigator::Presenter presenter=[](auto,auto){return true;}){
 auto nav=PageNavigator::create(PageDeclaration{"back.app","root",{"root","detail","other"},{},presentation},std::move(presenter));assert(nav);
 system.navigation=std::make_shared<PageNavigator>(std::move(*nav));system.running=RunningInstanceIdentity{8,1};
 assert(system.navigation->start());for(unsigned i=0;i<depth;++i)assert(system.navigation->push("detail"));
}
AssistantOwnerWork prepare(System &system){
 auto work=system.prepare_assistant_capability(CapabilityRequest{AssistantOperation::NavigationBack,NoArguments{}});assert(work);return std::move(*work);
}
Result complete(AssistantOwnerWork &work){return work.complete(AssistantOwnerResult{});}
void expect(const Result &result,Outcome status,std::string_view reason={}){
 assert(result && result->status==status);if(!reason.empty())assert(result->reason==reason);
}
int main(){
 {System s;install(s);auto work=prepare(s);const auto before=s.navigation->snapshot();
  expect(work.observe(),Outcome::Accepted);expect(complete(work),Outcome::Succeeded);
  assert(s.navigation->snapshot().page_id==before.page_id && s.navigation->snapshot().entry_id!=before.entry_id);
  const auto popped=s.navigation->snapshot().entry_id;expect(complete(work),Outcome::Succeeded);assert(s.navigation->snapshot().entry_id==popped);
  assert(s.navigation->push("other"));expect(work.observe(),Outcome::Succeeded); // Completed cause stays its own success.
 }
 {System s;install(s,1);auto work=prepare(s);expect(complete(work),Outcome::Succeeded);assert(s.navigation->snapshot().page_id=="root");}
 {System s;install(s,0);assert(!s.prepare_assistant_capability(CapabilityRequest{AssistantOperation::NavigationBack,NoArguments{}}));
  s.handle_back();assert(s.navigation->snapshot().page_id=="root"); // Root Back never becomes Home.
 }
 {System s;install(s);uint64_t token=0;s.navigation->set_back_handler([&](auto,auto value){token=value;return BackDecision::Defer;});
  auto work=prepare(s);expect(complete(work),Outcome::Accepted);expect(work.observe(),Outcome::Accepted);
  assert(!s.navigation->complete_back(token+1,true));expect(work.observe(),Outcome::Accepted);
  assert(s.navigation->complete_back(token,true));expect(work.observe(),Outcome::Succeeded);
  const auto after=s.navigation->snapshot().entry_id;assert(!s.navigation->complete_back(token,true));assert(s.navigation->snapshot().entry_id==after);
  expect(work.observe(),Outcome::Succeeded);
 }
 {System s;install(s);s.navigation->set_back_handler([](auto,auto){return BackDecision::Cancel;});
  auto work=prepare(s);const auto entry=s.navigation->snapshot().entry_id;expect(complete(work),Outcome::Cancelled,"back_cancelled");assert(s.navigation->snapshot().entry_id==entry);
 }
 {System s;install(s);uint64_t token=0;s.navigation->set_back_handler([&](auto,auto value){token=value;return BackDecision::Defer;});
  auto work=prepare(s);expect(complete(work),Outcome::Accepted);assert(s.navigation->complete_back(token,false));expect(work.observe(),Outcome::Cancelled,"back_cancelled");
  assert(!s.navigation->complete_back(token,true));s.navigation->set_back_handler({});assert(s.navigation->request_back(200));expect(work.observe(),Outcome::Cancelled);
 }
 {System s;install(s);uint64_t token=0;s.navigation->set_back_handler([&](auto,auto value){token=value;return BackDecision::Defer;});
  auto work=prepare(s);expect(complete(work),Outcome::Accepted);
  assert(!s.navigation->expire_back(100+PageNavigator::BACK_TIMEOUT_MS-1));expect(work.observe(),Outcome::Accepted);
  assert(s.navigation->expire_back(100+PageNavigator::BACK_TIMEOUT_MS)==NavigationError::BackTimeout);expect(work.observe(),Outcome::Uncertain,"back_timeout");
  assert(!s.navigation->complete_back(token,true));expect(work.observe(),Outcome::Uncertain,"back_timeout");
 }
 for(bool defer:{false,true}){System s;bool refuse=false;install(s,2,BackPresentation::Framework,[&](auto,auto){return !refuse;});
  uint64_t token=0;if(defer)s.navigation->set_back_handler([&](auto,auto value){token=value;return BackDecision::Defer;});
  auto work=prepare(s);const auto before=s.navigation->snapshot().entry_id;
  if(defer){expect(complete(work),Outcome::Accepted);refuse=true;assert(!s.navigation->complete_back(token,true));expect(work.observe(),Outcome::Failed,"back_presentation_failed");}
  else{refuse=true;expect(complete(work),Outcome::Failed,"back_presentation_failed");}
  assert(s.navigation->snapshot().entry_id==before);refuse=false;s.navigation->set_back_handler({});assert(s.navigation->request_back(200));expect(work.observe(),Outcome::Failed);
 }
 {System s;install(s);auto work=prepare(s);assert(s.navigation->push("detail"));const auto replacement=s.navigation->snapshot().entry_id;
  auto rejected=complete(work);assert(!rejected && rejected.error()=="back_target_changed");assert(s.navigation->snapshot().entry_id==replacement && !s.navigation->snapshot().back_pending);
 }
 {System s;install(s);auto work=prepare(s);assert(s.navigation->replace("other"));assert(!complete(work));}
 {System s;install(s);auto work=prepare(s);auto original=s.navigation;install(s); // Identical page/entry numbers, different true Owner.
  assert(original!=s.navigation);auto rejected=complete(work);assert(!rejected && rejected.error()=="back_target_changed");
 }
 {System s;install(s);uint64_t token=0;s.navigation->set_back_handler([&](auto,auto value){token=value;return BackDecision::Defer;});
  auto work=prepare(s);expect(complete(work),Outcome::Accepted);auto original=s.navigation;install(s);
  assert(original->complete_back(token,true));expect(work.observe(),Outcome::Uncertain,"back_owner_changed");
 }
 {System s;install(s);s.navigation->set_back_handler([](auto,auto){return BackDecision::Defer;});
  auto work=prepare(s);expect(complete(work),Outcome::Accepted);assert(s.navigation->reset_to_root());
  assert(s.navigation->push("detail"));s.navigation->set_back_handler({});assert(s.navigation->request_back(200));expect(work.observe(),Outcome::Uncertain,"back_target_changed");
 }
 {System s;install(s);auto work=prepare(s);s.running=RunningInstanceIdentity{8,2};assert(!complete(work));}
 {System s;install(s);s.navigation->set_back_handler([](auto,auto){return BackDecision::Defer;});
  auto work=prepare(s);expect(complete(work),Outcome::Accepted);s.navigation->stop();s.running.reset();expect(work.observe(),Outcome::Uncertain,"back_instance_ended");
 }
 {System s;install(s);auto work=prepare(s);s.flow_matches=false;assert(!complete(work));s.handle_back();assert(!s.edge_back_enabled_ && !s.default_back_visible_);}
 {System s;install(s);auto work=prepare(s);s.visible=false;assert(!complete(work));}
 {System s;install(s,2,BackPresentation::AppOwned);assert(!s.navigation->edge_back_enabled());const auto entry=s.navigation->snapshot().entry_id;
  s.handle_back();assert(s.navigation->snapshot().entry_id==entry); // Actual edge handler remains gated.
  auto work=prepare(s);expect(complete(work),Outcome::Succeeded);assert(s.navigation->snapshot().page_id=="detail" && s.navigation->snapshot().entry_id!=entry);
 }
 {System s;install(s);const auto entry=s.navigation->snapshot().entry_id;s.handle_back();assert(s.navigation->snapshot().entry_id!=entry);}
 for(bool matching:{false,true}){System s;install(s);s.navigation->set_back_handler([&](auto,auto token){
   if(matching)assert(s.navigation->complete_back(token,true));else assert(s.navigation->push("detail"));return BackDecision::Defer;});
  auto work=prepare(s);expect(complete(work),matching?Outcome::Succeeded:Outcome::Uncertain);
 }
 {System s;auto work=prepare(s);expect(complete(work),Outcome::Succeeded); // Existing synchronous Settings Owner contract.
  s.settings_adapter_->reject_back=true;auto refused=prepare(s);auto result=complete(refused);assert(!result && result.error()=="settings_back_rejected");
 }
}
'''


class AssistantNavigationBackTest(unittest.TestCase):
    def test_matching_owner_back_receipts_and_stale_negative_boundaries(self):
        run_system_owner(BACK_TEST)


if __name__ == '__main__':
    unittest.main()
