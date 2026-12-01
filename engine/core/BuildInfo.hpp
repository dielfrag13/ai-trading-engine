#pragma once

#include <string>
#include <string_view>

namespace eng::core {

// Which code this binary was built from (engine/plugins/specs/0001, "Build identity").
struct BuildInfo {
    // The full git commit hash, or "unknown" when the build couldn't tell.
    std::string_view commit;
    // Whether tracked files had uncommitted changes. Untracked files don't count.
    bool modified;
};

// Recorded at build time by cmake/BuildInfo.cmake.
[[nodiscard]] BuildInfo build_info();

// The commit as a report shows it, e.g. "a1b2c3d... (modified)".
[[nodiscard]] std::string describe(const BuildInfo& info);

}  // namespace eng::core
