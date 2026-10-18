#pragma once

#include <algorithm>
#include <array>
#include <cstddef>

namespace espocket {

inline constexpr size_t LAUNCHER_FIXED_COUNT = 4;
inline constexpr size_t LAUNCHER_GROUP_SIZE = 6;

struct LauncherSlot { int x; int y; };

// Three columns, two rows. Keep partially filled groups in these same slots.
inline constexpr std::array<LauncherSlot, LAUNCHER_GROUP_SIZE> LAUNCHER_SLOTS{{
    {65, 150}, {179, 150}, {293, 150}, {65, 280}, {179, 280}, {293, 280},
}};

struct LauncherPage {
    size_t index;
    size_t count;
    size_t begin;
    size_t end;
};

inline LauncherPage launcher_page(size_t dynamic_count, size_t requested)
{
    const auto rows = dynamic_count + LAUNCHER_FIXED_COUNT;
    const auto pages = (rows + LAUNCHER_GROUP_SIZE - 1) / LAUNCHER_GROUP_SIZE;
    const auto index = std::min(requested, pages - 1);
    return {index, pages, index * LAUNCHER_GROUP_SIZE, std::min(rows, (index + 1) * LAUNCHER_GROUP_SIZE)};
}

}
