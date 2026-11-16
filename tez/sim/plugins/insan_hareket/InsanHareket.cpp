#include "InsanHareket.hpp"

#include <algorithm>
#include <cmath>

#include <gz/common/Console.hh>
#include <gz/plugin/Register.hh>
#include <gz/sim/components/Actor.hh>
#include <gz/sim/components/Model.hh>
#include <gz/sim/components/Name.hh>
#include <gz/sim/components/Pose.hh>

using namespace tez;
using namespace gz::sim;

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
	_ecm.CreateComponent(_actor, components::AnimationTime(_anim_time));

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

	// Turn, then walk forward the way the person faces (yaw 0 = east, growing to the left).
	const double yaw = _pose.Rot().Yaw() + turn_rate * dt;
	const double distance = speed * dt;
	_pose.Rot() = gz::math::Quaterniond(0, 0, yaw);
	_pose.Pos().X() += distance * std::cos(yaw);
	_pose.Pos().Y() += distance * std::sin(yaw);

	// Walking or standing? A change of animation starts the new one from its beginning.
	const std::string animation = speed > 0.0 ? "walk" : "stand";

	if (animation != _animation) {
		_animation = animation;
		_anim_time = std::chrono::steady_clock::duration::zero();
		*_ecm.Component<components::AnimationName>(_actor) = components::AnimationName(_animation);
		_ecm.SetChanged(_actor, components::AnimationName::typeId, ComponentState::OneTimeChange);
	}

	// Walking, the legs move with the distance walked, so the foot on the ground does not slide. Standing, the
	// animation plays with time.
	const double anim_dt = _animation == "walk" ? distance / _hip_speed : dt;
	_anim_time += std::chrono::duration_cast<std::chrono::steady_clock::duration>(std::chrono::duration<double>(anim_dt));

	*_ecm.Component<components::TrajectoryPose>(_actor) = components::TrajectoryPose(_pose);
	*_ecm.Component<components::AnimationTime>(_actor) = components::AnimationTime(_anim_time);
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
