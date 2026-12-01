#include <gtest/gtest.h>

#include "sessions/Placeholder.hpp"

namespace eng::sessions {
namespace {

TEST(Placeholder, NamesItsFolder) { EXPECT_EQ(placeholder(), "sessions"); }

}  // namespace
}  // namespace eng::sessions
