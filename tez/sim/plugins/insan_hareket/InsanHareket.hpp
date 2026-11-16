#pragma once

#include <chrono>
#include <mutex>
#include <string>

#include <gz/math/Pose3.hh>
#include <gz/msgs/twist.pb.h>
#include <gz/sim/System.hh>
#include <gz/transport/Node.hh>

namespace tez
{
// Moves the actor it is attached to as commanded: forward speed and turn rate (a gz.msgs.Twist message, the usual
// "cmd_vel" of Gazebo). Without a command the person stands.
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
	// Called by Gazebo's messaging (in another thread) whenever a command arrives.
	void OnCommand(const gz::msgs::Twist &_msg);

	gz::sim::Entity _actor{gz::sim::kNullEntity};

	// A model that is carried along with the person, so the Gazebo window can follow it (its menu has no
	// "Follow" for actors, only for models).
	std::string _follow_model_name;
	gz::sim::Entity _follow_model{gz::sim::kNullEntity};

	// The last command. The mutex keeps the two threads from using it at the same moment.
	gz::transport::Node _node;
	std::mutex _command_mutex;
	double _command_speed{0.0};     // [m/s] forward
	double _command_turn_rate{0.0}; // [rad/s] to the left (counter-clockwise seen from above)

	double _hip_speed{0.2194}; // [m/s] hip travel of walk_tez.dae when it plays at its own pace

	gz::math::Pose3d _pose;                             // where the person is, in the world
	std::string _animation{"stand"};                    // the animation that is playing: stand or walk
	std::chrono::steady_clock::duration _anim_time{0};  // how far that animation has played
};
} // namespace tez
