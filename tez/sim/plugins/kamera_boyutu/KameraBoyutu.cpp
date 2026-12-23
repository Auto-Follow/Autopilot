// KameraBoyutu: gives the camera of the drone the size KAMERA_BOYUTU asks for, when the simulation starts:
//   KAMERA_BOYUTU=2304x1296 make px4_sitl gz_x500_kamera_35_duz_alan
// Without it (or with a size it does not know, which is told) the camera keeps the size of model.sdf, 1920 x 1080,
// the same for everyone (KameraBoyutu.hpp). The horizontal field of view stays: only the number of pixels changes,
// and with it what Gazebo puts into camera_info (fx = fy = (width / 2) / tan(HFOV / 2), cx = width / 2,
// cy = height / 2), which every reader of the camera takes from there (sim_ortak.camera_of, the Vision chain,
// PX4's GstCameraSystem for QGroundControl's video). The names of the drone and of its topics do not change.
//
// Gazebo makes the model's plugins after the model's links and sensors, and makes the picture of a camera (its
// rendering sensor) only after the step in which the camera came: the size set in Configure is the one the camera
// is made with. It cannot be changed while the simulation runs.

#include <cstdlib>
#include <memory>
#include <set>

#include <gz/common/Console.hh>
#include <gz/plugin/Register.hh>
#include <gz/sim/EntityComponentManager.hh>
#include <gz/sim/Model.hh>
#include <gz/sim/System.hh>
#include <gz/sim/components/Camera.hh>
#include <gz/sim/components/ParentEntity.hh>
#include <sdf/Camera.hh>
#include <sdf/Sensor.hh>

#include "KameraBoyutu.hpp"

namespace auto_follow
{
class KameraBoyutu:
	public gz::sim::System,
	public gz::sim::ISystemConfigure
{
public:
	// Called once, when Gazebo makes the model (its links and their cameras are there already).
	void Configure(const gz::sim::Entity &_entity, const std::shared_ptr<const sdf::Element> &,
		       gz::sim::EntityComponentManager &_ecm, gz::sim::EventManager &) final
	{
		const char *asked = std::getenv("KAMERA_BOYUTU");
		const SizeChoice choice = ChooseSize(asked);

		// Errors, not warnings: PX4 starts Gazebo with GZ_VERBOSE=1, where only errors are shown (as InsanHareket).
		if (!choice.warning.empty()) {
			gzerr << "KameraBoyutu: " << choice.warning << std::endl;
		}

		const std::vector<gz::sim::Entity> list = gz::sim::Model(_entity).Links(_ecm);
		const std::set<gz::sim::Entity> links(list.begin(), list.end());
		_ecm.Each<gz::sim::components::Camera, gz::sim::components::ParentEntity>(
		[&](const gz::sim::Entity & _sensor, gz::sim::components::Camera * _camera,
		    gz::sim::components::ParentEntity * _parent) -> bool {
			sdf::Camera *camera = _camera->Data().CameraSensor();

			if (links.count(_parent->Data()) == 0 || camera == nullptr) {
				return true;
			}

			if (choice.width > 0) {
				camera->SetImageWidth(static_cast<uint32_t>(choice.width));
				camera->SetImageHeight(static_cast<uint32_t>(choice.height));
				_ecm.SetChanged(_sensor, gz::sim::components::Camera::typeId, gz::sim::ComponentState::OneTimeChange);
			}

			gzmsg << "KameraBoyutu: kamera " << camera->ImageWidth() << "x" << camera->ImageHeight()
			      << (choice.width > 0 ? " (KAMERA_BOYUTU)" : " (varsayılan)") << std::endl;
			return true;
		});
	}
};
} // namespace auto_follow

GZ_ADD_PLUGIN(
	auto_follow::KameraBoyutu,
	gz::sim::System,
	auto_follow::KameraBoyutu::ISystemConfigure
)
