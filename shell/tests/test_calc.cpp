// Checks for the Spotlight calculator. Run: build/test-calc
#include "calc.hpp"
#include <cmath>
#include <cstdio>

int main() {
    int fails = 0;
    auto ok = [&](const char *in, double want) {
        auto v = zuno::calculate(QString::fromUtf8(in));
        if (!v || std::abs(*v - want) > 1e-9) { std::printf("FAIL %s\n", in); ++fails; }
    };
    auto none = [&](const char *in) {
        if (zuno::calculate(QString::fromUtf8(in))) { std::printf("FAIL (should not compute) %s\n", in); ++fails; }
    };
    ok("2+2", 4); ok("2 + 3 * 4", 14); ok("(2+3)*4", 20); ok("2^10", 1024); ok("2^3^2", 512);
    ok("-3+5", 2); ok("10/4", 2.5); ok("7%3", 1); ok("1,000*3", 3000); ok("6×7", 42); ok("9÷3", 3);
    ok("1.5*2", 3); ok("-(2+3)", -5);
    none("firefox"); none("42"); none("-5"); none("1/0"); none("2+"); none("(2+3"); none("2 3"); none("");
    none("rm -rf /"); none("1e999*1");
    std::printf(fails ? "%d failed\n" : "all passed\n", fails);
    return fails != 0;
}
