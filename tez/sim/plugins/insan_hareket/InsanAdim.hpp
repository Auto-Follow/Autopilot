#pragma once

// How fast the legs of the person step. Plain C++ without Gazebo, so that tez/sim/testler/test_insan_adimi.py can
// build and try it on its own.

#include <algorithm>
#include <cmath>

namespace auto_follow
{
// [m/s] the legs step at least as if walking this fast where they cannot go with the way covered: turning on the
// spot, the last step of a stop, and a slow person turning sharply
constexpr double kMinLegSpeed = 0.6;
// [rad/s] turning this fast or faster, a moving person steps at least at kMinLegSpeed; turning slower, at as much less
// (keeping to a route or a direction turns a little all the time: those steps stay those of the walk)
constexpr double kStepTurnRate = 1.0;

// [m/s] the speed the legs step at: the walk or run animation plays at this over its hip speed. _speed [m/s] is how
// fast the person moves, _turn_rate [rad/s] how fast they turn; turning on the spot: not moving forward, but asked to
// turn; stopping: no longer asked to move, finishing the step.
//
// Moving, the legs go with the way covered, so that the foot on the ground stays where it is, however slowly the
// person walks (the interface offers 0.3 m/s; there a step takes 2.1 s) and also while they set off from standing.
// Stepping faster than that would slide the foot back over the ground: as fast as the legs outrun the person (at
// 0.3 m/s with the legs at 0.6 m/s, 0.3 m/s; measured in Follow: Deneme/ayak_0712). Only where the person does not
// move forward, or hardly, the legs step at least at kMinLegSpeed: turning on the spot (the feet step round), the
// last step of a stop (braking to the point where the feet pass each other, which the legs reach soon) and a slow
// person turning sharply.
inline double LegSpeed(double _speed, double _turn_rate, bool _turning_on_spot, bool _stopping)
{
	if (_turning_on_spot || _stopping) {
		return std::max(_speed, kMinLegSpeed);
	}

	const double turning = std::min(std::abs(_turn_rate) / kStepTurnRate, 1.0);
	return std::max(_speed, kMinLegSpeed * turning);
}
} // namespace auto_follow
