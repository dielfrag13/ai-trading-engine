#include <gtest/gtest.h>

#include "strategies/Placeholder.hpp"

namespace eng::strategies {
namespace {

TEST(Placeholder, NamesItsFolder) { EXPECT_EQ(placeholder(), "strategies"); }

}  // namespace
}  // namespace eng::strategies
