#include "InsanHareket.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <sstream>

#include <unistd.h>

#include <gz/common/Console.hh>
#include <gz/common/Util.hh>
#include <gz/plugin/Register.hh>
#include <gz/sim/components/Actor.hh>
#include <gz/sim/components/Model.hh>
#include <gz/sim/components/Name.hh>
#include <gz/sim/components/Pose.hh>
#include <sdf/Actor.hh>
#include <sdf/Element.hh>

#include "InsanAdim.hpp"
#include "InsanBoyu.hpp"

using namespace auto_follow;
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
const double kStopSpeed = 1e-3;    // slower than this is standing
const double kStopSlack = 0.05;    // a stopping person who could brake within this far stands where the step ends

// Following a route. [rad/s], [1/s], [rad]
const double kRouteTurnRate = 2.1;     // turning on the spot towards the next point (120 degrees per second)
const double kRouteSteerGain = 4.0;    // while walking: turn rate per radian of heading error
const double kRouteSteerRate = 1.0;    // ... but not faster than this
const double kRouteAimError = 0.3;     // facing the point this well, the person sets off (standing) or speeds up (moving)
const double kRouteDefaultTurn = 90.0; // [deg/s] "don" without a rate
const double kRouteReach = 0.3;        // [m] passing a point without stopping: this close counts as there
const double kRouteSharpest = 2.6;     // [rad] a sharper corner (150 degrees) is rounded as if it were this sharp
const double kAnnouncePeriod = 1.0;    // [s] the route and section are told again this often, even if unchanged

// The approach: before a route or a section begins, the person runs to where it begins. [m/s], [m]
const double kApproachSpeed = 3.5;     // the run of the route files
const double kApproachWalk = 3.0;      // the last part of the way is walked, so that the person stops at the point: a
                                       // running stop can end up to a running step (2.1 m) past it, a walking one
                                       // within half a walking step (0.32 m). The route files end a run the same way
                                       // (takip_testi, dur_kalk: 3 m of walking).
const double kApproachWalkSpeed = 1.6; // ... at the walk of the route files
const double kApproachSkip = 0.5;      // closer than this, the person is there already: no approach. More than half a
                                       // walking step (where a walking stop can end), less than a whole one (0.64 m)

// Going in a direction. [rad/s], [1/s], [rad], [s]
const double kDirTurnRate = 2.1;    // turning on the spot towards the direction (120 degrees per second, as on a route)
const double kDirSteerGain = 6.0;   // while walking: turn rate per radian of heading error
const double kDirSteerRate = 2.1;   // ... but not faster than this (the limit of step 3 of PreUpdate is usually lower)
const double kDirAimError = 0.3;    // standing: facing the direction this well, the person sets off
const double kDirKeepError = 0.79;  // (45 degrees) up to this far off the direction the person keeps the wanted speed
const double kDirPivotError = 2.36; // (135 degrees) this far off, or more, they stop and turn on the spot; between
                                    // the two the wanted speed falls evenly from all of it to none
const double kDirTimeout = 0.5;     // [s] of real time without a new direction command: the person stops

// The animation files of the person (tez/sim/models/insan/meshes), measured from the files. Each cycle is two
// steps and begins where the feet pass each other; so do its two halves. A person of another height (SetHeight)
// takes the same steps at the same pace, each as much longer as they are taller: their hip speeds are these times
// their scale (InsanHareket::_walk_hip_speed, _run_hip_speed), their cycles the same.
const double kWalkHipSpeed = 0.2194; // [m/s] hip travel of walk_adjusted.dae when it plays at its own pace
const double kRunHipSpeed = 0.5330;  // [m/s] ... of run_adjusted.dae
const double kWalkCycle = 5.792;     // [s] one cycle of walk_adjusted.dae at its own pace
const double kRunCycle = 7.875;      // [s] ... of run_adjusted.dae

const double kHeightPeriod = 1.0; // [s] of real time: the height is told this often on /model/<name of the actor>/boy
const double kStatusPeriod = 0.5; // [s] of real time: the box Rota is told this often (sim_ortak.STATUS_PERIOD)
const char *const kStatusTopic = "/auto_follow/sim_durum"; // the status of the SİM row (sim_ortak.STATUS_TOPIC)

// The folder the scaled copies of the person go into, each height and clone of the repository in a folder of its
// own (CopyFolderName): the cache folder of the user (XDG), as they are made again from the files of the repository
// whenever a simulation starts and may be deleted at any time; nothing goes into the repository.
std::filesystem::path CopyRoot()
{
	const char *cache = std::getenv("XDG_CACHE_HOME");
	const char *home = std::getenv("HOME");
	std::filesystem::path root;

	if (cache != nullptr && std::filesystem::path(cache).is_absolute()) {
		root = cache;

	} else if (home != nullptr && *home != '\0') {
		root = std::filesystem::path(home) / ".cache";

	} else {
		root = std::filesystem::temp_directory_path();
	}

	return root / "auto_follow" / "insan_boyu";
}

// Writes the copy of the COLLADA file _source scaled by _scale into _folder, under the same name, and returns its
// path (empty if it could not be done; _why then says why). It is written under another name first and then renamed
// in one step: a simulation that starts at the same time with the same height reads either the whole old copy or the
// whole new one, never half of one.
std::string WriteScaled(const std::string &_source, const std::filesystem::path &_folder, double _scale,
			std::string &_why)
{
	std::ifstream in(_source, std::ios::binary);
	std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());

	if (!in || text.empty()) {
		_why = "[" + _source + "] okunamadı";
		return "";
	}

	if (!ScaleUnit(text, _scale)) {
		_why = "[" + _source + "] dosyasında <unit meter=\"...\"/> satırı yok";
		return "";
	}

	const std::filesystem::path copy = _folder / std::filesystem::path(_source).filename();
	const std::filesystem::path part = copy.string() + "." + std::to_string(getpid()) + ".yaziliyor";
	std::error_code error;
	{
		std::ofstream out(part, std::ios::binary | std::ios::trunc);
		out << text;

		if (!out.flush()) {
			out.close();
			std::filesystem::remove(part, error);
			_why = "[" + part.string() + "] yazılamadı (disk dolu ya da yazma izni yok mu?)";
			return "";
		}
	}
	std::filesystem::rename(part, copy, error);

	if (error) {
		std::filesystem::remove(part, error);
		_why = "[" + copy.string() + "] yazılamadı: " + error.message();
		return "";
	}

	return copy.string();
}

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
	gzmsg << "InsanHareket: komutlar [" << topic << "] topic'inden dinleniyor (son komut yenisi gelene dek "
	      << "geçerli; durdurmak için Teleop panelinde Stop ya da sıfır hız)" << std::endl;

	// Directions: /model/<name of the actor>/cmd_yon
	topic = "/model/" + _ecm.ComponentData<components::Name>(_actor).value_or("insan") + "/cmd_yon";
	_node.Subscribe(topic, &InsanHareket::OnDirection, this);
	gzmsg << "InsanHareket: yön komutları [" << topic << "] topic'inden dinleniyor (yarım saniye tekrarlanmazsa "
	      << "insan durur)" << std::endl;

	// Routes: the name of a route file sent to /model/<name of the actor>/rota starts that route.
	if (_sdf->HasElement("route_folder")) {
		_route_folder = _sdf->Get<std::string>("route_folder");
		topic = "/model/" + _ecm.ComponentData<components::Name>(_actor).value_or("insan") + "/rota";
		_node.Subscribe(topic, &InsanHareket::OnRoute, this);
		gzmsg << "InsanHareket: rotalar [" << topic << "] topic'inden dinleniyor" << std::endl;

		// The speed of the "git" lines, chosen live: /model/<name of the actor>/hiz.
		topic = "/model/" + _ecm.ComponentData<components::Name>(_actor).value_or("insan") + "/hiz";
		_node.Subscribe(topic, &InsanHareket::OnSpeed, this);
		gzmsg << "InsanHareket: rotaların hızı [" << topic << "] topic'inden seçilir (m/s; 0 = rotadaki gibi)"
		      << std::endl;

		// Where in the route the person is: told on /model/<name of the actor>/bolum.
		topic = "/model/" + _ecm.ComponentData<components::Name>(_actor).value_or("insan") + "/bolum";
		_section_publisher = _node.Advertise<gz::msgs::StringMsg>(topic);
		gzmsg << "InsanHareket: rotanın bölümü [" << topic << "] topic'inde duyuruluyor" << std::endl;

		// The box Rota of the interface: on the topic of the status of the SİM row.
		_status_publisher = _node.Advertise<gz::msgs::StringMsg>(kStatusTopic);
	}

	// The height of the person (INSAN_BOYU), before anything draws them.
	SetHeight(_ecm);

	// Start where the world file puts the actor (<pose>). From now on the plugin gives the whole pose as the
	// "trajectory pose", which Gazebo applies on top of the actor's own pose: so the actor's own pose becomes zero.
	// The world file puts the hip of the person of the files (kMeshHipHeight above the ground); a taller person's
	// hip is as much higher, so their soles are on the ground too.
	_pose = _ecm.ComponentData<components::Pose>(_actor).value_or(gz::math::Pose3d::Zero);
	_pose.Pos().Z() += (_scale - 1.0) * kMeshHipHeight;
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

void InsanHareket::SetHeight(EntityComponentManager &_ecm)
{
	const char *asked = std::getenv("INSAN_BOYU");
	const HeightChoice choice = ChooseHeight(asked);

	// Errors, not warnings: PX4 starts Gazebo with GZ_VERBOSE=1, where only errors are shown (see RejectCommand).
	if (!choice.warning.empty()) {
		gzerr << "InsanHareket: " << choice.warning << std::endl;
	}

	std::string why;

	if (UseScaledFiles(_ecm, choice.height, choice.height / kMeshHeight, why)) {
		_height = choice.height;

	} else {
		// the person of the files, as the world file names them: the simulation opens anyway
		_height = kMeshHeight;
		gzerr << "InsanHareket: insanın " << Metres(choice.height) << " m boyundaki kopyaları yapılamadı (" << why
		      << "): insan dosyalardaki boyuyla (" << Metres(kMeshHeight) << " m) açıldı." << std::endl;
	}

	_scale = _height / kMeshHeight;
	_walk_hip_speed = kWalkHipSpeed * _scale;
	_run_hip_speed = kRunHipSpeed * _scale;

	const std::string topic = "/model/" + _ecm.ComponentData<components::Name>(_actor).value_or("insan") + "/boy";
	_height_publisher = _node.Advertise<gz::msgs::Double>(topic);
	gzmsg << "InsanHareket: insanın boyu " << Metres(_height) << " m"
	      << (choice.warning.empty() && asked != nullptr && *asked != '\0' ? " (INSAN_BOYU)" : " (varsayılan)")
	      << ", [" << topic << "] topic'inde duyuruluyor" << std::endl;
}

bool InsanHareket::UseScaledFiles(EntityComponentManager &_ecm, double _height, double _scale, std::string &_why)
{
	const std::optional<sdf::Actor> actor = _ecm.ComponentData<components::Actor>(_actor);

	if (!actor) {
		_why = "insanın (actor) bileşeni yok";
		return false;
	}

	// The actor as the world file writes it, with the names of the scaled copies in place of its files: it is built
	// again from that, the way Gazebo built it from the world file (an sdf::Actor cannot change the file of an
	// animation it has).
	const sdf::ElementPtr element = actor->Element() ? actor->Element()->Clone() : actor->ToElement();
	std::vector<sdf::ElementPtr> names; // the <filename> of <skin> and of every <animation>
	const sdf::ElementPtr skin = element->FindElement("skin");

	if (skin && skin->HasElement("filename")) {
		names.push_back(skin->GetElement("filename"));
	}

	for (sdf::ElementPtr animation = element->FindElement("animation"); animation;
	     animation = animation->GetNextElement("animation")) {
		if (animation->HasElement("filename")) {
			names.push_back(animation->GetElement("filename"));
		}
	}

	std::vector<std::string> sources; // where the files are: found the way Gazebo finds them (model://...)

	for (const sdf::ElementPtr &name : names) {
		const std::string uri = name->Get<std::string>();
		sources.push_back(gz::common::findFile(uri));

		if (sources.back().empty()) {
			_why = "[" + uri + "] bulunamadı";
			return false;
		}
	}

	if (sources.empty()) {
		_why = "insanın (actor) dosyası yok";
		return false;
	}

	const std::filesystem::path folder = CopyRoot() / CopyFolderName(_height, sources);
	std::error_code error;
	std::filesystem::create_directories(folder, error);

	if (error) {
		_why = "[" + folder.string() + "] klasörü açılamadı: " + error.message();
		return false;
	}

	for (std::size_t i = 0; i < names.size(); ++i) {
		const std::string copy = WriteScaled(sources[i], folder, _scale, _why);

		if (copy.empty()) {
			return false;
		}

		names[i]->Set(copy);
	}

	sdf::Actor scaled;
	const sdf::Errors errors = scaled.Load(element);

	if (!errors.empty()) {
		_why = "insan kopyalarla yeniden kurulamadı: " + errors.front().Message();
		return false;
	}

	_ecm.SetComponentData<components::Actor>(_actor, scaled);
	// so that a Gazebo window that has the world already draws the scaled person too
	_ecm.SetChanged(_actor, components::Actor::typeId, ComponentState::OneTimeChange);
	gzmsg << "InsanHareket: " << Metres(_height) << " m boyundaki insanın dosyaları (ölçek " << _scale << "): "
	      << folder.string() << std::endl;
	return true;
}

void InsanHareket::OnCommand(const gz::msgs::Twist &_msg)
{
	std::lock_guard<std::mutex> lock(_command_mutex);

	if (!std::isfinite(_msg.linear().x()) || !std::isfinite(_msg.angular().z())) {
		RejectCommand("cmd_vel"); // one such number would make the pose of the person NaN for good
		return;
	}

	_command_speed = std::max(0.0, _msg.linear().x()); // no walking backwards
	_command_turn_rate = _msg.angular().z();
	_direction = false;
	_keyboard = true;
	_refusal_open = false; // the box tells the keyboard now, not a refused request before it

	// A command from the keyboard takes over from the route.
	if (!_route.empty()) {
		_route.clear();
		gzmsg << "InsanHareket: rota klavye komutuyla durduruldu" << std::endl;
	}
}

void InsanHareket::OnDirection(const gz::msgs::CmdVel2D &_msg)
{
	std::lock_guard<std::mutex> lock(_command_mutex);

	if (!std::isfinite(_msg.velocity()) || !std::isfinite(_msg.theta())) {
		RejectCommand("cmd_yon"); // as in OnCommand; a NaN speed would also pass the "<= 0.0" below as a speed
		return;
	}

	_keyboard = true;
	_refusal_open = false;

	if (_msg.velocity() <= 0.0) {
		// the key was let go: the person stops (a route that is being followed is not touched)
		if (_direction) {
			_direction = false;
			_command_speed = 0.0;
			_command_turn_rate = 0.0;
		}

		return;
	}

	_direction = true;
	_direction_speed = _msg.velocity();
	_direction_heading = _msg.theta();
	_direction_at = std::chrono::steady_clock::now();

	// A command from the keyboard takes over from the route.
	if (!_route.empty()) {
		_route.clear();
		gzmsg << "InsanHareket: rota klavye komutuyla durduruldu" << std::endl;
	}
}

void InsanHareket::RejectCommand(const char *_kind)
{
	// The first one is told, then the 10th, the 100th ...: a program that keeps sending them does not fill the log.
	// An error, not a warning: it is a mistake of the sender, and PX4 starts Gazebo with GZ_VERBOSE=1, where
	// warnings are not shown.
	if (++_rejected == _rejected_warn) {
		gzerr << "InsanHareket: " << _kind << " komutunda sonlu olmayan bir sayı var (NaN ya da sonsuz), komut yok "
		      << "sayıldı (şimdiye dek " << _rejected << " komut). Komutu gönderen programın hesabına bak." << std::endl;
		_rejected_warn *= 10;
	}
}

void InsanHareket::DirectionCommand(double _dt, double &_speed_out, double &_turn_rate_out) const
{
	// how far the person has to turn to face the direction, between -pi and pi
	const double error = std::remainder(_direction_heading - _pose.Rot().Yaw(), 2 * M_PI);
	const double off = std::abs(error);

	if (_speed < kStopSpeed && off > kDirAimError) {
		// standing and not facing the direction: turn on the spot first
		_speed_out = 0.0;
		_turn_rate_out = std::copysign(std::min(kDirTurnRate, off / _dt), error);
		return;
	}

	// The further off the direction, the slower the person goes while they turn: a slower person can turn more
	// sharply (step 3 of PreUpdate). Too far off, they stop and turn on the spot.
	const double share = std::clamp((kDirPivotError - off) / (kDirPivotError - kDirKeepError), 0.0, 1.0);

	_speed_out = _direction_speed * share;
	_turn_rate_out = std::clamp(kDirSteerGain * error, -kDirSteerRate, kDirSteerRate);
}

void InsanHareket::OnRoute(const gz::msgs::StringMsg &_msg)
{
	// The message: the route (its name, or its file by the full path) and, if wanted, the section to start from and
	// how far into it [%].
	std::istringstream message(_msg.data());
	std::string asked;
	std::string section;
	std::string into;
	message >> asked >> section >> into;

	// The route of the repository of that name, found the way Gazebo finds the files of a model (model://...); then
	// the user's own folder (FindRoute).
	const std::string name = RouteName(asked);
	const std::string repo_file = name.empty() ? "" : gz::common::findFile(_route_folder + "/" + name + ".txt");
	const char *home = std::getenv("HOME");
	std::vector<std::string> own_folders;

	if (home != nullptr && *home != '\0') {
		own_folders = {std::string(home) + "/" + kOwnRouteFolder, std::string(home) + "/" + kOldRouteFolder};
	}

	const RouteLocation where = FindRoute(asked, repo_file, own_folders);

	if (!where.error.empty()) {
		RefuseRoute(_msg.data(), where.error);
		return;
	}

	std::ifstream file(where.path);

	if (!file) {
		RefuseRoute(_msg.data(), "rota dosyası [" + where.path + "] okunamadı");
		return;
	}

	// Read it (RotaDosyasi.hpp): a file with a line that cannot be read is not started at all.
	const RouteFile read = ReadRoute(file, kRouteDefaultTurn);

	if (!read.error.empty()) {
		RefuseRoute(_msg.data(), "[" + where.path + "] " + read.error);
		return;
	}

	const int start_percent = StartPercent(into);

	if (start_percent < 0) {
		RefuseRoute(_msg.data(), "bölümün yüzdesi [" + into + "] 0 ile 99 arasında tam sayı olmalı");
		return;
	}

	std::size_t first_job = 0; // the job to start from: the first, or where the last section of that name begins

	if (!section.empty()) {
		bool found = false;
		std::string names;

		for (const auto &[title, job] : read.sections) {
			names += (names.empty() ? "" : " ") + title;

			if (title == section) {
				first_job = job;
				found = true;
			}
		}

		if (!found) {
			RefuseRoute(_msg.data(), "[" + where.path + "] dosyasında [" + section + "] bölümü yok (bölümleri: "
				    + (names.empty() ? std::string("yok") : names) + ")");
			return;
		}
	}

	std::vector<RouteJob> route;

	for (const RouteLine &line : read.jobs) {
		RouteJob job;
		job.kind = line.kind == RouteLine::Kind::Go ? RouteJob::Kind::Go
			   : line.kind == RouteLine::Kind::Turn ? RouteJob::Kind::Turn : RouteJob::Kind::Wait;
		job.x = line.x;
		job.y = line.y;
		job.speed = line.speed;
		job.angle = line.angle;
		job.rate = line.rate;
		job.duration = line.duration;
		job.section = line.section;
		job.line = line.line;
		job.text = line.text;
		route.push_back(job);
	}

	// Start it. If a route is being followed, this one takes its place: the person goes on from where they are, to
	// where this one begins (BeginRoute).
	std::lock_guard<std::mutex> lock(_command_mutex);
	_route = route;
	_route_name = where.name;
	_route_path = where.path;
	_route_own = where.own;
	_keyboard = false;
	_request = _msg.data();
	_request_result = "started";
	_request_reason.clear();
	_refusal_open = false;
	_route_new = true;
	_route_job = first_job;
	_route_share = start_percent / 100.0;
	_route_progress = 0.0;
	_route_arrived = false;
	_percent_shown.Reset();
	gzmsg << "InsanHareket: rota [" << where.path << "] başladı: " << route.size() << " rota komutunun "
	      << first_job + 1 << ".'sinden" << std::endl;
}

void InsanHareket::OnSpeed(const gz::msgs::Double &_msg)
{
	const SpeedChoice choice = ChooseSpeed(_msg.data());

	if (!choice.ok) {
		gzerr << "InsanHareket: " << choice.error << std::endl;
		return;
	}

	std::lock_guard<std::mutex> lock(_command_mutex);

	if (choice.speed == _chosen_speed) {
		return;
	}

	_chosen_speed = choice.speed;

	if (_chosen_speed > 0.0) {
		gzmsg << "InsanHareket: rotaların git hızı " << _chosen_speed << " m/s (rotadaki hızların yerine)" << std::endl;

	} else {
		gzmsg << "InsanHareket: rotaların git hızı rotadaki gibi" << std::endl;
	}
}

void InsanHareket::RefuseRoute(const std::string &_request_text, const std::string &_why)
{
	gzerr << "InsanHareket: " << _why << std::endl;
	std::lock_guard<std::mutex> lock(_command_mutex);
	_request = _request_text;
	_request_result = "error";
	_request_reason = _why;
	_refusal_open = true;
	_refused_at = std::chrono::steady_clock::now();
}

void InsanHareket::TellStatus(double _now)
{
	if (!_status_publisher) {
		return; // no routes in this world
	}

	RouteStatus status;
	status.t_sim = _now;
	{
		std::lock_guard<std::mutex> lock(_command_mutex);

		if (_route_job < _route.size()) {
			const RouteJob &job = _route[_route_job];
			status.option = _route_own ? "dosya" : _route_name;
			status.path = _route_path;
			status.status = "running";
			status.command = "rota";
			status.route = _route_name;
			status.section = job.section;
			status.approach = job.approach;

			// just started (BeginRoute has not run yet) or on the way to where it begins: no line, no percent
			if (!_route_new && !job.approach) {
				status.percent = static_cast<int>(std::floor(RoutePercent()));
				const RouteTimes times = TimesOfRoute();
				status.remaining_s = static_cast<int>(std::lround(std::max(0.0, times.total - times.done)));
				status.section_percent = times.section_total > 0.0
					? static_cast<int>(std::floor(std::clamp(100.0 * times.section_done / times.section_total, 0.0, 100.0)))
					: 100;
				status.line = job.line;
				status.text = job.text;
				status.job = job.kind == RouteJob::Kind::Go ? "git" : job.kind == RouteJob::Kind::Turn ? "don" : "bekle";
			}

		} else if (_keyboard) {
			status.option = "klavye";
			status.status = "running";
			status.command = "klavye";

		} else {
			status.reason = "rota yok";
		}

		status.request = _request;
		status.request_result = _request_result;
		status.chosen_speed = _chosen_speed;
		status.request_reason = _request_reason;
		ShowRefusal(status, _refusal_open, std::chrono::duration<double>(std::chrono::steady_clock::now()
				- _refused_at).count());
	}

	// The line, the section or the state changed: told at once; else twice a second.
	const std::string told = status.option + "|" + status.status + "|" + status.section + "|" + std::to_string(status.line)
				 + "|" + (status.approach ? "1" : "0") + "|" + status.request + "|" + status.request_result
				 + "|" + std::to_string(status.chosen_speed);
	const auto now = std::chrono::steady_clock::now();

	if (told == _status_told && now - _status_at < Duration(kStatusPeriod)) {
		return;
	}

	gz::msgs::StringMsg message;
	message.set_data(StatusJson(status));
	_status_publisher.Publish(message);
	_status_told = told;
	_status_at = now;
}

void InsanHareket::BeginRoute()
{
	// The route begins where its first "git" goes, so it is the same, and so is its percent, wherever the person
	// stands when it is started. (A file without "git" is done where the person is: no approach.)
	bool has_start = false;
	double x = _pose.Pos().X();
	double y = _pose.Pos().Y();

	for (const RouteJob &job : _route) {
		if (job.kind == RouteJob::Kind::Go) {
			has_start = true;
			x = job.x;
			y = job.y;
			break;
		}
	}

	for (RouteJob &job : _route) {
		job.from_x = x; // where it begins: where the person would stand then, had they followed the route from its start
		job.from_y = y;

		if (job.kind == RouteJob::Kind::Go) {
			job.expected = std::hypot(job.x - x, job.y - y) / job.speed;
			x = job.x;
			y = job.y;

		} else if (job.kind == RouteJob::Kind::Turn) {
			job.expected = std::abs(job.angle) / job.rate;

		} else {
			job.expected = job.duration;
		}
	}

	if (!has_start || _route_job >= _route.size()) {
		return;
	}

	const std::string section = _route[_route_job].section; // the section that is started

	// Inside the section: the job that would be done then, and how much of it. (Before the first section: of all lines
	// before it.)
	std::vector<double> expected;

	for (std::size_t i = _route_job; i < _route.size() && _route[i].section == section; ++i) {
		const RouteJob &job = _route[i];
		expected.push_back(job.kind == RouteJob::Kind::Go
				   ? std::hypot(job.x - job.from_x, job.y - job.from_y) / JobSpeed(job.speed, _chosen_speed, false)
				   : job.expected);
	}

	const JobPoint start = PointOf(expected, _route_share);
	_route_job += start.job;
	RouteJob &begun = _route[_route_job];
	double start_x = begun.from_x; // where the person goes to first
	double start_y = begun.from_y;

	if (begun.kind == RouteJob::Kind::Go) {
		start_x += start.share * (begun.x - begun.from_x);
		start_y += start.share * (begun.y - begun.from_y);

	} else {
		begun.begun = start.share * (begun.kind == RouteJob::Kind::Turn ? std::abs(begun.angle) : begun.duration);
		_route_progress = begun.begun;
	}

	// A first job that only goes to where it begins (each section of takip_testi begins so) has been done by the
	// approach, or there is nothing to do. Left in, it would make a person who stops a little off the point turn
	// towards it and take one more step.
	const RouteJob &first = _route[_route_job];

	if (first.kind == RouteJob::Kind::Go && std::hypot(first.x - start_x, first.y - start_y) < kApproachSkip) {
		++_route_job;
		_route_progress = 0.0;
	}

	const double dx = start_x - _pose.Pos().X();
	const double dy = start_y - _pose.Pos().Y();
	const double distance = std::hypot(dx, dy);

	if (distance < kApproachSkip) {
		return; // there already
	}

	// Run there and walk the last part, as the route files do; a short way is only walked. The jobs of the approach
	// are expected to take no time: the percent of the route stays where the section begins while they last.
	RouteJob walk;
	walk.kind = RouteJob::Kind::Go;
	walk.x = start_x;
	walk.y = start_y;
	walk.speed = kApproachWalkSpeed;
	walk.section = section;
	walk.from_x = _pose.Pos().X();
	walk.from_y = _pose.Pos().Y();
	walk.approach = true;
	std::vector<RouteJob> approach;

	if (distance > kApproachWalk) {
		RouteJob run = walk;
		run.x = start_x - dx / distance * kApproachWalk;
		run.y = start_y - dy / distance * kApproachWalk;
		run.speed = kApproachSpeed;
		walk.from_x = run.x;
		walk.from_y = run.y;
		approach.push_back(run);
	}

	approach.push_back(walk);
	_route.insert(_route.begin() + static_cast<std::ptrdiff_t>(_route_job), approach.begin(), approach.end());
	gzmsg << "InsanHareket: insan [" << (section.empty() ? "-" : section) << "] bölümünün "
	      << (_route_share > 0.0 ? "%" + std::to_string(std::lround(100 * _route_share)) + "'ine" : "başına") << " gidiyor ("
	      << std::lround(distance) << " m)" << std::endl;
}

double InsanHareket::StopDistance() const
{
	if (_animation == "stand") {
		return 0.0;
	}

	const bool running = _animation == "run";
	const double half_cycle = (running ? kRunCycle : kWalkCycle) / 2; // [s] one step of the animation
	const double step = half_cycle * (running ? _run_hip_speed : _walk_hip_speed); // [m] ... and how far it carries the person
	const double braking = _speed * _speed / (2 * (running ? kRunAccel : kWalkAccel)); // [m] the way braking takes
	double room = (1.0 - std::fmod(_anim_time, half_cycle) / half_cycle) * step;

	// too fast to brake in what is left of this step: as many whole steps more as braking needs
	while (braking > room + kStopSlack) {
		room += step;
	}

	return room;
}

void InsanHareket::RouteCommand(double _dt, double &_speed_out, double &_turn_rate_out)
{
	const bool standing = _animation == "stand";

	while (_route_job < _route.size()) {
		const RouteJob &job = _route[_route_job];
		bool done = false;
		_speed_out = 0.0;
		_turn_rate_out = 0.0;

		if (job.kind == RouteJob::Kind::Wait) {
			done = _route_progress >= job.duration;
			_route_progress += _dt;

		} else if (job.kind == RouteJob::Kind::Turn) {
			const double left = std::abs(job.angle) - _route_progress;

			if (left <= 1e-9) {
				done = standing; // turned far enough; the job is done when the feet are together again

			} else if (_speed < kStopSpeed) {
				_turn_rate_out = std::copysign(std::min(job.rate, left / _dt), job.angle);
				_route_progress += std::abs(_turn_rate_out) * _dt;
			}

		} else {
			const double speed = JobSpeed(job.speed, _chosen_speed, job.approach); // [m/s] chosen live, or the line's
			const double dx = job.x - _pose.Pos().X();
			const double dy = job.y - _pose.Pos().Y();
			const double distance = std::hypot(dx, dy);
			// how far the person has to turn to face the point, between -pi and pi
			const double error = std::remainder(std::atan2(dy, dx) - _pose.Rot().Yaw(), 2 * M_PI);
			// one step of walking: told to stop, the person stops where a step ends (this one, or a later one if
			// they are too fast to brake in it); so they are told when that is as close to the point as a step end
			// can be (at most half a step away)
			const double walk_step = kWalkCycle / 2 * _walk_hip_speed;
			// The job asks for walking speed but the person still runs (they slow down from a run) and will fall
			// into a walk where a running step ends. A running step is long: they are told to stop while running
			// only if that ends close to the point, or when they are at the point already. Otherwise they are told
			// once they walk.
			const bool still_running = _animation == "run" && speed < kRunSpeed - kRunBand;
			const double beyond = StopDistance() - distance; // [m] how far past the point they would stop if told now
			const bool close_enough = !still_running || beyond <= walk_step / 2 || distance <= walk_step / 2;

			// The job after this one is "git" too: the person does not stop at this point. They begin to turn
			// towards the next point before they reach this one, so that the curve rounds the corner on its inside:
			// as far before the point as a curve of the tightest radius they can turn at the speed of this job
			// needs to touch both legs of the corner. The approach always ends standing: the route begins from
			// standing.
			const bool passing = _route_job + 1 < _route.size() && _route[_route_job + 1].kind == RouteJob::Kind::Go
					     && _route[_route_job + 1].approach == job.approach;
			double room = 0.0;

			if (passing) {
				const RouteJob &next = _route[_route_job + 1];
				// how far the way turns at this point: 0 = straight on
				const double corner = std::abs(std::remainder(
					std::atan2(next.y - job.y, next.x - job.x) - std::atan2(dy, dx), 2 * M_PI));
				// the tightest turn at that speed: see step 3 of PreUpdate and kRouteSteerRate
				const double lateral = speed > kRunSpeed ? kRunLateral : kWalkLateral;
				const double radius = speed / std::min(kRouteSteerRate, lateral / speed);
				room = std::max(kRouteReach, radius * std::tan(std::min(corner, kRouteSharpest) / 2));
			}

			if (_route_arrived) {
				done = standing;

			} else if (passing && distance <= room) {
				done = true;

			} else if (!passing && beyond >= -walk_step / 2 && close_enough) {
				_route_arrived = true;

			} else if (_speed < kStopSpeed && std::abs(error) > kRouteAimError) {
				// standing and not facing the point: turn on the spot first
				_turn_rate_out = std::copysign(std::min(kRouteTurnRate, std::abs(error) / _dt), error);

			} else {
				// in a corner the person keeps their speed (or slows down) and speeds up only when they face the point
				_speed_out = std::abs(error) > kRouteAimError ? std::min(speed, _speed) : speed;
				_turn_rate_out = std::clamp(kRouteSteerGain * error, -kRouteSteerRate, kRouteSteerRate);
			}
		}

		if (!done) {
			return;
		}

		++_route_job;
		_route_progress = _route_job < _route.size() ? _route[_route_job].begun : 0.0;
		_route_arrived = false;
	}

	_speed_out = 0.0;
	_turn_rate_out = 0.0;
	_route.clear();
	_refusal_open = false; // a request refused while it was walked is older than its end
	gzmsg << "InsanHareket: rota bitti" << std::endl;
}

RouteTimes InsanHareket::TimesOfRoute() const
{
	RouteTimes out;
	const std::string section = _route_job < _route.size() ? _route[_route_job].section : "";

	for (std::size_t i = 0; i < _route.size(); ++i) {
		const RouteJob &job = _route[i];
		// a "git" of the route takes its way at the speed in force (chosen live, or its line's); the approach none
		const double expected = job.kind == RouteJob::Kind::Go && !job.approach
			? std::hypot(job.x - job.from_x, job.y - job.from_y) / JobSpeed(job.speed, _chosen_speed, false)
			: job.expected;
		double done = 0.0;

		if (i < _route_job) {
			done = expected;

		} else if (i == _route_job) {
			// the share of the current job that is done
			double share = 0.0;

			if (job.kind == RouteJob::Kind::Go) {
				const double way = std::hypot(job.x - job.from_x, job.y - job.from_y);
				const double left = std::hypot(job.x - _pose.Pos().X(), job.y - _pose.Pos().Y());
				share = way > 0.0 ? 1.0 - left / way : 1.0;

			} else if (job.kind == RouteJob::Kind::Turn) {
				share = std::abs(job.angle) > 0.0 ? _route_progress / std::abs(job.angle) : 1.0;

			} else {
				share = job.duration > 0.0 ? _route_progress / job.duration : 1.0;
			}

			done = expected * std::clamp(share, 0.0, 1.0);
		}

		out.total += expected;
		out.done += done;

		if (job.section == section) {
			out.section_total += expected;
			out.section_done += done;
		}
	}

	return out;
}

double InsanHareket::RoutePercent()
{
	const RouteTimes times = TimesOfRoute();
	return _percent_shown.Show(times.total > 0.0 ? times.done / times.total : 1.0, _chosen_speed);
}

void InsanHareket::Announce(double _now, const std::string &_route_file, const std::string &_section, double _percent,
			    bool _approach)
{
	if (!_section_publisher) {
		return; // no routes in this world
	}

	// "model_testi capraz %35" while a route is followed, "model_testi capraz başına gidiyor" during the approach to
	// the section, "rota yok" otherwise. Four words in the approach: a reader that takes three words as route,
	// section and percent (gercek_degerler.py before the approach) counts it as no route, not as the section.
	std::string text = "rota yok";

	if (!_route_file.empty()) {
		text = _route_file + " " + (_section.empty() ? "-" : _section)
		       + (_approach ? std::string(" başına gidiyor")
			  : " %" + std::to_string(static_cast<int>(std::floor(_percent))));
	}

	// A new section, or a route that began or ended, or the end of the approach is told at once.
	const std::string where = _route_file + " " + _section + (_approach ? " >" : "");
	const bool new_section = where != _announced_where;

	if (!new_section && _now - _announced_at < kAnnouncePeriod) {
		return;
	}

	if (new_section && !_section.empty() && !_approach) {
		gzmsg << "InsanHareket: bölüm [" << _section << "] başladı (rotanın %"
		      << static_cast<int>(std::floor(_percent)) << "'i bitti)" << std::endl;
	}

	gz::msgs::StringMsg message;
	message.set_data(text);
	_section_publisher.Publish(message);
	_announced_where = where;
	_announced_at = _now;
}

void InsanHareket::PreUpdate(const UpdateInfo &_info, EntityComponentManager &_ecm)
{
	// The height, once a second of real time, also while the simulation is paused: gz-transport keeps no last
	// message for a script that starts listening later, so it is told again and again.
	if (std::chrono::steady_clock::now() - _height_told_at >= Duration(kHeightPeriod)) {
		gz::msgs::Double message;
		message.set_data(_height);
		_height_publisher.Publish(message);
		_height_told_at = std::chrono::steady_clock::now();
	}

	// The box Rota, also while the simulation is paused.
	TellStatus(std::chrono::duration<double>(_info.simTime).count());

	if (_info.paused) {
		return;
	}

	const double dt = std::chrono::duration<double>(_info.dt).count();
	double speed;
	double turn_rate;
	bool on_route;
	bool on_direction;
	std::string route_name; // where in the route the person is now (both empty with no route)
	std::string section;
	double percent = 0.0;
	bool approach = false;
	{
		std::lock_guard<std::mutex> lock(_command_mutex);
		on_route = !_route.empty();

		if (on_route && _route_new) {
			BeginRoute();
			_route_new = false;
		}

		if (on_route) {
			// 0. A route is being followed: the command comes from its current job.
			RouteCommand(dt, _command_speed, _command_turn_rate);
		}

		on_direction = !on_route && _direction;

		if (on_direction) {
			// 0. A direction is being gone in: the command comes from how far off it the person faces. A program
			//    that stopped sending it (closed, or hung with a key down) no longer drives the person.
			if (std::chrono::steady_clock::now() - _direction_at > Duration(kDirTimeout)) {
				_direction = false;
				on_direction = false;
				_command_speed = 0.0;
				_command_turn_rate = 0.0;

			} else {
				DirectionCommand(dt, _command_speed, _command_turn_rate);
			}
		}

		if (_route_job < _route.size()) {
			route_name = _route_name;
			section = _route[_route_job].section;
			percent = RoutePercent();
			approach = _route[_route_job].approach;
		}

		speed = _command_speed;
		turn_rate = _command_turn_rate;
	}
	Announce(std::chrono::duration<double>(_info.simTime).count(), route_name, section, percent, approach);

	const bool standing = _animation == "stand";
	const bool running = _animation == "run";
	const double accel = running ? kRunAccel : kWalkAccel;
	const double hip_speed = running ? _run_hip_speed : _walk_hip_speed;
	const double half_cycle = (running ? kRunCycle : kWalkCycle) / 2; // [s] one step of the animation

	// 1. What is wanted. A person asked to turn without going forward steps on the spot, turning faster than a
	//    walking person. A moving person with no command at all is stopping.
	speed = std::min(speed, kMaxSpeed);
	const bool turning_on_spot = speed < kStopSpeed && turn_rate != 0.0;
	const bool stopping = speed < kStopSpeed && !turning_on_spot && !standing;

	if (turning_on_spot && !on_route && !on_direction) {
		turn_rate *= kStandTurnGain; // only for cmd_vel: a route or a direction gives the turn rate it wants
	}

	// 2. Speed up or slow down towards the wanted speed. A stopping person finishes the step: they brake so that
	//    they come to rest where the feet pass each other (some steps later if this one is too short to brake in).
	if (stopping) {
		speed = std::min(_speed, std::sqrt(2 * accel * StopDistance()));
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
	//    slide, except where the person hardly moves forward (LegSpeed, InsanAdim.hpp); standing, the animation
	//    plays with time. feet_passing: this step went through the point of the animation where the feet pass each
	//    other.
	bool feet_passing = false;
	int steps_done = 0;

	if (standing) {
		_anim_time += dt;

	} else {
		const double before = _anim_time;
		_anim_time += LegSpeed(_speed, turn_rate, turning_on_spot, stopping) * dt / hip_speed;
		steps_done = static_cast<int>(std::floor(_anim_time / half_cycle));
		feet_passing = steps_done != static_cast<int>(std::floor(before / half_cycle));
	}

	// 6. Standing, walking or running? Standing changes at once. Anything else changes only where the feet pass
	//    each other, which looks alike in all three animations (Gazebo cannot blend one animation into another).
	std::string animation;

	if (stopping) {
		// slow enough to stand where this step ends; faster, the person takes one more step
		animation = _speed * _speed / (2 * accel) <= kStopSlack ? "stand" : _animation;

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
