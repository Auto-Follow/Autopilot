#include "InsanHareket.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>

#include <gz/common/Console.hh>
#include <gz/plugin/Register.hh>
#include <gz/sim/components/Actor.hh>
#include <gz/sim/components/Model.hh>
#include <gz/sim/components/Name.hh>
#include <gz/sim/components/Pose.hh>

using namespace tez;
using namespace gz::sim;

namespace
{
// How a person moves. [m/s], [m/s^2], [m]
const double kMaxSpeed = 6.0;      // a faster command is cut to this (a fast run)
const double kRunSpeed = 2.0;      // above this the person runs, below it walks
const double kRunBand = 0.1;       // walk -> run above kRunSpeed + this, run -> walk below kRunSpeed - this (no flicker)
const double kWalkAccel = 2.0;     // speeding up and slowing down while walking
const double kRunAccel = 2.5;      // ... while running
const double kWalkLateral = 1.5;   // sideways acceleration in a turn while walking: turn rate <= this / speed
const double kRunLateral = 3.0;    // ... while running
const double kStandTurnGain = 2.0; // a person turning on the spot turns this many times faster than commanded
const double kMinLegSpeed = 0.6;   // the legs step at least as if walking this fast (turning on the spot, last step)
const double kStopSpeed = 1e-3;    // slower than this is standing

// The animation files of the person (tez/sim/models/insan/meshes), measured from the files. Each cycle is two
// steps and begins where the feet pass each other; so do its two halves.
const double kWalkHipSpeed = 0.2194; // [m/s] hip travel of walk_tez.dae when it plays at its own pace
const double kRunHipSpeed = 0.5330;  // [m/s] ... of run_tez.dae
const double kWalkCycle = 5.792;     // [s] one cycle of walk_tez.dae at its own pace
const double kRunCycle = 7.875;      // [s] ... of run_tez.dae

std::chrono::steady_clock::duration Duration(double seconds)
{
	return std::chrono::duration_cast<std::chrono::steady_clock::duration>(std::chrono::duration<double>(seconds));
}
} // namespace

GZ_ADD_PLUGIN(
	InsanHareket,
	System,
	InsanHareket::ISystemConfigure,
	InsanHareket::ISystemPreUpdate
)

void InsanHareket::Configure(const Entity &_entity,
			     const std::shared_ptr<const sdf::Element> &_sdf,
			     EntityComponentManager &_ecm,
			     EventManager &)
{
	_actor = _entity;

	if (_sdf->HasElement("follow_model")) {
		_follow_model_name = _sdf->Get<std::string>("follow_model");
	}

	// Commands come on /model/<name of the actor>/cmd_vel unless the world file gives another <topic>.
	std::string topic = "/model/" + _ecm.ComponentData<components::Name>(_actor).value_or("insan") + "/cmd_vel";

	if (_sdf->HasElement("topic")) {
		topic = _sdf->Get<std::string>("topic");
	}

	_node.Subscribe(topic, &InsanHareket::OnCommand, this);
	gzmsg << "InsanHareket: listening for commands on [" << topic << "]" << std::endl;

	// Start where the world file puts the actor (<pose>). From now on the plugin gives the whole pose as the
	// "trajectory pose", which Gazebo applies on top of the actor's own pose: so the actor's own pose becomes zero.
	_pose = _ecm.ComponentData<components::Pose>(_actor).value_or(gz::math::Pose3d::Zero);
	_ecm.SetComponentData<components::Pose>(_actor, gz::math::Pose3d::Zero);
	_ecm.CreateComponent(_actor, components::TrajectoryPose(_pose));

	// Play the animation the world file calls "stand", at the time this plugin gives.
	_ecm.CreateComponent(_actor, components::AnimationName(_animation));
	_ecm.CreateComponent(_actor, components::AnimationTime(Duration(_anim_time)));

	// Tell the Gazebo window about the changes (without this it keeps drawing the old state).
	_ecm.SetChanged(_actor, components::Pose::typeId, ComponentState::OneTimeChange);
	_ecm.SetChanged(_actor, components::TrajectoryPose::typeId, ComponentState::OneTimeChange);
	_ecm.SetChanged(_actor, components::AnimationName::typeId, ComponentState::OneTimeChange);
	_ecm.SetChanged(_actor, components::AnimationTime::typeId, ComponentState::OneTimeChange);
}

void InsanHareket::OnCommand(const gz::msgs::Twist &_msg)
{
	std::lock_guard<std::mutex> lock(_command_mutex);
	_command_speed = std::max(0.0, _msg.linear().x()); // no walking backwards
	_command_turn_rate = _msg.angular().z();
}

void InsanHareket::PreUpdate(const UpdateInfo &_info, EntityComponentManager &_ecm)
{
	if (_info.paused) {
		return;
	}

	double speed;
	double turn_rate;
	{
		std::lock_guard<std::mutex> lock(_command_mutex);
		speed = _command_speed;
		turn_rate = _command_turn_rate;
	}

	const double dt = std::chrono::duration<double>(_info.dt).count();
	const bool standing = _animation == "stand";
	const bool running = _animation == "run";
	const double accel = running ? kRunAccel : kWalkAccel;
	const double hip_speed = running ? kRunHipSpeed : kWalkHipSpeed;
	const double half_cycle = (running ? kRunCycle : kWalkCycle) / 2; // [s] one step of the animation
	const double step = half_cycle * hip_speed;                       // [m] ... and how far it carries the person

	// 1. What is wanted. A person asked to turn without going forward steps on the spot, turning faster than a
	//    walking person. A moving person with no command at all is stopping.
	speed = std::min(speed, kMaxSpeed);
	const bool turning_on_spot = speed < kStopSpeed && turn_rate != 0.0;
	const bool stopping = speed < kStopSpeed && !turning_on_spot && !standing;

	if (turning_on_spot) {
		turn_rate *= kStandTurnGain;
	}

	// 2. Speed up or slow down towards the wanted speed. A stopping person finishes the step: they brake so that
	//    they come to rest where the feet pass each other (one step later if this one is too short to brake in).
	if (stopping) {
		double room = (1.0 - std::fmod(_anim_time, half_cycle) / half_cycle) * step;

		if (_speed * _speed / (2 * accel) > room + 0.05) {
			room += step;
		}

		speed = std::min(_speed, std::sqrt(2 * accel * room));
	}

	_speed += std::clamp(speed - _speed, -accel * dt, accel * dt);

	// 3. The faster the person moves, the less sharply they can turn.
	if (_speed > kStopSpeed) {
		const double max_turn_rate = (running ? kRunLateral : kWalkLateral) / _speed;
		turn_rate = std::clamp(turn_rate, -max_turn_rate, max_turn_rate);
	}

	// 4. Turn, then move forward the way the person faces (yaw 0 = east, growing to the left).
	const double yaw = _pose.Rot().Yaw() + turn_rate * dt;
	const double distance = _speed * dt;
	_pose.Rot() = gz::math::Quaterniond(0, 0, yaw);
	_pose.Pos().X() += distance * std::cos(yaw);
	_pose.Pos().Y() += distance * std::sin(yaw);

	// 5. Play the animation. Moving, the legs go with the distance covered, so the foot on the ground does not
	//    slide; standing, the animation plays with time. feet_passing: this step went through the point of the
	//    animation where the feet pass each other.
	bool feet_passing = false;
	int steps_done = 0;

	if (standing) {
		_anim_time += dt;

	} else {
		const double before = _anim_time;
		_anim_time += std::max(_speed, kMinLegSpeed) * dt / hip_speed;
		steps_done = static_cast<int>(std::floor(_anim_time / half_cycle));
		feet_passing = steps_done != static_cast<int>(std::floor(before / half_cycle));
	}

	// 6. Standing, walking or running? Standing changes at once. Anything else changes only where the feet pass
	//    each other, which looks alike in all three animations (Gazebo cannot blend one animation into another).
	std::string animation;

	if (stopping) {
		animation = "stand";

	} else if (speed < kStopSpeed && !turning_on_spot) {
		animation = "stand";

	} else if (running) {
		animation = _speed < kRunSpeed - kRunBand ? "walk" : "run";

	} else {
		animation = _speed > kRunSpeed + kRunBand ? "run" : "walk";
	}

	if (animation != _animation && (standing || feet_passing)) {
		if (animation == "stand") {
			_speed = 0.0;
			_anim_time = 0.0;

		} else if (standing) {
			_anim_time = 0.0;

		} else {
			// walk <-> run: go on with the same foot
			_anim_time = (steps_done % 2) * (animation == "run" ? kRunCycle : kWalkCycle) / 2;
		}

		_animation = animation;
		*_ecm.Component<components::AnimationName>(_actor) = components::AnimationName(_animation);
		_ecm.SetChanged(_actor, components::AnimationName::typeId, ComponentState::OneTimeChange);
		gzmsg << "InsanHareket: " << _animation << std::endl;
	}

	*_ecm.Component<components::TrajectoryPose>(_actor) = components::TrajectoryPose(_pose);
	*_ecm.Component<components::AnimationTime>(_actor) = components::AnimationTime(Duration(_anim_time));
	_ecm.SetChanged(_actor, components::TrajectoryPose::typeId, ComponentState::OneTimeChange);
	_ecm.SetChanged(_actor, components::AnimationTime::typeId, ComponentState::OneTimeChange);

	// Carry the follow model along. It is looked up here and not in Configure: the world may create it after the actor.
	if (_follow_model == kNullEntity && !_follow_model_name.empty()) {
		_follow_model = _ecm.EntityByComponents(components::Name(_follow_model_name), components::Model());
	}

	if (_follow_model != kNullEntity) {
		_ecm.SetComponentData<components::Pose>(_follow_model, _pose);
		_ecm.SetChanged(_follow_model, components::Pose::typeId, ComponentState::OneTimeChange);
	}
}
