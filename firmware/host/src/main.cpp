#include "host_platform.hpp"

#include <cstdlib>
#include <filesystem>
#include <iostream>
#include <regex>
#include <stdexcept>

namespace {
std::string request_id(std::string_view line)
{
    const std::regex pattern("\\\"request_id\\\"\\s*:\\s*([0-9]+)");
    std::cmatch match;
    const std::string text(line);
    return std::regex_search(text.c_str(), match, pattern) ? match[1].str() : "0";
}
}

int main(int argc, char **argv)
{
    try {
        const auto root = argc > 1 ? std::filesystem::path(argv[1]) : std::filesystem::path("host-evidence");
        espocket::host::Platform platform(root);
        std::string line;
        while (!platform.stopped() && std::getline(std::cin, line)) {
            const auto reply = platform.dispatch(line);
            std::cout << "{\"version\":1,\"request_id\":" << request_id(line) << ",\"ok\":"
                      << (reply.ok ? "true" : "false");
            if (reply.ok) {
                if (reply.body.size() > 2) std::cout << ',' << reply.body.substr(1, reply.body.size() - 2);
            }
            else std::cout << ",\"error_code\":\"" << reply.error << '"';
            std::cout << "}\n" << std::flush;
        }
        return platform.stopped() && !platform.failed() ? 0 : 1;
    } catch (const std::exception &error) {
        std::cerr << "espocket_sim: " << error.what() << '\n';
        return 2;
    }
}
