#include <gtest/gtest.h>

#include "server/Placeholder.hpp"

namespace eng::server {
namespace {

TEST(Placeholder, NamesItsFolder) { EXPECT_EQ(placeholder(), "server"); }

}  // namespace
}  // namespace eng::server
