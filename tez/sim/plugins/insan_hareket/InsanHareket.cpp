#include "InsanHareket.hpp"

#include <cmath>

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

	if (_sdf->HasElement("speed")) {
		_speed = _sdf->Get<double>("speed");
	}

	if (_sdf->HasElement("follow_model")) {
		_follow_model_name = _sdf->Get<std::string>("follow_model");
	}

	// Start where the world file puts the actor (<pose>). From now on the plugin gives the whole pose as the
	// "trajectory pose", which Gazebo applies on top of the actor's own pose: so the actor's own pose becomes zero.
	_pose = _ecm.ComponentData<components::Pose>(_actor).value_or(gz::math::Pose3d::Zero);
	_ecm.SetComponentData<components::Pose>(_actor, gz::math::Pose3d::Zero);
	_ecm.CreateComponent(_actor, components::TrajectoryPose(_pose));

	// Play the animation the world file calls "walk", at the time this plugin gives.
	_ecm.CreateComponent(_actor, components::AnimationName("walk"));
	_ecm.CreateComponent(_actor, components::AnimationTime(_anim_time));

	// Tell the Gazebo window about the changes (without this it keeps drawing the old state).
	_ecm.SetChanged(_actor, components::Pose::typeId, ComponentState::OneTimeChange);
	_ecm.SetChanged(_actor, components::TrajectoryPose::typeId, ComponentState::OneTimeChange);
	_ecm.SetChanged(_actor, components::AnimationName::typeId, ComponentState::OneTimeChange);
	_ecm.SetChanged(_actor, components::AnimationTime::typeId, ComponentState::OneTimeChange);
}

void InsanHareket::PreUpdate(const UpdateInfo &_info, EntityComponentManager &_ecm)
{
	if (_info.paused) {
		return;
	}

	// How far the person walks in this step.
	const double dt = std::chrono::duration<double>(_info.dt).count();
	const double distance = _speed * dt;

	// Forward is the way the person faces (yaw 0 = east).
	const double yaw = _pose.Rot().Yaw();
	_pose.Pos().X() += distance * std::cos(yaw);
	_pose.Pos().Y() += distance * std::sin(yaw);

	// The legs move with the distance walked, so the foot on the ground does not slide.
	_anim_time += std::chrono::duration_cast<std::chrono::steady_clock::duration>(
			      std::chrono::duration<double>(distance / _hip_speed));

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
