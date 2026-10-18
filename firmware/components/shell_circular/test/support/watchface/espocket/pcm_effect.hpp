#pragma once
#include <span>
#include <string>
#include <cstdint>
namespace espocket {
class PcmEffect {
public:
    explicit PcmEffect(std::string) {}
    bool play(std::span<const int16_t>) { return false; }
    void poll() {}
    void close() {}
};
}
