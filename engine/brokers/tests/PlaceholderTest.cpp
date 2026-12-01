#include <gtest/gtest.h>

#include "brokers/Placeholder.hpp"

namespace eng::brokers {
namespace {

TEST(Placeholder, NamesItsFolder) { EXPECT_EQ(placeholder(), "brokers"); }

}  // namespace
}  // namespace eng::brokers
