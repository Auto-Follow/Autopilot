#pragma once

#include <chrono>
#include <mutex>
#include <string>
#include <vector>

#include <gz/math/Pose3.hh>
#include <gz/msgs/cmd_vel2d.pb.h>
#include <gz/msgs/double.pb.h>
#include <gz/msgs/stringmsg.pb.h>
#include <gz/msgs/twist.pb.h>
#include <gz/sim/System.hh>
#include <gz/transport/Node.hh>

#include "RotaDosyasi.hpp"

namespace auto_follow
{
// Moves the actor it is attached to as commanded: forward speed and turn rate (a gz.msgs.Twist message, the usual
// "cmd_vel" of Gazebo). Without a command the person stands. The person moves like a person: speeds up and slows
// down, walks or runs by speed, turns less sharply when fast, steps on the spot to turn while standing, and
// finishes the step before standing still (and takes more steps if they are too fast to brake in this one).
//
// cmd_vel (/model/<name of the actor>/cmd_vel): the last command holds until a new one comes; it need not be
// repeated and it does not run out. This is what Gazebo's Teleop panel expects: it sends a message only when
// something changes (one message for each click of a button, a slider only while it is moved). To stop the person,
// press Stop in the panel or send a speed of zero.
//
// cmd_yon (/model/<name of the actor>/cmd_yon), a second kind of command, gives a direction instead (a
// gz.msgs.CmdVel2D message: speed and the heading to go in, in the world). The person turns to face that way and
// walks there, as characters in games do: a small change of direction is a curve at full speed, a larger one slows
// them down, and for a reversal they stop, turn on the spot and set off again. They never step sideways or
// backwards. This command has to be repeated: without a new one for half a second (of real time, kDirTimeout) the
// person stops, so a program that dies with a key held down cannot send them away.
//
// The commands come from the keyboard (cmd_vel, or a direction) or from a route file: a text file with one job per line,
//   git <x> <y> <speed>      walk (or run) to the point x, y of the world [m] at this speed [m/s]. If the next job
//                            is "git" too, the person does not stop: they round the corner in a curve. Otherwise
//                            they stop at the point.
//   don <degrees> [<rate>]   turn on the spot, + is left; rate in degrees per second (90 if not given)
//   bekle <seconds>          stand still
//   bolum <name>             not a job: the name of the section that begins here
// The person does the jobs one after the other, timed by the clock of the simulation: the same file gives the
// same path in every run. A route is started by sending its file name to /model/<name of the actor>/rota; with
// the name of a section after it ("takip_testi donus") the route starts from that section. Sent while a route
// is being followed, it takes over: this is how to jump back or ahead to a section.
//
// A route, or a section, begins where the person would stand at that moment had they followed the route from its
// start: at the point of the last "git" before it, or of the first "git" of the file if there is none before. First
// the person runs there (the approach: kApproachSpeed, the last part walked so that they stop at the point), stops,
// and only then does the jobs of the route. The approach is not part of the route: its percent does not count it. A
// person who is there already (closer than kApproachSkip) starts at once. They are never moved there in one jump: a
// drone that follows them would lose them in a way no real person can cause.
//
// The speed of the routes can be chosen live (05.12): a speed sent to /model/<name of the actor>/hiz (gz.msgs.Double,
// m/s; 0.3 to 6) replaces the speed of every "git" line, at once, also of the route being walked (the person speeds
// up or slows down as they would on a line of that speed); 0 gives the routes their own speeds back. "don", "bekle"
// and the approach stay. It holds until another speed comes, for every route started meanwhile; a value outside
// those is refused (told in the terminal of Gazebo) and the speed in force stays. The box Rota tells the speed in
// force (ayarlar.secilen_hiz_m_s, null: the route's own), and the percent of the route counts the expected time of
// a "git" at it (RotaDosyasi.hpp, ChooseSpeed and JobSpeed). The interface (Rota: Hız) and sim_rota --hiz send it.
//
// While a route is followed, /model/<name of the actor>/bolum tells where in it the person is: the name of the route
// file, the name of the section ("-" before the first section) and how much of the route is done, in percent of its
// expected time ("model_testi capraz %35"). During the approach it tells the section the person is going to instead
// ("model_testi capraz başına gidiyor"). It is told at once when the section changes and again once a second. With
// no route (not started, finished, or stopped by the keyboard) the message is "rota yok".
//
// A route file is one of the repository (<route_folder> in the world file: tez/sim/models/insan/rotalar), one of the
// user (~/auto-follow-rotalar/<name>.txt, outside the repository) or any file by its full path (/.../<name>.txt);
// by name the repository comes first, and a file of the user may not have the name of a route of the repository
// (RotaDosyasi.hpp, FindRoute). The box Rota of the interface is told on /auto_follow/sim_durum, as the other boxes of
// the SİM row are (m06 spec requirements 13 and 15): which route, which section, the number and the text of the
// line being walked, what moves the person, and the last route request and why it was refused, if it was (that is
// also written to the terminal of Gazebo). Twice a second of real time, also while the simulation is paused, and at
// once when the line, the section or the state changes (StatusJson in RotaDosyasi.hpp).
//
// The height of the person is chosen when the simulation starts, with INSAN_BOYU in metres:
//   INSAN_BOYU=1.85 make px4_sitl gz_x500_kamera_35_duz_alan
// from 1.50 to 2.00 m; without it (or with a value that is not such a number, which is told) the person is 1.72 m,
// the same for everyone. The plugin writes copies of the four files of the actor (the look and the three
// animations) scaled to that height into a cache folder (CopyFolder) and builds the actor again from them, before
// the first step of the simulation, so the camera of the drone and the Gazebo window see only the scaled person.
// The hip is as much higher and the legs carry the person as much further per step, so the feet do not slide.
// It cannot be changed while the simulation runs: Gazebo 8 cannot remove an actor from a running world.
// /model/<name of the actor>/boy (gz.msgs.Double) tells the height [m] once a second, also while the simulation
// is paused: gercek_degerler.py, yon_paylas.py and konum_paylas.py take it from there.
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

	// Called the same way when a direction command arrives: go this way (heading in the world) at this speed.
	// A speed of zero ends it.
	void OnDirection(const gz::msgs::CmdVel2D &_msg);

	// The command (forward speed, turn rate) that going in the commanded direction asks for right now.
	void DirectionCommand(double _dt, double &_speed, double &_turn_rate) const;

	// Counts a command that is thrown away because a number in it is not finite (NaN or infinite), and tells about
	// it now and then. Called with the mutex held.
	void RejectCommand(const char *_kind);

	// Called by Gazebo's messaging (in another thread) when a speed for the routes arrives (see above).
	void OnSpeed(const gz::msgs::Double &_msg);

	// Called by Gazebo's messaging (in another thread) when the name of a route file arrives: reads the file and
	// starts the route from its first line, or from the section named in the message.
	void OnRoute(const gz::msgs::StringMsg &_msg);

	// Readies a route that has just been started, now that it is known where the person is: where each way begins,
	// how long each job is expected to take, and the approach (see above). Called in PreUpdate with the mutex held.
	void BeginRoute();

	// The command (forward speed, turn rate) that the current job of the route asks for right now. Moves on to
	// the next job when the current one is done.
	void RouteCommand(double _dt, double &_speed, double &_turn_rate);

	// Refuses a route request: tells why in the terminal and in the box Rota. Called without the mutex held.
	void RefuseRoute(const std::string &_request, const std::string &_why);

	// Tells the box Rota on /auto_follow/sim_durum what the person is doing (see above), if it changed or half a
	// second of real time has gone by. _now: the time of the simulation [s]. Called in PreUpdate.
	void TellStatus(double _now);

	// Tells on /model/<name of the actor>/bolum which route and which section the person is in (see above).
	// _now: the time of the simulation [s]; _route_file: the name of the route file (empty: no route); _approach:
	// the person is running to where the section begins.
	void Announce(double _now, const std::string &_route_file, const std::string &_section, double _percent,
		      bool _approach);

	// How much of the route is done [%]: the expected time of the jobs done and of the part of the current job that
	// is done, over the expected time of all jobs of the file (a "git" at the speed in force: it changes with a
	// chosen speed), shown through _percent_shown (never back, no jump at a new speed). Called with the mutex held.
	double RoutePercent();

	/// \brief How long the route and the section being walked take, and how much of that is done.
	RouteTimes TimesOfRoute() const;

	// How far the person still goes before they can stand still [m] (0 while standing): to the end of the step
	// they are taking, and as many whole steps more as they need to brake.
	double StopDistance() const;

	// Makes the person as tall as INSAN_BOYU asks (see above): the scaled copies, the actor built again from them,
	// the hip speeds. Called once, in Configure, before the pose of the actor is read.
	void SetHeight(gz::sim::EntityComponentManager &_ecm);

	// Writes the copies of the files of the actor, scaled by _scale, and builds the actor again with them. False
	// (and the actor as it was) if that could not be done; _why then says why.
	bool UseScaledFiles(gz::sim::EntityComponentManager &_ecm, double _height, double _scale, std::string &_why);

	gz::sim::Entity _actor{gz::sim::kNullEntity};

	// A model that is carried along with the person, so the Gazebo window can follow it (its menu has no
	// "Follow" for actors, only for models).
	std::string _follow_model_name;
	gz::sim::Entity _follow_model{gz::sim::kNullEntity};

	// The last command. The mutex keeps the two threads from using it at the same moment.
	std::mutex _command_mutex;
	double _command_speed{0.0};     // [m/s] forward
	double _command_turn_rate{0.0}; // [rad/s] to the left (counter-clockwise seen from above)
	std::size_t _rejected{0};       // commands thrown away so far: a number in them was not finite
	std::size_t _rejected_warn{1};  // ... the message is written when there are this many (1, 10, 100 ...)

	// The direction that is being gone in (none: _direction is false). Guarded by the same mutex.
	bool _direction{false};
	double _direction_speed{0.0};   // [m/s]
	double _direction_heading{0.0}; // [rad] in the world: 0 = east (x), growing to the left
	std::chrono::steady_clock::time_point _direction_at; // when the last direction command arrived (real time)

	// One line of a route file.
	struct RouteJob {
		enum class Kind { Go, Turn, Wait } kind;
		double x{0.0};        // Go: the point to go to [m]
		double y{0.0};
		double speed{0.0};    // Go: how fast [m/s]
		double angle{0.0};    // Turn: how far [rad], + is left
		double rate{0.0};     // Turn: how fast [rad/s]
		double duration{0.0}; // Wait: how long [s]
		std::string section;  // the section the job belongs to (empty before the first "bolum" line)
		double from_x{0.0};   // Go: where the way to the point begins (the point before; the first: its own point)
		double from_y{0.0};
		double expected{0.0}; // [s] how long the job is expected to take: way / speed, angle / rate, or duration
		double begun{0.0};    // Turn [rad], Wait [s]: done already when it is begun (a start inside its section)
		bool approach{false}; // Go: not a line of the file but the run to where the route begins (expected 0)
		int line{0};          // its line in the file (0: the approach)
		std::string text;     // that line as written
	};

	// The route that is being followed (empty: none). Guarded by the same mutex as the last command.
	std::string _route_folder;   // where the route files are (<route_folder> in the world file)
	std::string _route_name;     // the name of the route file that is being followed (without .txt)
	std::string _route_path;     // ... the file itself
	bool _route_own{false};      // ... a file of the user, not of the repository
	bool _keyboard{false};       // the last command was one of the keyboard (cmd_vel or cmd_yon), after any route
	std::string _request;        // the last route request, as it came
	std::string _request_result; // "started" or "error" (empty: none yet)
	std::string _request_reason; // why it was refused
	bool _refusal_open{false};   // the last request was refused and nothing has moved the person since (ShowRefusal)
	std::chrono::steady_clock::time_point _refused_at{}; // when
	std::vector<RouteJob> _route;
	std::size_t _route_job{0};   // the job that is being done
	double _route_progress{0.0}; // Turn: [rad] turned so far; Wait: [s] waited so far
	bool _route_arrived{false};  // Go: close enough to the point, now stopping
	double _route_share{0.0};    // how far into its section the route starts, 0-1 (BeginRoute)
	bool _route_new{false};      // just started: BeginRoute is called in PreUpdate, where the person is known
	double _chosen_speed{0.0};   // [m/s] the speed of the "git" lines chosen on /model/<actor>/hiz (0: their own)
	RoutePercentShown _percent_shown; // the percent of the route shown (RoutePercent)

	// Gazebo's messaging: it calls OnCommand, OnDirection and OnRoute. Declared after everything they use, so that
	// it is destroyed (and stops calling them) before any of that is.
	gz::transport::Node _node;

	// Telling where in the route the person is.
	gz::transport::Node::Publisher _section_publisher;
	std::string _announced_where; // the route and the section told last
	double _announced_at{-1e9};   // [s] when, in the time of the simulation

	// Telling the box Rota (/auto_follow/sim_durum).
	gz::transport::Node::Publisher _status_publisher;
	std::string _status_told;                         // what changes it at once: the state told last
	std::chrono::steady_clock::time_point _status_at; // when it was told last (real time)

	gz::math::Pose3d _pose;          // where the person is, in the world
	double _speed{0.0};              // [m/s] how fast the person is moving forward now
	std::string _animation{"stand"}; // the animation that is playing: stand, walk or run
	double _anim_time{0.0};          // [s] how far that animation has played

	// The height of this person (SetHeight). The scale is kept for each actor: two people in one world are each
	// scaled once.
	double _height{0.0};         // [m] from the soles to the top of the head
	double _scale{1.0};          // how much larger than the person of the files (kMeshHeight)
	double _walk_hip_speed{0.0}; // [m/s] hip travel of the walk animation at its own pace, at this height
	double _run_hip_speed{0.0};  // [m/s] ... of the run animation
	gz::transport::Node::Publisher _height_publisher;      // /model/<name of the actor>/boy
	std::chrono::steady_clock::time_point _height_told_at; // when it was told last (real time)
};
} // namespace auto_follow
