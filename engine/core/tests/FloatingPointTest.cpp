#include <gtest/gtest.h>

// No build may use fast-math or floating-point contraction, so GCC and Clang compute the
// same double results (engine/core/specs/0002). This file is built with the same flags as
// the engine, so it checks them.
#ifdef __FAST_MATH__
#error "fast-math is on, but no engine build may use it"
#endif

namespace {

TEST(FloatingPoint, NoContraction) {
    // x * y is 1 - 2^-54, which rounds to exactly 1.0, so x * y - 1.0 is 0. A fused
    // multiply-add skips that rounding and gives -2^-54. Contraction can only happen on a
    // target with FMA instructions, e.g. one built with -march=native.
    volatile double x = 1.0 + 0x1p-27;
    volatile double y = 1.0 - 0x1p-27;
    const double product = x * y - 1.0;
    EXPECT_EQ(product, 0.0);
}

}  // namespace
