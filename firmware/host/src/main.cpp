#include "host_platform.hpp"

#include <filesystem>
#include <iostream>
#include <stdexcept>

int main(int argc, char **argv)
{
    try {
        const auto root = argc > 1 ? std::filesystem::path(argv[1]) : std::filesystem::path("host-evidence");
        espocket::host::Platform platform(root);
        std::string line;
        while (!platform.stopped() && std::getline(std::cin, line)) {
            const auto reply = platform.dispatch(line);
            std::cout << "{\"version\":1,\"request_id\":" << reply.request_id
                      << ",\"ok\":" << (reply.ok ? "true" : "false")
                      << ",\"operation\":\"" << reply.operation << '"';
            if (reply.ok) {
                if (reply.body.size() > 2) std::cout << ',' << reply.body.substr(1, reply.body.size() - 2);
            } else {
                std::cout << ",\"error_code\":\"" << reply.error << '"';
            }
            std::cout << "}\n" << std::flush;
        }
        return platform.stopped() && !platform.failed() ? 0 : 1;
    } catch (const std::exception &error) {
        std::cerr << "espocket_sim: " << error.what() << '\n';
        return 2;
    }
}
