#pragma once

// Route files: reading one line by line (each job keeps its line number and text, so that the line being walked can
// be told), finding the file that a route request names, and the message of the box Rota on /auto_follow/sim_durum
// (m06 spec requirement 15). Plain C++ without Gazebo, so that tez/sim/testler/test_rota_dosyasi.py can build and try
// it on its own; tez/sim/rota.py (sim_rota --denetle) reads the files by the same rules (the tests give both the same
// lines).

#include <cctype>
#include <charconv>
#include <cmath>
#include <cstdio>
#include <filesystem>
#include <istream>
#include <sstream>
#include <string>
#include <system_error>
#include <utility>
#include <vector>

namespace tez
{
// The folder of the user's own route files, in the home folder (outside the repository, as ~/auto_follow_bloklar of
// the blocks; tasarım A4). sim_rota looks there too (tez/sim/rota.py, OWN_FOLDER).
constexpr const char *kOwnRouteFolder = "auto_follow_rotalar";
constexpr std::size_t kLineTextMax = 200; // [bytes] the text of a line in the message is cut to this

// One job of a route file, as it is written.
struct RouteLine {
	enum class Kind { Go, Turn, Wait } kind{Kind::Go};
	double x{0.0};        // Go: the point to go to [m]
	double y{0.0};
	double speed{0.0};    // Go: how fast [m/s]
	double angle{0.0};    // Turn: how far [rad], + is left
	double rate{0.0};     // Turn: how fast [rad/s]
	double duration{0.0}; // Wait: how long [s]
	std::string section;  // the section the job belongs to (empty before the first "bolum" line)
	int line{0};          // its line in the file, from 1
	std::string text;     // that line as it is written, with its note; white space at its end cut
};

// What ReadRoute makes of a file.
struct RouteFile {
	std::vector<RouteLine> jobs;
	std::vector<std::pair<std::string, std::size_t>> sections; // the "bolum" lines: name, the job they begin at
	int error_line{0};  // the line that could not be read (0: none)
	std::string error;  // why, in Turkish (empty: the whole file was read)
};

// The expected form of each word, as the error tells it.
inline std::string ExpectedForm(const std::string &_word)
{
	if (_word == "git") {
		return "git <x> <y> <hız>: üç sayı, hız 0'dan büyük [m/s]";
	}

	if (_word == "don") {
		return "don <derece> [<derece/sn>]: bir ya da iki sayı, hız 0'dan büyük";
	}

	if (_word == "bekle") {
		return "bekle <saniye>: bir sayı, 0 ya da büyük";
	}

	if (_word == "bolum") {
		return "bolum <ad>: tek kelime";
	}

	return "bilinmeyen komut \"" + _word + "\": git, don, bekle ya da bolum";
}

// A number as the route files write one: the whole word, decimal (an optional sign, digits with an optional point,
// an optional exponent), finite. False if the word is no such number. Stricter than ">>" of a stream, which takes
// "+" alone or the "3" of "3x" and leaves the rest; tez/sim/rota.py (sim_rota --denetle) has the same rule.
inline bool ParseNumber(const std::string &_word, double &_value)
{
	const char *first = _word.data();
	const char *last = first + _word.size();

	if (first != last && *first == '+') {
		++first; // from_chars takes a "-" but not a "+"

		if (first != last && *first == '-') {
			return false;
		}
	}

	if (first == last || !(std::isdigit(static_cast<unsigned char>(*first)) || *first == '.' || *first == '-')) {
		return false; // no "inf", "nan"
	}

	const auto [end, error] = std::from_chars(first, last, _value, std::chars_format::general);
	return error == std::errc() && end == last && std::isfinite(_value);
}

// A line without the white space at its start and end.
inline std::string Trimmed(const std::string &_line)
{
	const std::size_t first = _line.find_first_not_of(" \t\r");
	return first == std::string::npos ? "" : _line.substr(first, _line.find_last_not_of(" \t\r") + 1 - first);
}

// Reads a route file: one job per line; anything after a # is a note; empty lines are skipped; a UTF-8 byte order
// mark at the start (some editors write one) is skipped. A file with a line that cannot be read is not read at all:
// error_line and error tell which line and what it should look like. _default_rate: [deg/s] of "don" without a rate.
inline RouteFile ReadRoute(std::istream &_in, double _default_rate)
{
	RouteFile out;
	std::string current_section; // the last "bolum" line read: the jobs after it belong to it
	std::string line;

	for (int number = 1; std::getline(_in, line); ++number) {
		if (number == 1 && line.rfind("\xEF\xBB\xBF", 0) == 0) {
			line.erase(0, 3);
		}

		std::istringstream text(line.substr(0, line.find('#')));
		std::vector<std::string> words;

		for (std::string word; text >> word;) {
			words.push_back(word);
		}

		if (words.empty()) {
			continue; // an empty line or only a note
		}

		const std::string &word = words[0];
		const std::size_t given = words.size() - 1;
		double values[3] = {0.0, 0.0, 0.0};
		bool numbers = given <= 3;

		for (std::size_t i = 0; numbers && i < given; ++i) {
			numbers = ParseNumber(words[i + 1], values[i]);
		}

		RouteLine job;
		bool ok = false;

		if (word == "git") {
			job.kind = RouteLine::Kind::Go;
			job.x = values[0];
			job.y = values[1];
			job.speed = values[2];
			ok = given == 3 && numbers && job.speed > 0.0;

		} else if (word == "don") {
			const double rate = given == 2 ? values[1] : _default_rate;
			job.kind = RouteLine::Kind::Turn;
			job.angle = values[0] * M_PI / 180.0;
			job.rate = rate * M_PI / 180.0;
			ok = (given == 1 || given == 2) && numbers && rate > 0.0;

		} else if (word == "bekle") {
			job.kind = RouteLine::Kind::Wait;
			job.duration = values[0];
			ok = given == 1 && numbers && job.duration >= 0.0;

		} else if (word == "bolum" && given == 1) {
			// The name of a section: not a job, only a mark on the job that comes after it.
			current_section = words[1];
			out.sections.emplace_back(current_section, out.jobs.size());
			continue;
		}

		if (!ok) {
			out = RouteFile{};
			out.error_line = number;
			out.error = "satır " + std::to_string(number) + " okunamadı: " + Trimmed(line)
				    + " (beklenen: " + ExpectedForm(word) + ")";
			return out;
		}

		job.section = current_section;
		job.line = number;
		job.text = line.substr(0, line.find_last_not_of(" \t\r") + 1);
		out.jobs.push_back(job);
	}

	if (out.jobs.empty()) {
		out.error = "rotada hiç iş yok (git, don ya da bekle satırı)";
	}

	return out;
}

// Where the file of a route request is, and what to call it.
struct RouteLocation {
	std::string path;  // the file (empty: not found; error says why)
	std::string name;  // the name of the route: the name of the file without .txt
	bool own{false};   // a file of the user (not one of the repository)
	std::string error; // in Turkish
};

// The name of a route asked for by name or by path: the file name without a .txt at its end.
inline std::string RouteName(const std::string &_asked)
{
	std::string name = std::filesystem::path(_asked).filename().string();

	if (name.size() > 4 && name.compare(name.size() - 4, 4, ".txt") == 0) {
		name.erase(name.size() - 4);
	}

	return name;
}

// Finds the file of a route request (the first word of the message on /model/<actor>/rota):
//   a full path (/.../<name>.txt): that file;
//   a name: the route of the repository of that name (_repo_file: what Gazebo found for it in <route_folder>, empty
//   if none), else <_own_folder>/<name>.txt.
// The repository comes first, and a file of the user cannot have the name of a route of the repository: trials are
// kept by the name of their route (/model/<actor>/bolum, the route column of the record), and two different routes
// of one name would be compared as the same.
inline RouteLocation FindRoute(const std::string &_asked, const std::string &_repo_file, const std::string &_own_folder)
{
	RouteLocation out;
	out.name = RouteName(_asked);
	std::error_code error;

	if (_asked.find('/') != std::string::npos) {
		if (_asked.front() != '/') {
			out.error = "rota dosyası [" + _asked + "] tam yoluyla verilmeli (/ ile başlayan)";
			return out;
		}

		if (!std::filesystem::is_regular_file(_asked, error)) {
			out.error = "rota dosyası [" + _asked + "] yok";
			return out;
		}

		if (!_repo_file.empty() && !std::filesystem::equivalent(_asked, _repo_file, error)) {
			out.error = "depoda [" + out.name + "] adlı bir rota var; kendi dosyanın adını değiştir ([" + _asked
				    + "]): denemeler rotayı adıyla kaydeder, iki ayrı rota karışırdı";
			return out;
		}

		out.path = _asked;
		out.own = _repo_file.empty();
		return out;
	}

	if (!_repo_file.empty()) {
		out.path = _repo_file;
		return out;
	}

	const std::filesystem::path own = std::filesystem::path(_own_folder) / (out.name + ".txt");

	if (!_own_folder.empty() && std::filesystem::is_regular_file(own, error)) {
		out.path = own.string();
		out.own = true;
		return out;
	}

	out.error = "[" + out.name + "] adında bir rota yok (depoda ve " + (_own_folder.empty() ? std::string("~/")
		    + kOwnRouteFolder : _own_folder) + " içinde)";
	return out;
}

// _text with every byte that is not part of valid UTF-8 made a '?', and cut to at most _max bytes, not inside a
// character: the message is a protobuf string, which must be UTF-8 (a route file of an editor that writes Latin-1
// would otherwise break it).
inline std::string CleanUtf8(const std::string &_text, std::size_t _max = std::string::npos)
{
	std::string out;

	for (std::size_t i = 0; i < _text.size();) {
		const auto byte = static_cast<unsigned char>(_text[i]);
		std::size_t length = byte < 0x80 ? 1 : (byte >> 5) == 0x6 ? 2 : (byte >> 4) == 0xE ? 3 : (byte >> 3) == 0x1E ? 4 : 0;
		bool valid = length > 0 && i + length <= _text.size() && !(length == 2 && byte < 0xC2);

		for (std::size_t k = 1; valid && k < length; ++k) {
			valid = (static_cast<unsigned char>(_text[i + k]) & 0xC0) == 0x80;
		}

		const std::string piece = valid ? _text.substr(i, length) : std::string("?");

		if (out.size() + piece.size() > _max) {
			break;
		}

		out += piece;
		i += valid ? length : 1;
	}

	return out;
}

// A JSON string: in quotes, with " \ and the control characters escaped; not valid UTF-8 made valid (CleanUtf8).
inline std::string JsonString(const std::string &_text)
{
	std::string out = "\"";

	for (const char c : CleanUtf8(_text)) {
		if (c == '"' || c == '\\') {
			out += '\\';
			out += c;

		} else if (static_cast<unsigned char>(c) < 0x20) {
			char escaped[8];
			std::snprintf(escaped, sizeof(escaped), "\\u%04x", static_cast<unsigned char>(c));
			out += escaped;

		} else {
			out += c;
		}
	}

	return out + "\"";
}

// A JSON string, or null for an empty text.
inline std::string JsonStringOrNull(const std::string &_text)
{
	return _text.empty() ? "null" : JsonString(_text);
}

// What the message of the box Rota says (m06 spec, Varsayımlar: "Rota slotunun durum mesajı").
struct RouteStatus {
	double t_sim{0.0};          // [s] the time of the simulation
	std::string option{"yok"};  // the route's name, "dosya" (a file of the user), "klavye" or "yok"
	std::string path;           // the route file (empty: no route)
	std::string status{"no_data"}; // running | warning | no_data
	std::string reason;         // in Turkish (empty: null)
	std::string command;        // what moves the person: "rota", "klavye" (empty: nothing)
	std::string route;          // the name of the route being walked (empty: none)
	std::string section;        // its section (empty: before the first, or none)
	int percent{-1};            // how much of the route is done [%] (-1: null, as during the approach)
	bool approach{false};       // the person goes to where the route or the section begins
	int line{0};                // the line of the file being walked (0: null)
	std::string text;           // that line as written
	std::string job;            // git | don | bekle (empty: null)
	std::string request;        // the last route request as it came
	std::string request_result; // started | error (empty: no request yet)
	std::string request_reason; // why it was refused
};

// The message itself: one line of JSON, the keys of the status message of the boxes of the SİM row (m06 spec
// requirement 13), always all of them, in that order.
inline std::string StatusJson(const RouteStatus &_s)
{
	char time[32];
	std::snprintf(time, sizeof(time), "%.3f", _s.t_sim);
	std::string request = "null";

	if (!_s.request_result.empty()) {
		request = "{\"data\": " + JsonString(_s.request) + ", \"result\": " + JsonString(_s.request_result)
			  + ", \"reason\": " + JsonStringOrNull(_s.request_reason) + "}";
	}

	return std::string("{\"surum\": 1, \"program\": \"InsanHareket\", \"t_sim\": ") + time
	       + ", \"slot\": \"rota\", \"option\": " + JsonString(_s.option) + ", \"name\": " + JsonStringOrNull(_s.path)
	       + ", \"status\": " + JsonString(_s.status) + ", \"reason\": " + JsonStringOrNull(_s.reason)
	       + ", \"hz\": null, \"ms\": null, \"input\": {\"command\": " + JsonStringOrNull(_s.command)
	       + "}, \"output\": {\"route\": " + JsonStringOrNull(_s.route) + ", \"section\": " + JsonStringOrNull(_s.section)
	       + ", \"percent\": " + (_s.percent < 0 ? std::string("null") : std::to_string(_s.percent))
	       + ", \"approach\": " + (_s.approach ? "true" : "false")
	       + ", \"line\": " + (_s.line > 0 ? std::to_string(_s.line) : std::string("null"))
	       + ", \"text\": " + (_s.line > 0 ? JsonString(CleanUtf8(_s.text, kLineTextMax)) : std::string("null"))
	       + ", \"job\": " + JsonStringOrNull(_s.job) + ", \"request\": " + request
	       + "}, \"ayarlar\": {}, \"metrikler\": {\"window_s\": 30}, \"gercek\": false}";
}
} // namespace tez
