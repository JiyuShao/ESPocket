#include "espocket/brightness_invocation.hpp"
#include "espocket/brightness_tool.hpp"
#include <cassert>
#include <boost/json.hpp>
#include <semaphore>
#include <thread>
#include <atomic>
#include <cmath>
using namespace espocket;
using semantic::ResultStatus;
int main() {
    // Distinct protocol edges: MCP's tool schema and Responses function shape
    // must not silently share field names or expose internal authority fields.
    const auto mcp=boost::json::parse(brightness_mcp_tool()).as_object();
    const auto responses=boost::json::parse(brightness_responses_tool()).as_object();
    assert(mcp.at("name")=="display.brightness.set" && mcp.contains("inputSchema") && !mcp.contains("parameters"));
    assert(responses.at("type")=="function" && responses.at("name")=="display_brightness_set");
    assert(responses.at("strict").as_bool() && responses.at("parameters")==mcp.at("inputSchema"));
    assert(mcp.at("annotations").as_object().at("readOnlyHint")==false);
    const auto &schema=mcp.at("inputSchema").as_object();
    assert(schema.at("additionalProperties")==false && schema.at("properties").as_object().size()==1);
    assert(!mcp.contains("permission") && !responses.contains("risk"));
    uint64_t now = 100;
    double actual = 40;
    int writes = 0, reads = 0;
    bool fail_write = false, fail_read = false, owner_admitted = true;
    std::function<void()> observe_hook, write_hook;
    semantic::Brightness owner("panel.selected", [&]() -> std::expected<double, std::string> {
        ++reads;
        if (observe_hook) observe_hook();
        if (fail_read) return std::unexpected("backend_secret");
        return actual;
    }, [&](double value) -> std::expected<void, std::string> {
        ++writes; actual = value;
        if (write_hook) write_hook();
        if (fail_write) return std::unexpected("backend_secret");
        return {};
    }, [&](const semantic::Access &access) {
        return semantic::Permission{access.caller.kind == semantic::CallerKind::ProductUi,
            owner_admitted, owner_admitted};
    });
    BrightnessInvocation calls(owner, [&] { return now; });
    auto scope = calls.open_interaction();
    assert(!calls.prepare({}, "fake", 60));
    assert(!calls.prepare(scope, "nan", NAN));
    assert(!calls.prepare(scope, "dark", 0));
    // Copying an internal caller string is insufficient to use the new path.
    assert(owner.set({semantic::CallerKind::Assistant, "espocket.assistant", 0}, 60).status == ResultStatus::NotExecuted);
    auto p = calls.prepare(scope, "one", 60).value();
    assert(writes == 0 && reads == 0);
    assert(calls.prepare(scope,"one",60)->id == p.id);
    assert(!calls.prepare(scope,"one",61));
    assert(!calls.execute(p.id) && !calls.confirm(p.id, 10, true));
    assert(calls.bind_dialog(p.id,10));
    assert(!calls.bind_dialog(p.id,11) && !calls.confirm(p.id,11,true));
    assert(calls.confirm(p.id,10,true) && !calls.confirm(p.id,10,true));
    assert(calls.execute(p.id) && !calls.execute(p.id));
    assert(writes == 1 && calls.snapshot(p.id)->result->status == ResultStatus::Succeeded);
    assert(brightness_tool_result(*calls.snapshot(p.id)).find("Succeeded") != std::string::npos);
    assert(calls.prepare(scope,"one",60)->result && writes == 1);
    // A deadline remains absolute, including after local acceptance.
    auto expired = calls.prepare(scope,"expired",70).value();
    assert(calls.bind_dialog(expired.id,12)); now += BrightnessInvocation::CONFIRMATION_MS;
    assert(!calls.confirm(expired.id,12,true) && !calls.execute(expired.id));
    auto ready_expired = calls.prepare(scope,"ready-expired",70).value();
    assert(calls.bind_dialog(ready_expired.id,13) && calls.confirm(ready_expired.id,13,true));
    now += BrightnessInvocation::CONFIRMATION_MS;
    assert(!calls.execute(ready_expired.id) && writes == 1);
    auto prepare_ready = [&](const char *name, uint64_t dialog) {
        auto value = calls.prepare(scope,name,70).value();
        assert(calls.bind_dialog(value.id,dialog) && calls.confirm(value.id,dialog,true));
        return value.id;
    };
    // Deterministic revocation while a real adapter read is blocked. No write.
    auto racing = prepare_ready("race-before",14);
    std::binary_semaphore entered(0), release(0);
    observe_hook = [&] { entered.release(); release.acquire(); };
    std::thread worker([&] { calls.execute(racing); });
    entered.acquire(); calls.revoke(scope); release.release(); worker.join(); observe_hook = {};
    assert(writes == 1 && calls.snapshot(racing)->result->status == ResultStatus::Cancelled);
    assert(!calls.prepare(scope,"stale",60));
    scope = calls.open_interaction();
    // Revocation after adapter takes irrevocable ownership cannot report rollback.
    racing = prepare_ready("race-after",15);
    write_hook = [&] { entered.release(); release.acquire(); };
    std::thread submitted([&] { calls.execute(racing); });
    entered.acquire(); calls.revoke(scope);
    assert(!calls.cancel(racing)); release.release(); submitted.join(); write_hook = {};
    assert(writes == 2 && actual == 70 && calls.snapshot(racing)->result->status == ResultStatus::Succeeded);
    // Provider retirement has the same real Owner claim boundary as End.
    scope=calls.open_interaction();
    auto lease=std::make_shared<AssistantDeliveryLease>();
    auto leased=calls.prepare(scope,"provider-before",70,lease).value();
    assert(calls.bind_dialog(leased.id,115) && calls.confirm(leased.id,115,true));
    observe_hook=[&]{entered.release();release.acquire();};
    std::thread before([&]{calls.execute(leased.id);});
    entered.acquire();lease->revoke();release.release();before.join();observe_hook={};
    assert(writes==2 && calls.snapshot(leased.id)->result->status==ResultStatus::Cancelled);
    scope=calls.open_interaction();
    scope = calls.open_interaction();
    auto unknown = prepare_ready("unknown",16); fail_write = true;
    calls.execute(unknown); fail_write = false;
    assert(calls.snapshot(unknown)->result->status == ResultStatus::Uncertain && writes == 3);
    assert(brightness_tool_result(*calls.snapshot(unknown)).find("backend_secret") == std::string::npos);
    assert(!calls.execute(unknown));
    auto observation = prepare_ready("observe",17);
    write_hook = [&] { fail_read = true; };
    calls.execute(observation); fail_read = false; write_hook = {};
    assert(calls.snapshot(observation)->result->status == ResultStatus::Uncertain && writes == 4);
    auto denied = prepare_ready("owner-denied",18); owner_admitted = false;
    calls.execute(denied); owner_admitted = true;
    assert(calls.snapshot(denied)->result->status == ResultStatus::NotExecuted && writes == 4);
    scope = calls.open_interaction();
    for (size_t i=0;i<BrightnessInvocation::MAX_REQUESTS;++i)
        assert(calls.prepare(scope,std::to_string(i),60));
    assert(!calls.prepare(scope,"overflow",60));
    assert(calls.prepare(scope,"0",60)); // Full table still resolves known duplicates.
    scope = calls.open_interaction();
    auto stale = calls.prepare(scope,"owner-stale",60).value();
    calls.bind_dialog(stale.id,19); owner.invalidate();
    assert(!calls.confirm(stale.id,19,true) && !calls.execute(stale.id));
    for (auto bad : {"", "{}", "null", "[]", "60", R"({"percent":"60"})", R"({"percent":null})",
        R"({"percent":true})", R"({"PERCENT":60})", R"({"percent":60,"confirmed":true})",
        R"({"percent":60,"percent":70})", R"({"percent":60,"p\u0065rcent":60})",
        R"({"percent":-1})", R"({"percent":101})", R"({"percent":1e999})", R"({"percent":NaN})",
        R"({"percent":60} {})", R"({"percent":{"percent":60}})"}) assert(!parse_brightness_arguments(bad));
    for (auto good : {R"({"percent":60})", R"({"percent":6e1})", R"({"p\u0065rcent":60})", " { \"percent\" : 60.0 } \n"})
        assert(parse_brightness_arguments(good).value() == 60);
    assert(!parse_brightness_arguments(std::string(257,' ')));
}
