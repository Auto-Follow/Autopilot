#pragma once

// How fast the legs of the person step. Plain C++ without Gazebo, so that tez/sim/testler/test_insan_adimi.py can
// build and try it on its own.

#include <algorithm>

namespace tez
{
// [m/s] the legs step at least as if walking this fast (turning on the spot, last step)
constexpr double kMinLegSpeed = 0.6;

// [m/s] the speed the legs step at: the walk or run animation plays at this over its hip speed. _speed [m/s] is how
// fast the person moves, _turn_rate [rad/s] how fast they turn; turning on the spot: not moving forward, but asked to
// turn; stopping: no longer asked to move, finishing the step.
inline double LegSpeed(double _speed, double _turn_rate, bool _turning_on_spot, bool _stopping)
{
	(void)_turn_rate;
	(void)_turning_on_spot;
	(void)_stopping;
	return std::max(_speed, kMinLegSpeed);
}
} // namespace tez
