#include <gtest/gtest.h>

#include "adapters/Placeholder.hpp"

namespace eng::adapters {
namespace {

TEST(Placeholder, NamesItsFolder) { EXPECT_EQ(placeholder(), "adapters"); }

}  // namespace
}  // namespace eng::adapters
