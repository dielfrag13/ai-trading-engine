#include <iostream>
#include <string_view>

#include "core/BuildInfo.hpp"

namespace {

constexpr std::string_view usage = "usage: ai-trading-engine [--version | --help]\n"
                                   "\n"
                                   "  --version  print the git commit this binary was built from\n"
                                   "  --help     print this message\n";

} // namespace

int main(int argc, char* argv[]) {
    if (argc == 1) {
        std::cout << usage;
        return 0;
    }
    if (argc == 2) {
        const std::string_view arg = argv[1];
        if (arg == "--version") {
            std::cout << "ai-trading-engine " << eng::core::describe(eng::core::build_info())
                      << '\n';
            return 0;
        }
        if (arg == "--help") {
            std::cout << usage;
            return 0;
        }
    }
    std::cerr << usage;
    return 2;
}
