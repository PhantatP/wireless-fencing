// Sabre timing rules. No Arduino code here, so it can be tested on a PC
// (see test/test_scoring.cpp).
#pragma once
#include <stdint.h>

#define TOUCH_WINDOW_MS 170  // sabre: a second hit counts only within 170 ms
#define REARM_MS 2000        // ms after the window before a new hit can count

enum Result { NO_HIT, LEFT_HIT, RIGHT_HIT, BOTH_HIT };

class Scorer {
public:
  // Call often. left/right = that fencer has just MADE a hit, at time tLeft/tRight.
  // Returns the first hit at once, then BOTH_HIT if the other fencer hits in time.
  Result update(uint32_t now, bool left, uint32_t tLeft, bool right, uint32_t tRight) {
    if (first != NO_HIT &&
        (int32_t)(now - firstTime) >= TOUCH_WINDOW_MS + REARM_MS) {
      first = NO_HIT;
    }

    if (first == NO_HIT) {
      if (!left && !right) return NO_HIT;
      bool leftFirst = left && (!right || (int32_t)(tLeft - tRight) <= 0);
      first = leftFirst ? LEFT_HIT : RIGHT_HIT;
      firstTime = leftFirst ? tLeft : tRight;
      if (left && right && inWindow(leftFirst ? tRight : tLeft)) first = BOTH_HIT;
      return first;
    }

    if ((first == LEFT_HIT && right && inWindow(tRight)) ||
        (first == RIGHT_HIT && left && inWindow(tLeft))) {
      first = BOTH_HIT;
      return BOTH_HIT;
    }
    return NO_HIT;
  }

private:
  Result first = NO_HIT;  // result so far in this phrase, NO_HIT = armed
  uint32_t firstTime = 0;

  bool inWindow(uint32_t t) const {
    int32_t d = (int32_t)(t - firstTime);
    return d >= -TOUCH_WINDOW_MS && d <= TOUCH_WINDOW_MS;
  }
};
