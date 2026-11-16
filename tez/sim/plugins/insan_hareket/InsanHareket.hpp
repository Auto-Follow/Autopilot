#pragma once

#include <chrono>
#include <string>

#include <gz/math/Pose3.hh>
#include <gz/sim/System.hh>

namespace tez
{
// Moves the actor it is attached to. Step 1: the person walks straight ahead at a constant speed.
class InsanHareket:
	public gz::sim::System,
	public gz::sim::ISystemConfigure,
	public gz::sim::ISystemPreUpdate
{
public:
	// Called once, when Gazebo loads the plugin.
	void Configure(const gz::sim::Entity &_entity,
		       const std::shared_ptr<const sdf::Element> &_sdf,
		       gz::sim::EntityComponentManager &_ecm,
		       gz::sim::EventManager &_eventMgr) final;

	// Called before every physics step (250 times per simulated second).
	void PreUpdate(const gz::sim::UpdateInfo &_info,
		       gz::sim::EntityComponentManager &_ecm) final;

private:
	gz::sim::Entity _actor{gz::sim::kNullEntity};

	// A model that is carried along with the person, so the Gazebo window can follow it (its menu has no
	// "Follow" for actors, only for models).
	std::string _follow_model_name;
	gz::sim::Entity _follow_model{gz::sim::kNullEntity};

	double _speed{1.4};        // [m/s] walking speed
	double _hip_speed{0.2194}; // [m/s] hip travel of walk_tez.dae when it plays at its own pace

	gz::math::Pose3d _pose;                             // where the person is, in the world
	std::chrono::steady_clock::duration _anim_time{0};  // how far the walking animation has played
};
} // namespace tez
