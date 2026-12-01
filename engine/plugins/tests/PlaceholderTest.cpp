#include <gtest/gtest.h>

#include "plugins/Placeholder.hpp"

namespace eng::plugins {
namespace {

TEST(Placeholder, NamesItsFolder) { EXPECT_EQ(placeholder(), "plugins"); }

}  // namespace
}  // namespace eng::plugins
