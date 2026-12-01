#include <gmock/gmock.h>
#include <gtest/gtest.h>

#include <string>

#include "core/BuildInfo.hpp"

namespace eng::core {
namespace {

TEST(BuildInfo, DescribeShowsTheCommit) {
    EXPECT_EQ(describe({.commit = "a1b2c3d", .modified = false}), "a1b2c3d");
}

TEST(BuildInfo, DescribeMarksAModifiedTree) {
    EXPECT_EQ(describe({.commit = "a1b2c3d", .modified = true}), "a1b2c3d (modified)");
}

TEST(BuildInfo, RecordsAFullCommitOrUnknown) {
    EXPECT_THAT(std::string{build_info().commit}, testing::MatchesRegex("[0-9a-f]{40}|unknown"));
}

}  // namespace
}  // namespace eng::core
