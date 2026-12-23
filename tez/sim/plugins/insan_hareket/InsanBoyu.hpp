#pragma once

// The height of the person: what INSAN_BOYU asks for, and the scaled copies of the files of the actor. Plain C++
// without Gazebo, so that tez/sim/testler/test_insan_boyu.py can build and try it on its own.

#include <charconv>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <string>
#include <system_error>
#include <vector>

namespace auto_follow
{
// [m] from the soles to the top of the head. The person of the files (tez/sim/models/insan/meshes) as they are,
// measured in the simulation (tez/sim/models/insan/KAYNAK.md), and the height they get without INSAN_BOYU:
// sim_ortak.PERSON_HEIGHT and the AF_TGT_HGT of the airframe 22001 (half of it) belong to this default.
constexpr double kMeshHeight = 1.716;
constexpr double kDefaultHeight = 1.72;
// [m] the hip of the person of the files above their soles: the z of the actor in the world file, where the
// animations put the soles on the ground (KAYNAK.md, sim_ortak.HIP_HEIGHT). A taller person has it as much higher.
constexpr double kMeshHipHeight = 1.0;
constexpr double kMinHeight = 1.50; // the choice: heights of adults. The person of the files is a man; scaled much
constexpr double kMaxHeight = 2.00; // further, the build of the body would no longer go with the height

// A height in metres as it is written for the user: a decimal comma, two decimals (three if a millimetre needs
// them): "1,85", "1,716", "2,00". Whole numbers only: printf would write the decimal sign of the locale.
inline std::string Metres(double _height)
{
	const long millimetres = std::lround(std::abs(_height) * 1000);
	char text[32];
	std::snprintf(text, sizeof(text), millimetres % 10 != 0 ? "%s%ld,%03ld" : "%s%ld,%02ld", _height < 0 ? "-" : "",
		      millimetres / 1000, millimetres % 10 != 0 ? millimetres % 1000 : millimetres % 1000 / 10);
	return text;
}

// The height to make the person, and what to tell the user about it.
struct HeightChoice {
	double height{kDefaultHeight}; // [m] rounded to the millimetre
	std::string warning;           // empty: INSAN_BOYU was not given, or it was used as given
};

// What INSAN_BOYU (_text; nullptr: not set) asks for. A number of metres, with a decimal point or a comma ("1.85",
// "1,85"), from kMinHeight to kMaxHeight. Anything else gives the default height and a warning in Turkish: the
// simulation opens anyway, with the person everyone else has.
inline HeightChoice ChooseHeight(const char *_text)
{
	HeightChoice choice;
	std::string text = _text != nullptr ? _text : "";
	const std::size_t first = text.find_first_not_of(" \t");

	if (first == std::string::npos) {
		return choice; // not set, or empty: the default
	}

	text = text.substr(first, text.find_last_not_of(" \t") - first + 1);
	std::string number = text;

	if (number.find(',') != std::string::npos && number.find('.') == std::string::npos) {
		number[number.find(',')] = '.';
	}

	// from_chars reads the same everywhere: strtod would read the decimal sign of the locale of the process
	double height = 0.0;
	const auto [end, error] = std::from_chars(number.data(), number.data() + number.size(), height);
	const std::string tail = " İnsan varsayılan boyla (" + Metres(kDefaultHeight) + " m) açıldı.";

	if (error != std::errc() || end != number.data() + number.size() || !std::isfinite(height)) {
		choice.warning = "INSAN_BOYU=\"" + text + "\" bir sayı değil: boyu metre olarak yaz, ör. INSAN_BOYU=1.85." + tail;

	} else if (height < kMinHeight || height > kMaxHeight) {
		choice.warning = "INSAN_BOYU=" + text + " geçerli aralığın (" + Metres(kMinHeight) + " – " + Metres(kMaxHeight)
				 + " m) dışında" + (height >= 100 * kMinHeight && height <= 100 * kMaxHeight
						    ? ": santimetre değil metre yaz (185 değil 1.85)." : ".") + tail;

	} else {
		choice.height = std::round(height * 1000) / 1000;
	}

	return choice;
}

// Scales a COLLADA file (the text of a .dae) by _scale: its <unit meter="..."/> (how many metres one unit of the
// file is) is multiplied by it, which Gazebo applies to the mesh, the skeleton and the movements alike. False if the
// file has no such line (then nothing is changed).
inline bool ScaleUnit(std::string &_dae, double _scale)
{
	const std::size_t unit = _dae.find("<unit ");
	const std::size_t close = unit == std::string::npos ? unit : _dae.find("/>", unit);
	const std::size_t key = close == std::string::npos ? close : _dae.find(" meter=\"", unit);

	if (key == std::string::npos || key > close) {
		return false;
	}

	const std::size_t from = key + 8; // after ' meter="'
	const std::size_t to = _dae.find('"', from);
	double meter = 0.0;
	const auto [end, error] = std::from_chars(_dae.data() + from, _dae.data() + to, meter);

	if (to > close || error != std::errc() || end != _dae.data() + to || !(meter > 0.0)) {
		return false;
	}

	// to_chars writes a decimal point whatever the locale of the process is (COLLADA needs one)
	char text[32];
	const auto written = std::to_chars(text, text + sizeof(text), meter * _scale, std::chars_format::general, 9);
	_dae.replace(from, to - from, text, written.ptr - text);
	return true;
}

// The name of the folder the scaled copies of a person go into: the height in millimetres and a fingerprint (FNV-1a,
// 64 bits) of where the files come from. Two clones of the repository (or a git worktree) and two heights so never
// share a folder, and the same ones always get the same folder.
inline std::string CopyFolderName(double _height, const std::vector<std::string> &_sources)
{
	std::uint64_t hash = 14695981039346656037ull;

	for (const std::string &source : _sources) {
		for (const char c : source + '\n') {
			hash = (hash ^ static_cast<unsigned char>(c)) * 1099511628211ull;
		}
	}

	char text[48];
	std::snprintf(text, sizeof(text), "%ld_%016llx", std::lround(_height * 1000), static_cast<unsigned long long>(hash));
	return text;
}
} // namespace auto_follow
