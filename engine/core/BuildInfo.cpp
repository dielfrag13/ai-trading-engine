#include "core/BuildInfo.hpp"

namespace eng::core {

std::string describe(const BuildInfo& info) {
    std::string text{info.commit};
    if (info.modified) {
        text += " (modified)";
    }
    return text;
}

}  // namespace eng::core
