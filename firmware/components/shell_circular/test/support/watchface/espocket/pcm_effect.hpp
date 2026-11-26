#pragma once
#include <span>
#include <string>
#include <utility>
namespace espocket {
class PcmEffect {
public:
    explicit PcmEffect(std::string) {}
    bool play(std::span<const int16_t>) { return true; }
    void poll() {}
    void close() { ++closes; }
    inline static int closes = 0;
};
}
