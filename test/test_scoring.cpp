// PC test for receiver/scoring.h. Run from the project folder:
//   uv run --no-project --with ziglang python -m ziglang c++ test/test_scoring.cpp -o test_scoring.exe
//   ./test_scoring.exe
#include "../receiver/scoring.h"
#include <stdio.h>
#include <string>

static const uint32_t NEVER = 0xFFFFFFFF;
static int failures = 0;

// Runs the scorer every 1 ms from `start` and lists what it reports, as "ms:result".
static std::string play(uint32_t start, uint32_t l1, uint32_t r1,
                        uint32_t l2 = NEVER, uint32_t r2 = NEVER) {
  Scorer s;
  std::string out;
  for (uint32_t ms = 0; ms < 6000; ms++) {
    uint32_t now = start + ms;
    Result r = s.update(now, ms == l1 || ms == l2, now, ms == r1 || ms == r2, now);
    if (r != NO_HIT) {
      const char *name = r == LEFT_HIT ? "L" : r == RIGHT_HIT ? "R" : "BOTH";
      out += std::to_string(ms) + ":" + name + " ";
    }
  }
  return out;
}

static void check(const char *what, const std::string &got, const std::string &want) {
  bool ok = got == want;
  if (!ok) failures++;
  printf("%s  %s  got [%s] want [%s]\n", ok ? "ok  " : "FAIL", what, got.c_str(), want.c_str());
}

int main() {
  check("single left lights at once", play(1000, 100, NEVER), "100:L ");
  check("single right lights at once", play(1000, NEVER, 100), "100:R ");
  check("same moment", play(1000, 100, 100), "100:BOTH ");
  check("second hit after 169 ms", play(1000, 100, 269), "100:L 269:BOTH ");
  check("second hit after 170 ms", play(1000, 100, 270), "100:L 270:BOTH ");
  check("second hit after 171 ms is too late", play(1000, 100, 271), "100:L ");
  check("right first, left second", play(1000, 250, 100), "100:R 250:BOTH ");
  check("same fencer twice is one hit", play(1000, 100, NEVER, 150), "100:L ");
  check("third hit after a double is ignored", play(1000, 100, 200, 260), "100:L 200:BOTH ");
  check("blocked just before re-arm", play(1000, 100, NEVER, 2269), "100:L ");
  check("counts again after re-arm", play(1000, 100, NEVER, NEVER, 2270), "100:L 2270:R ");
  check("clock overflow inside the window", play(0xFFFFFFFF - 150, 100, 200), "100:L 200:BOTH ");

  // The radio callback can run between reading the two flags, so the second
  // report may carry a slightly earlier time than the first.
  Scorer s;
  s.update(1000, false, 0, true, 1001);
  Result r = s.update(1002, true, 1000, false, 0);
  check("reports arriving out of order", r == BOTH_HIT ? "BOTH" : "other", "BOTH");

  // Both flags read together after a stall, but too far apart: first one wins.
  Scorer late;
  r = late.update(2000, true, 1700, true, 1500);
  check("stalled loop, 200 ms apart", r == RIGHT_HIT ? "R" : "other", "R");

  printf("%s\n", failures ? "FAILED" : "all passed");
  return failures ? 1 : 0;
}
