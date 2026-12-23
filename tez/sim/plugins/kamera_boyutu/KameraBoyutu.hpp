#pragma once

// The size of the camera of the drone: what KAMERA_BOYUTU asks for. Plain C++ without Gazebo, so that
// tez/sim/testler/test_kamera_boyutu.py can build and try it on its own.

#include <array>
#include <string>

namespace auto_follow
{
// [px] the sizes the camera may have. The first is the default, the one in model.sdf: the real camera (Raspberry Pi
// Camera Module 3 Standard at 1920 x 1080, 30 FPS, the whole field of view, 05.12.2026). The second is the camera of
// the simulation until 05.12 (the 2304 x 1296 mode of the same sensor), kept as an option. Both are 16:9 and keep the
// horizontal field of view of the model (66 deg): only the number of pixels, and with it fx, fy, cx, cy, changes.
struct Size {
	int width;
	int height;
	const char *text; // as KAMERA_BOYUTU writes it
};
constexpr std::array<Size, 2> kSizes{{{1920, 1080, "1920x1080"}, {2304, 1296, "2304x1296"}}};

// The size to give the camera, and what to tell the user about it.
struct SizeChoice {
	int width{0};  // [px] 0: change nothing (the camera keeps the size of model.sdf)
	int height{0}; // [px]
	std::string warning; // empty: KAMERA_BOYUTU was not given, or it was used as given
};

// What KAMERA_BOYUTU (_text; nullptr: not set) asks for: one of kSizes, written "<width>x<height>" (an "X" or the
// interface's "×" in place of the "x" is the same). Anything else leaves the camera as it is and gives a warning in
// Turkish: the simulation opens anyway, with the camera everyone else has.
inline SizeChoice ChooseSize(const char *_text)
{
	SizeChoice choice;
	std::string text = _text != nullptr ? _text : "";
	const std::size_t first = text.find_first_not_of(" \t");

	if (first == std::string::npos) {
		return choice; // not set, or empty: the default
	}

	text = text.substr(first, text.find_last_not_of(" \t") - first + 1);
	std::string size = text;

	for (const std::string times : {"×", "X"}) {
		const std::size_t at = size.find(times);

		if (at != std::string::npos) {
			size.replace(at, times.size(), "x");
		}
	}

	for (const Size &known : kSizes) {
		if (size == known.text) {
			choice.width = known.width;
			choice.height = known.height;
			return choice;
		}
	}

	choice.warning = "KAMERA_BOYUTU=\"" + text + "\" kullanılamaz: " + kSizes[0].text + " (varsayılan, gerçek kamera) ya da "
			 + kSizes[1].text + " yaz. Kamera varsayılan boyla (" + kSizes[0].text + ") açıldı.";
	return choice;
}
} // namespace auto_follow
