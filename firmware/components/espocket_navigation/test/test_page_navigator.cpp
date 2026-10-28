#include <cstdlib>
#include <cstdint>
#include <chrono>
#include <future>
#include <iostream>
#include <string>
#include <string_view>
#include <type_traits>

#include "espocket/page_navigator.hpp"

using espocket::NavigationError;
using espocket::BackDecision;
using espocket::BackPresentation;
using espocket::PageDeclaration;
using espocket::PageNavigator;

void require(bool condition, std::string_view message)
{
    if (!condition) {
        std::cerr << message << '\n';
        std::exit(1);
    }
}

int main()
{
    auto created = PageNavigator::create(
        PageDeclaration{
            .app_id = "espocket.app.hello",
            .root_page_id = "root",
            .page_ids = {"root", "detail"},
        },
        [](std::string_view, std::string_view) { return true; }
    );
    require(created.has_value(), "valid declaration should install");
    auto navigator = std::move(*created);

    require(navigator.start().has_value(), "start should show Root");
    require(navigator.snapshot().page_id == "root", "Root should be current after start");
    require(navigator.snapshot().app_id == "espocket.app.hello" &&
                !navigator.snapshot().back_pending,
            "snapshot should expose stable App and Back semantics");
    require(!navigator.snapshot().can_back, "Root must not offer Back");
    auto duplicate_root = navigator.push("root");
    require(!duplicate_root && duplicate_root.error() == NavigationError::RootPage,
            "Root must remain the unique bottom Page");
    require(navigator.snapshot().page_id == "root", "rejected Root push must preserve state");

    require(navigator.push("detail").has_value(), "declared Detail should open");
    require(navigator.snapshot().page_id == "detail", "Detail should be current after push");
    require(navigator.snapshot().can_back, "Detail should offer Back");
    auto unknown = navigator.replace("missing");
    require(!unknown && unknown.error() == NavigationError::UnknownPage &&
                navigator.snapshot().page_id == "detail",
            "unknown replacement must leave the current Page intact");
    require(navigator.replace("detail").has_value(), "declared child replacement should succeed");
    require(navigator.reset_to_root().has_value() &&
                navigator.snapshot().page_id == "root" && !navigator.snapshot().can_back,
            "reset should clear every child Page");
    require(navigator.push("detail").has_value(), "Detail should reopen after reset");

    require(navigator.pop().has_value(), "Back should return to Root");
    require(navigator.snapshot().page_id == "root", "Root should be current after Back");
    require(!navigator.snapshot().can_back, "Root must still have no Back");
    auto root_back = navigator.pop();
    require(!root_back && root_back.error() == NavigationError::AtRoot,
            "Back at Root must fail without leaving App");

    navigator.stop();
    int target_diagnostics = 0;
    std::string reported_card;
    navigator.set_diagnostic_handler([&](NavigationError error, std::string_view card_id) {
        require(error == NavigationError::TargetUnavailable,
                "missing Card should report target_unavailable");
        ++target_diagnostics;
        reported_card = card_id;
    });
    auto missing_card = navigator.start_from_card("removed-card");
    require(!missing_card && missing_card.error() == NavigationError::TargetUnavailable,
            "removed Card target should report a diagnostic error");
    require(navigator.snapshot().page_id == "root" && !navigator.snapshot().can_back,
            "removed Card target must fall back to Root");
    require(target_diagnostics == 1 && reported_card == "removed-card",
            "missing Card diagnostic should identify the requested Card");

    navigator.stop();
    require(navigator.snapshot().page_id.empty(), "stopped task must not expose a stale Page");
    require(navigator.start().has_value(), "new task should start again");
    require(navigator.snapshot().page_id == "root" && !navigator.snapshot().can_back,
            "new task must start at Root");

    auto invalid = PageNavigator::create(
        PageDeclaration{
            .app_id = "espocket.app.hello",
            .root_page_id = "root",
            .page_ids = {"root", "detail", "detail"},
        },
        [](std::string_view, std::string_view) { return true; }
    );
    require(!invalid && invalid.error() == NavigationError::InvalidDeclaration,
            "duplicate Page IDs must fail installation");

    auto bad_card = PageNavigator::create(
        PageDeclaration{
            .app_id = "espocket.app.hello",
            .root_page_id = "root",
            .page_ids = {"root", "detail"},
            .cards = {{"shortcut", "removed-detail"}},
        },
        [](std::string_view, std::string_view) { return true; }
    );
    require(!bad_card && bad_card.error() == NavigationError::InvalidDeclaration,
            "Card target must reference a declared Page");

    for (const auto &invalid_declaration : std::vector<PageDeclaration>{
             {.app_id = "app.invalid", .root_page_id = "", .page_ids = {"detail"}},
             {.app_id = "app.invalid", .root_page_id = "root", .page_ids = {"detail"}},
             {.app_id = "app.invalid", .root_page_id = "root", .page_ids = {"root", ""}},
             {.app_id = "app.invalid", .root_page_id = "root", .page_ids = {"root"},
              .cards = {{"duplicate", "root"}, {"duplicate", "root"}}},
         }) {
        auto invalid_install = PageNavigator::create(
            invalid_declaration,
            [](std::string_view, std::string_view) { return true; }
        );
        require(!invalid_install && invalid_install.error() == NavigationError::InvalidDeclaration,
                "missing Root, empty Page and duplicate Card identity must fail validation");
    }

    auto updating = PageNavigator::create(
        PageDeclaration{
            .app_id = "app.updating",
            .root_page_id = "root",
            .page_ids = {"root", "old-detail"},
            .cards = {{"stable-card", "old-detail"}, {"removed-card", "old-detail"}},
        },
        [](std::string_view, std::string_view) { return true; }
    );
    require(updating && updating->start() && updating->push("old-detail"),
            "update fixture should open the old declaration");
    updating->set_back_handler([](const auto &, uint64_t) { return BackDecision::Defer; });
    auto old_request = updating->request_back(10);
    require(old_request && old_request->has_value(), "old version should have a pending request");
    const PageDeclaration replacement{
        .app_id = "app.updating",
        .root_page_id = "root",
        .page_ids = {"new-detail", "root"},
        .cards = {{"stable-card", "new-detail"}},
    };
    auto in_use = updating->update_declaration(replacement);
    require(!in_use && in_use.error() == NavigationError::DeclarationInUse &&
                updating->snapshot().page_id == "old-detail" && updating->snapshot().back_pending,
            "active update must preserve the old task including pending Back");
    updating->stop();
    auto changed_identity = replacement;
    changed_identity.app_id = "another-app";
    auto identity_error = updating->update_declaration(changed_identity);
    require(!identity_error && identity_error.error() == NavigationError::IdentityMismatch,
            "update cannot change App identity");
    changed_identity = replacement;
    changed_identity.root_page_id = "new-detail";
    identity_error = updating->update_declaration(changed_identity);
    require(!identity_error && identity_error.error() == NavigationError::IdentityMismatch,
            "update cannot change stable Root identity");
    auto invalid_update = replacement;
    invalid_update.cards.front().target_page_id = "missing";
    auto invalid_update_result = updating->update_declaration(invalid_update);
    require(!invalid_update_result &&
                invalid_update_result.error() == NavigationError::InvalidDeclaration,
            "invalid new Card target must fail update validation");
    require(updating->start_from_card("removed-card") &&
                updating->snapshot().page_id == "old-detail",
            "rejected updates must leave the previous declaration usable");
    updating->stop();
    require(updating->update_declaration(replacement).has_value() &&
                updating->snapshot().app_id == "app.updating" &&
                updating->snapshot().page_id.empty(),
            "valid stopped update must keep identity without restoring a task");
    require(updating->start_from_card("stable-card") &&
                updating->snapshot().page_id == "new-detail",
            "stable Card ID should open its updated declared target");
    auto removed_page = updating->push("old-detail");
    require(!removed_page && removed_page.error() == NavigationError::UnknownPage &&
                updating->snapshot().page_id == "new-detail",
            "deleted Page must not be navigable in the new declaration");
    auto new_request = updating->request_back(20);
    require(new_request && new_request->has_value() &&
                new_request->value() != old_request->value(),
            "declaration update must not reuse a pending token");
    auto old_completion = updating->complete_back(old_request->value(), true);
    require(!old_completion && old_completion.error() == NavigationError::StaleRequest &&
                updating->snapshot().page_id == "new-detail" &&
                updating->snapshot().back_pending,
            "old version approval must not change the new task");
    updating->stop();
    int removed_card_reports = 0;
    updating->set_diagnostic_handler([&](NavigationError error, std::string_view target) {
        require(error == NavigationError::TargetUnavailable && target == "removed-card",
                "removed Card must report its stable identity");
        ++removed_card_reports;
    });
    auto removed_card = updating->start_from_card("removed-card");
    require(!removed_card && removed_card.error() == NavigationError::TargetUnavailable &&
                updating->snapshot().page_id == "root" && removed_card_reports == 1,
            "removed Card must fall back to the unchanged Root after update");

    auto failed_presentation = PageNavigator::create(
        PageDeclaration{
            .app_id = "espocket.app.hello",
            .root_page_id = "root",
            .page_ids = {"root", "detail"},
        },
        [](std::string_view, std::string_view to) { return to == "root"; }
    );
    require(failed_presentation.has_value(), "presenter failure is a runtime event");
    require(failed_presentation->start().has_value(), "Root should open before failed Detail");
    auto failed_push = failed_presentation->push("detail");
    require(!failed_push && failed_push.error() == NavigationError::PresentationFailed,
            "failed visual transition must not report success");
    require(failed_presentation->snapshot().page_id == "root",
            "failed visual transition must preserve the stack");

    auto card = PageNavigator::create(
        PageDeclaration{
            .app_id = "espocket.app.hello",
            .root_page_id = "root",
            .page_ids = {"root", "detail"},
            .cards = {{"native-card", "detail"}},
        },
        [](std::string_view, std::string_view) { return true; }
    );
    require(card.has_value(), "declared Card target should install");
    require(card->start_from_card("native-card").has_value(),
            "Card should open its target above Root");
    require(card->snapshot().page_id == "detail" && card->snapshot().can_back,
            "Card target should expose child Page Back");
    require(card->pop().has_value() && card->snapshot().page_id == "root",
            "Card target Back should return to App Root");

    auto unavailable_card_page = PageNavigator::create(
        PageDeclaration{
            .app_id = "app.card",
            .root_page_id = "root",
            .page_ids = {"root", "detail"},
            .cards = {{"detail-card", "detail"}},
        },
        [](std::string_view, std::string_view to) { return to == "root"; }
    );
    require(unavailable_card_page.has_value(), "Card target can become unavailable at runtime");
    int unavailable_reports = 0;
    unavailable_card_page->set_diagnostic_handler(
        [&](NavigationError error, std::string_view target) {
            require(error == NavigationError::TargetUnavailable && target == "detail-card",
                    "failed Card target should identify its Card");
            ++unavailable_reports;
        }
    );
    auto unavailable_open = unavailable_card_page->start_from_card("detail-card");
    require(!unavailable_open && unavailable_open.error() == NavigationError::TargetUnavailable &&
                unavailable_card_page->snapshot().page_id == "root" &&
                unavailable_reports == 1,
            "unavailable target Page must open Root and report once");

    auto back = PageNavigator::create(
        PageDeclaration{
            .app_id = "espocket.app.hello",
            .root_page_id = "root",
            .page_ids = {"root", "detail"},
        },
        [](std::string_view, std::string_view) { return true; }
    );
    require(back && back->start() && back->push("detail"), "Back fixture should open Detail");
    auto immediate = back->request_back(100);
    require(immediate && !immediate->has_value() && back->snapshot().page_id == "root",
            "default Back should pop once without a pending token");
    auto at_root = back->request_back(101);
    require(!at_root && at_root.error() == NavigationError::AtRoot,
            "Root should not accept a Back request");

    require(back->push("detail").has_value(), "Detail should reopen for deferred Back");
    back->set_back_handler([](const auto &, uint64_t) { return BackDecision::Defer; });
    auto deferred = back->request_back(200);
    require(deferred && deferred->has_value(), "deferred Back should provide a token");
    const auto token = deferred->value();
    require(back->snapshot().back_pending && !back->snapshot().can_back,
            "pending Back should disable repeated Back in the snapshot");
    auto duplicate = back->request_back(201);
    require(!duplicate && duplicate.error() == NavigationError::BackPending,
            "pending Back must reject duplicate requests");
    require(back->complete_back(token, false).has_value(), "App should be able to cancel Back");
    require(back->snapshot().page_id == "detail" && !back->snapshot().back_pending,
            "cancel should preserve Detail and clear pending state");
    auto stale = back->complete_back(token, true);
    require(!stale && stale.error() == NavigationError::StaleRequest,
            "completed token must not be reusable");

    auto deferred_again = back->request_back(300);
    require(deferred_again && deferred_again->has_value(), "second Back should get a new token");
    const auto second_token = deferred_again->value();
    require(second_token != token, "Back tokens must be unique within a task");
    require(!back->expire_back(300 + PageNavigator::BACK_TIMEOUT_MS - 1),
            "Back should remain pending until timeout");
    require(back->expire_back(300 + PageNavigator::BACK_TIMEOUT_MS) ==
                NavigationError::BackTimeout,
            "expired Back should report its timeout");
    require(back->snapshot().page_id == "detail" && !back->snapshot().back_pending,
            "timeout must preserve the current Page");
    auto late = back->complete_back(second_token, true);
    require(!late && late.error() == NavigationError::StaleRequest,
            "late approval must not navigate");

    auto pending_before_stop = back->request_back(1000);
    require(pending_before_stop && pending_before_stop->has_value(),
            "Back should be deferrable before PWR Home");
    const auto old_task_token = pending_before_stop->value();
    back->stop();
    require(back->start().has_value() && back->push("detail").has_value(),
            "new task should start cleanly");
    auto pending_new_task = back->request_back(1100);
    require(pending_new_task && pending_new_task->has_value(),
            "new task should accept a new deferred Back");
    require(!back->complete_back(old_task_token, true) &&
                back->snapshot().page_id == "detail" && back->snapshot().back_pending,
            "old task approval must not affect the new task");
    require(back->complete_back(pending_new_task->value(), true).has_value() &&
                back->snapshot().page_id == "root",
            "current task approval should pop exactly one Page");

    bool permit_return = false;
    auto failed_return = PageNavigator::create(
        PageDeclaration{
            .app_id = "app.failed-return",
            .root_page_id = "root",
            .page_ids = {"root", "detail"},
        },
        [&](std::string_view from, std::string_view to) {
            return from.empty() || to != "root" || permit_return;
        }
    );
    require(failed_return && failed_return->start() && failed_return->push("detail"),
            "failed return fixture should open Detail");
    bool return_visible = false;
    bool return_edge = false;
    failed_return->set_availability_handler([&](bool visible, bool edge) {
        return_visible = visible;
        return_edge = edge;
    });
    failed_return->set_back_handler([](const auto &, uint64_t) { return BackDecision::Defer; });
    auto return_request = failed_return->request_back(1150);
    require(return_request && return_request->has_value() && !return_visible && !return_edge,
            "deferred return should disable both framework entry points");
    auto rejected_return = failed_return->complete_back(return_request->value(), true);
    require(!rejected_return && rejected_return.error() == NavigationError::PresentationFailed &&
                failed_return->snapshot().page_id == "detail" &&
                !failed_return->snapshot().back_pending && return_visible && return_edge,
            "failed approved return must restore Back controls and preserve Detail");
    permit_return = true;
    auto retried_return = failed_return->request_back(1151);
    require(retried_return && retried_return->has_value() &&
                failed_return->complete_back(retried_return->value(), true) &&
                failed_return->snapshot().page_id == "root" && !return_visible && !return_edge,
            "a new request should return successfully after presentation recovers");

    auto missing_owned_control = PageNavigator::create(
        PageDeclaration{
            .app_id = "app.owned",
            .root_page_id = "root",
            .page_ids = {"root", "detail"},
            .back_presentation = BackPresentation::AppOwned,
        },
        [](std::string_view, std::string_view) { return true; }
    );
    require(missing_owned_control && missing_owned_control->start() &&
                missing_owned_control->push("detail"),
            "multi-Page appOwned declaration may use gestures without visible Back");
    require(!missing_owned_control->show_default_back() &&
                !missing_owned_control->edge_back_enabled(),
            "custom gestures must not receive framework Back entry points");
    require(missing_owned_control->request_back(0).has_value() &&
                missing_owned_control->snapshot().page_id == "root",
            "custom Back must use the same navigation request");

    auto owned = PageNavigator::create(
        PageDeclaration{
            .app_id = "app.owned",
            .root_page_id = "root",
            .page_ids = {"root", "detail"},
            .back_presentation = BackPresentation::AppOwned,
        },
        [](std::string_view, std::string_view) { return true; }
    );
    require(owned && owned->start() && owned->push("detail"),
            "multi-Page appOwned declaration should install");
    require(!owned->show_default_back() && !owned->edge_back_enabled() && !owned->framework_owns_back(),
            "appOwned must disable both framework Back entry points");

    auto standard = PageNavigator::create(
        PageDeclaration{
            .app_id = "app.standard",
            .root_page_id = "root",
            .page_ids = {"root", "detail"},
            .uses_standard_back_control = true,
        },
        [](std::string_view, std::string_view) { return true; }
    );
    require(standard && !standard->framework_owns_back(), "stopped tasks do not own edge gestures");
    require(standard && standard->start() && standard->push("detail"),
            "standard-control declaration should install");
    require(!standard->show_default_back() && standard->edge_back_enabled(),
            "standard Back control should suppress duplicate overlay but retain Edge Back");
    require(standard->pop() && standard->framework_owns_back() && !standard->edge_back_enabled() &&
                !standard->snapshot().can_back, "Root reserves framework edge touch without enabling Back");
    standard->stop();
    require(!standard->framework_owns_back(), "stop releases framework gesture ownership");

    bool default_visible = false;
    bool edge_enabled = false;
    back->set_availability_handler([&](bool visible, bool edge) {
        default_visible = visible;
        edge_enabled = edge;
    });
    require(!default_visible && !edge_enabled, "Root should publish no Back entry point");
    require(back->push("detail").has_value(), "Detail should reopen for availability check");
    require(default_visible && edge_enabled,
            "child Page should publish both default Back entry points");
    back->set_back_handler([](const auto &, uint64_t) { return BackDecision::Cancel; });
    auto cancelled = back->request_back(1200);
    require(!cancelled && cancelled.error() == NavigationError::BackCancelled &&
                default_visible && edge_enabled,
            "immediate cancellation should preserve child Back availability");
    back->stop();
    require(!default_visible && !edge_enabled, "stopping App should hide Back entry points");

    auto concurrent = PageNavigator::create(
        PageDeclaration{
            .app_id = "app.concurrent",
            .root_page_id = "root",
            .page_ids = {"root", "detail"},
        },
        [](std::string_view, std::string_view) { return true; }
    );
    require(concurrent && concurrent->start() && concurrent->push("detail"),
            "concurrent Back fixture should open Detail");
    std::promise<void> entered;
    std::promise<void> release;
    auto released = release.get_future();
    concurrent->set_back_handler([&](const auto &, uint64_t) {
        entered.set_value();
        released.wait();
        return BackDecision::Allow;
    });
    auto requested = std::async(std::launch::async, [&] {
        return concurrent->request_back(1300);
    });
    entered.get_future().wait();
    auto stopped = std::async(std::launch::async, [&] {
        concurrent->stop();
    });
    const auto stop_status = stopped.wait_for(std::chrono::seconds(1));
    release.set_value();
    stopped.wait();
    auto after_stop = requested.get();
    require(stop_status == std::future_status::ready,
            "PWR Home must not wait for an App Back callback");
    require(!after_stop && after_stop.error() == NavigationError::StaleRequest &&
                concurrent->snapshot().page_id.empty(),
            "an App Back answer after stop must not restore a stale Page");

    static_assert(!std::is_copy_constructible_v<PageNavigator> && !std::is_copy_assignable_v<PageNavigator>);
    static_assert(std::is_move_constructible_v<PageNavigator> && std::is_move_assignable_v<PageNavigator>);

    // Receipts identify a particular Owner request, including same-type entries.
    auto make_receipted = [] {
        auto value = PageNavigator::create(
            PageDeclaration{"receipt.app", "root", {"root", "detail"}},
            [](auto, auto) { return true; });
        require(value && value->start() && value->push("detail") && value->push("detail"),
                "receipt fixture must start two instances of the same Page type");
        return std::move(*value);
    };
    auto receipted = make_receipted();
    const auto entry = receipted.snapshot().entry_id;
    auto done = receipted.request_back_with_receipt(2000, entry);
    require(done && (*done)->outcome() && (*done)->outcome()->has_value() &&
                receipted.snapshot().page_id == "detail" && receipted.snapshot().entry_id != entry,
            "matching same-type pop must produce its own terminal success");
    require(receipted.push("detail") && (*done)->outcome()->has_value(),
            "later unrelated navigation cannot rewrite a completed receipt");
    auto wrong_entry = receipted.request_back_with_receipt(2001, entry);
    require(!wrong_entry && wrong_entry.error() == NavigationError::StaleRequest,
            "same Page type does not make a replaced entry the original target");

    uint64_t receipt_token = 0;
    receipted.set_back_handler([&](auto, uint64_t token) { receipt_token = token; return BackDecision::Defer; });
    auto waiting = receipted.request_back_with_receipt(2100, receipted.snapshot().entry_id);
    require(waiting && !(*waiting)->outcome(), "deferred receipt must remain pending");
    auto overlapping = receipted.request_back_with_receipt(2101, receipted.snapshot().entry_id);
    require(!overlapping && overlapping.error() == NavigationError::BackPending,
            "a pending receipt does not admit another request");
    require(!receipted.complete_back(receipt_token + 1, true) && !(*waiting)->outcome(),
            "another token cannot complete this receipt");
    require(receipted.complete_back(receipt_token, true) && (*waiting)->outcome()->has_value(),
            "only the matching deferred completion certifies the actual pop");
    require(!receipted.complete_back(receipt_token, true) && (*waiting)->outcome()->has_value(),
            "duplicate completion cannot repeat or replace terminal success");

    require(receipted.push("detail").has_value(), "reopen for deferred cancellation");
    auto cancelled_receipt = receipted.request_back_with_receipt(2200, receipted.snapshot().entry_id);
    require(cancelled_receipt && receipted.complete_back(receipt_token, false) &&
                (*cancelled_receipt)->outcome()->error() == NavigationError::BackCancelled,
            "deferred refusal is a terminal cancellation, preserving old complete_back(false) success");
    auto timed_receipt = receipted.request_back_with_receipt(2300, receipted.snapshot().entry_id);
    const auto timed_token = receipt_token;
    require(timed_receipt && receipted.expire_back(2300 + PageNavigator::BACK_TIMEOUT_MS) == NavigationError::BackTimeout &&
                (*timed_receipt)->outcome()->error() == NavigationError::BackTimeout &&
                !receipted.complete_back(timed_token, true),
            "timeout stays terminal when its token completes late");
    auto reset_receipt = receipted.request_back_with_receipt(2400, receipted.snapshot().entry_id);
    require(reset_receipt && receipted.reset_to_root() &&
                (*reset_receipt)->outcome()->error() == NavigationError::StaleRequest,
            "unrelated reset cancels the pending cause instead of certifying Back");

    for (int mutation = 0; mutation < 4; ++mutation) {
        auto reentrant = make_receipted();
        reentrant.set_back_handler([&](auto, uint64_t token) {
            if (mutation == 0) require(reentrant.complete_back(token, true).has_value(), "inline matching completion");
            if (mutation == 1) require(reentrant.push("detail").has_value(), "inline unrelated push");
            if (mutation == 2) require(reentrant.pop().has_value(), "inline unrelated pop");
            if (mutation == 3) require(reentrant.reset_to_root().has_value(), "inline unrelated reset");
            return BackDecision::Defer;
        });
        auto receipt = reentrant.request_back_with_receipt(2500, reentrant.snapshot().entry_id);
        require(receipt && (*receipt)->outcome(), "inline changes must leave a terminal receipt");
        require(mutation == 0 ? (*receipt)->outcome()->has_value() :
                    (!(*receipt)->outcome()->has_value() && (*receipt)->outcome()->error() == NavigationError::StaleRequest),
                "only matching inline complete_back may record success after the handler releases the Owner lock");
    }

    std::shared_ptr<const espocket::BackReceipt> abandoned;
    {
        auto temporary = make_receipted();
        temporary.set_back_handler([](auto, auto) { return BackDecision::Defer; });
        auto receipt = temporary.request_back_with_receipt(2600, temporary.snapshot().entry_id);
        require(receipt.has_value(), "temporary Owner should admit deferred request");
        abandoned = *receipt;
    }
    require(abandoned->outcome() && abandoned->outcome()->error() == NavigationError::StaleRequest,
            "a destroyed Owner cannot leave a retained receipt pending forever");

    auto stopped_owner = make_receipted();
    stopped_owner.set_back_handler([](auto, auto) { return BackDecision::Defer; });
    auto stopped_receipt = stopped_owner.request_back_with_receipt(2650, stopped_owner.snapshot().entry_id);
    stopped_owner.stop();
    require(stopped_receipt && (*stopped_receipt)->outcome()->error() == NavigationError::StaleRequest,
            "stop must end the pending receipt without certifying Back");

    auto replaced_owner = make_receipted();
    replaced_owner.set_back_handler([](auto, auto) { return BackDecision::Defer; });
    auto replaced_receipt = replaced_owner.request_back_with_receipt(2660, replaced_owner.snapshot().entry_id);
    replaced_owner = make_receipted();
    require(replaced_receipt && (*replaced_receipt)->outcome()->error() == NavigationError::StaleRequest,
            "replacing an Owner must invalidate its old pending lifetime");

    std::weak_ptr<const espocket::BackReceipt> released_receipt;
    {
        auto receipt = replaced_owner.request_back_with_receipt(2670, replaced_owner.snapshot().entry_id);
        require(receipt && (*receipt)->outcome()->has_value(), "retention fixture must complete");
        released_receipt = *receipt;
    }
    require(released_receipt.expired(), "completed receipts must not accumulate in Owner history");
    replaced_owner.set_back_handler([](auto, auto) { return BackDecision::Defer; });
    {
        auto receipt = replaced_owner.request_back_with_receipt(2680, replaced_owner.snapshot().entry_id);
        require(receipt.has_value(), "pending retention fixture must admit");
        released_receipt = *receipt;
    }
    require(!released_receipt.expired(), "only the current pending request is retained by Owner");
    replaced_owner.stop();
    require(released_receipt.expired(), "ending pending navigation must release Owner receipt retention");

    bool allow_pop = true;
    auto refused_presenter = PageNavigator::create(
        PageDeclaration{"receipt.failure", "root", {"root", "detail"}},
        [&](auto from, auto to) { return from.empty() || to == "detail" || allow_pop; });
    require(refused_presenter && refused_presenter->start() && refused_presenter->push("detail"), "presentation receipt fixture");
    allow_pop = false;
    auto failed_receipt = refused_presenter->request_back_with_receipt(2700, refused_presenter->snapshot().entry_id);
    require(failed_receipt && (*failed_receipt)->outcome()->error() == NavigationError::PresentationFailed &&
                refused_presenter->snapshot().page_id == "detail", "immediate failed pop must retain Owner failure");
    refused_presenter->set_back_handler([](auto, auto) { return BackDecision::Cancel; });
    auto immediate_cancel = refused_presenter->request_back_with_receipt(2800, refused_presenter->snapshot().entry_id);
    require(immediate_cancel && (*immediate_cancel)->outcome()->error() == NavigationError::BackCancelled,
            "immediate App refusal must retain cancellation");

}
