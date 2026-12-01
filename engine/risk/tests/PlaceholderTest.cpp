#include <gtest/gtest.h>

#include "risk/Placeholder.hpp"

namespace eng::risk {
namespace {

TEST(Placeholder, NamesItsFolder) { EXPECT_EQ(placeholder(), "risk"); }

}  // namespace
}  // namespace eng::risk
