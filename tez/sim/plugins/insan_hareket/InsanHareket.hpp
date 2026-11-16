#pragma once

#include <mutex>
#include <string>

#include <gz/math/Pose3.hh>
#include <gz/msgs/twist.pb.h>
#include <gz/sim/System.hh>
#include <gz/transport/Node.hh>

namespace tez
{
// Moves the actor it is attached to as commanded: forward speed and turn rate (a gz.msgs.Twist message, the usual
// "cmd_vel" of Gazebo). Without a command the person stands. The person moves like a person: speeds up and slows
// down, walks or runs by speed, turns less sharply when fast, steps on the spot to turn while standing, and
// finishes the step before standing still.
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

	gz::math::Pose3d _pose;          // where the person is, in the world
	double _speed{0.0};              // [m/s] how fast the person is moving forward now
	std::string _animation{"stand"}; // the animation that is playing: stand, walk or run
	double _anim_time{0.0};          // [s] how far that animation has played
};
} // namespace tez
