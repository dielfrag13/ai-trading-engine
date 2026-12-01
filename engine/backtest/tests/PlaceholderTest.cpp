#include <gtest/gtest.h>

#include "backtest/Placeholder.hpp"

namespace eng::backtest {
namespace {

TEST(Placeholder, NamesItsFolder) { EXPECT_EQ(placeholder(), "backtest"); }

}  // namespace
}  // namespace eng::backtest
