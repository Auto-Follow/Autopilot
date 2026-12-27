#pragma once

// Route files: reading one line by line (each job keeps its line number and text, so that the line being walked can
// be told), finding the file that a route request names, the speed chosen for the "git" lines (/model/<actor>/hiz)
// and the message of the box Rota on /auto_follow/sim_durum (m06 spec requirement 15). Plain C++ without Gazebo, so that tez/sim/testler/test_rota_dosyasi.py can build and try
// it on its own; tez/sim/rota.py (sim_rota --denetle) reads the files by the same rules (the tests give both the same
// lines).

#include <algorithm>
#include <cctype>
#include <charconv>
#include <cmath>
#include <cstdio>
#include <filesystem>
#include <istream>
#include <iterator>
#include <string>
#include <system_error>
#include <utility>
#include <vector>

namespace auto_follow
{
// The folder of the user's own route files, in the home folder (outside the repository, as ~/auto-follow-bloklar of
// the blocks; tasarım A4). sim_rota looks there too (tez/sim/rota.py, OWN_FOLDER).
constexpr const char *kOwnRouteFolder = "auto-follow-rotalar";
constexpr const char *kOldRouteFolder = "auto_follow_rotalar"; // its name until 23.12.2026: still read, after the new one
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

// What splits the words of a line: spaces and tabs only (tez/sim/rota.py, BLANKS).
constexpr const char *kBlanks = " \t";

// A line without the spaces and tabs at its start and end.
inline std::string Trimmed(const std::string &_line)
{
	const std::size_t first = _line.find_first_not_of(kBlanks);
	return first == std::string::npos ? "" : _line.substr(first, _line.find_last_not_of(kBlanks) + 1 - first);
}

// The words of a line, split at spaces and tabs.
inline std::vector<std::string> Words(const std::string &_text)
{
	std::vector<std::string> words;

	for (std::size_t start = _text.find_first_not_of(kBlanks); start != std::string::npos;
	     start = _text.find_first_not_of(kBlanks, start)) {
		const std::size_t end = _text.find_first_of(kBlanks, start);
		words.push_back(_text.substr(start, end == std::string::npos ? std::string::npos : end - start));
		start = end;
	}

	return words;
}

// Whether a text is UTF-8, as strictly as Python's codec takes it (Unicode's table 3-7: no overlong forms, no
// surrogates, nothing above U+10FFFF): rota.py reads a route file as UTF-8 if it is, else as Latin-1, and so does this.
inline bool IsUtf8(const std::string &_text)
{
	for (std::size_t i = 0; i < _text.size();) {
		const auto byte = static_cast<unsigned char>(_text[i]);
		std::size_t length = 1;
		unsigned char low = 0x80; // the bounds of the second byte
		unsigned char high = 0xBF;

		if (byte < 0x80) {
			++i;
			continue;

		} else if (byte >= 0xC2 && byte <= 0xDF) {
			length = 2;

		} else if (byte >= 0xE0 && byte <= 0xEF) {
			length = 3;
			low = byte == 0xE0 ? 0xA0 : 0x80;
			high = byte == 0xED ? 0x9F : 0xBF;

		} else if (byte >= 0xF0 && byte <= 0xF4) {
			length = 4;
			low = byte == 0xF0 ? 0x90 : 0x80;
			high = byte == 0xF4 ? 0x8F : 0xBF;

		} else {
			return false;
		}

		if (i + length > _text.size()) {
			return false;
		}

		for (std::size_t k = 1; k < length; ++k) {
			const auto next = static_cast<unsigned char>(_text[i + k]);

			if (next < (k == 1 ? low : 0x80) || next > (k == 1 ? high : 0xBF)) {
				return false;
			}
		}

		i += length;
	}

	return true;
}

// The characters of a text: UTF-8 (_utf8, valid: IsUtf8) or Latin-1 (one a byte).
inline std::vector<char32_t> Characters(const std::string &_text, bool _utf8)
{
	std::vector<char32_t> out;

	for (std::size_t i = 0; i < _text.size();) {
		const auto byte = static_cast<unsigned char>(_text[i]);
		const std::size_t length = !_utf8 || byte < 0x80 ? 1 : byte < 0xE0 ? 2 : byte < 0xF0 ? 3 : 4;
		char32_t code = length == 1 ? byte : length == 2 ? byte & 0x1F : length == 3 ? byte & 0x0F : byte & 0x07;

		for (std::size_t k = 1; k < length && i + k < _text.size(); ++k) {
			code = (code << 6) | (static_cast<unsigned char>(_text[i + k]) & 0x3F);
		}

		out.push_back(code);
		i += length;
	}

	return out;
}

// What may not be in the command part of a line (before its #), the same in tez/sim/rota.py (INVISIBLE): the
// control characters but the tab, and the spaces and marks one does not see (a no-break space comes with text copied
// from a PDF or a web page, and with AltGr+Space).
constexpr char32_t kInvisible[][2] = {
	{0x00, 0x08}, {0x0A, 0x1F}, {0x7F, 0x9F}, {0xA0, 0xA0}, {0xAD, 0xAD}, {0x1680, 0x1680}, {0x2000, 0x200F},
	{0x2028, 0x202F}, {0x205F, 0x2064}, {0x2066, 0x206F}, {0x3000, 0x3000}, {0xFEFF, 0xFEFF},
};

inline bool IsInvisible(char32_t _code)
{
	for (const auto &range : kInvisible) {
		if (_code >= range[0] && _code <= range[1]) {
			return true;
		}
	}

	return false;
}

// A line for the error: every kInvisible character as <U+XXXX> (a carriage return or a form feed would move the
// terminal's cursor, a no-break space looks like a space); rota.py, marked: the same.
inline std::string Marked(const std::string &_text, bool _utf8)
{
	std::string out;
	std::size_t i = 0;

	for (const char32_t code : Characters(_text, _utf8)) {
		const auto byte = static_cast<unsigned char>(_text[i]);
		const std::size_t length = !_utf8 || byte < 0x80 ? 1 : byte < 0xE0 ? 2 : byte < 0xF0 ? 3 : 4;

		if (IsInvisible(code)) {
			char hex[16];
			std::snprintf(hex, sizeof(hex), "<U+%04X>", static_cast<unsigned>(code));
			out += hex;

		} else {
			out += _text.substr(i, length);
		}

		i += length;
	}

	return out;
}

// Why the command part of a line cannot be read, if a character in it is one of kInvisible: its code and its name
// (rota.py, invisible: the same text). Empty if there is none.
inline std::string Invisible(const std::string &_command, bool _utf8)
{
	for (const char32_t code : Characters(_command, _utf8)) {
		if (!IsInvisible(code)) {
			continue;
		}

		const char *name = code < 0x20 || (code >= 0x7F && code <= 0x9F) ? "kontrol karakteri" : "görünmez karakter";
		const std::pair<char32_t, const char *> names[] = {
			{0x0B, "dikey sekme"}, {0x0C, "sayfa sonu"}, {0x0D, "satır başı CR"}, {0x85, "sonraki satır NEL"},
			{0xA0, "bölünmez boşluk"}, {0x200B, "sıfır genişlikli boşluk"}, {0x2028, "satır ayırıcı"},
			{0x2029, "paragraf ayırıcı"}, {0x202F, "dar bölünmez boşluk"}, {0x3000, "geniş boşluk"}, {0xFEFF, "BOM"},
		};

		for (const auto &[known, text] : names) {
			name = known == code ? text : name;
		}

		char hex[16];
		std::snprintf(hex, sizeof(hex), "U+%04X", static_cast<unsigned>(code));
		return std::string("görünmez karakter ") + hex + ", " + name + ": yerine boşluk ya da sekme yaz";
	}

	return "";
}

// Reads a route file: one job per line; anything after a # is a note; empty lines are skipped. The rules of
// tez/sim/rota.py (sim_rota --denetle; m06 spec requirement 15; testler/rota_satirlari.json gives both the same
// files): the file is UTF-8 if it is (IsUtf8), else Latin-1, and its UTF-8 byte order mark (some editors write one)
// is skipped; a line ends at a line feed only (a carriage return right before it is part of the end); the words are
// split at spaces and tabs, and any other control character or invisible space before the # (kInvisible) makes the
// line one that cannot be read. A file with a line that cannot be read is not read at all: error_line and error tell
// which line and what it should look like. _default_rate: [deg/s] of "don" without a rate.
inline RouteFile ReadRoute(std::istream &_in, double _default_rate)
{
	RouteFile out;
	std::string current_section; // the last "bolum" line read: the jobs after it belong to it
	std::string all{std::istreambuf_iterator<char>(_in), std::istreambuf_iterator<char>()};
	const bool utf8 = IsUtf8(all);

	if (utf8 && all.rfind("\xEF\xBB\xBF", 0) == 0) {
		all.erase(0, 3);
	}

	int number = 0;

	for (std::size_t start = 0; start < all.size();) {
		const std::size_t end = std::min(all.find('\n', start), all.size());
		std::string line = all.substr(start, end - start);
		start = end + 1;
		++number;

		if (!line.empty() && line.back() == '\r') {
			line.pop_back();
		}

		const std::string command = line.substr(0, line.find('#'));
		const std::string invisible = Invisible(command, utf8);

		if (!invisible.empty()) {
			out = RouteFile{};
			out.error_line = number;
			out.error = "satır " + std::to_string(number) + " okunamadı: " + Marked(Trimmed(line), utf8) + " (" + invisible
				    + ")";
			return out;
		}

		const std::vector<std::string> words = Words(command);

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
		job.text = line.substr(0, line.find_last_not_of(kBlanks) + 1);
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
//   if none), else <name>.txt in the first of _own_folders that has it (the user's own; the errors name the first).
// The repository comes first, and a file of the user cannot have the name of a route of the repository: trials are
// kept by the name of their route (/model/<actor>/bolum, the route column of the record), and two different routes
// of one name would be compared as the same.
inline RouteLocation FindRoute(const std::string &_asked, const std::string &_repo_file,
			       const std::vector<std::string> &_own_folders)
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

	for (const std::string &folder : _own_folders) {
		const std::filesystem::path own = std::filesystem::path(folder) / (out.name + ".txt");

		if (std::filesystem::is_regular_file(own, error)) {
			out.path = own.string();
			out.own = true;
			return out;
		}
	}

	out.error = "[" + out.name + "] adında bir rota yok (depoda ve " + (_own_folders.empty() ? std::string("~/")
		    + kOwnRouteFolder : _own_folders.front()) + " içinde)";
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

// The speed of the person chosen for routes (walking and running, from the interface): sent to
// /model/<name of the actor>/hiz (gz.msgs.Double, m/s), it replaces the speed of every "git" line of every route
// at once, also of the route being walked; "don" and "bekle" stay, and so does the approach (it is not part of the
// route). 0 gives the routes their own speeds back. It stays until another one comes (a new simulation starts with 0).
// tez/sim/sim_ortak.py has the same numbers (CHOSEN_SPEED_MIN, CHOSEN_SPEED_MAX).
constexpr double kChosenSpeedMin = 0.3; // [m/s] a slow walk
constexpr double kChosenSpeedMax = 6.0; // [m/s] the fastest run of the plugin (kMaxSpeed)

struct SpeedChoice {
	bool ok{false};
	double speed{0.0};  // [m/s] 0: the routes' own speeds
	std::string error;  // why it was refused, in Turkish
};

// A speed asked for on /model/<name of the actor>/hiz: 0, or one from kChosenSpeedMin to kChosenSpeedMax. Anything
// else (and a number that is not finite) is refused: the speed in force stays.
inline SpeedChoice ChooseSpeed(double _asked)
{
	if (std::isfinite(_asked) && (_asked == 0.0 || (_asked >= kChosenSpeedMin && _asked <= kChosenSpeedMax))) {
		return {true, _asked, ""};
	}

	char asked[32];
	std::snprintf(asked, sizeof(asked), "%g", _asked);
	return {false, 0.0, std::string("hız ") + asked + " m/s kullanılmadı: 0 (rotadaki gibi) ya da 0,3–6 m/s olmalı"};
}

// The speed a "git" job is walked at [m/s]: the chosen one (_chosen > 0), else the one of its line. The approach (the
// run to where a route begins, not a line of it) keeps its own.
inline double JobSpeed(double _line_speed, double _chosen, bool _approach)
{
	return _approach || _chosen <= 0.0 ? _line_speed : _chosen;
}

// The percent of a route shown (the box Rota, /model/<name of the actor>/bolum): it never goes back, and a new speed
// does not make it jump. The share of the route done weighs the jobs by their expected times at the speed in force
// (InsanHareket::RoutePercent), so a new speed weighs them anew and the share jumps: forward for a faster person (the
// rest weighs less), back for a slower one. Instead the percent shown when the speed changed is kept and only the
// rest of the route is weighed anew:
//     shown = from + (100 - from) * (done - done_from) / (1 - done_from)
// (from: the percent shown then; done_from: the share done then, at the new speed). Without a new speed it is
// 100 * the share done. It never falls below what it showed (the share of a "git" can fall a little when the person
// leaves the straight line in a corner). A new route starts it again (Reset).
class RoutePercentShown
{
public:
	// _done: the share of the route done (0-1) at _speed, the speed in force; the percent to show
	double Show(double _done, double _speed)
	{
		const double done = std::clamp(_done, 0.0, 1.0);

		if (!_started) {
			_started = true;
			_speed_at = _speed;

		} else if (_speed != _speed_at) {
			_speed_at = _speed;
			_from = _shown;
			_done_from = done;
		}

		const double rest = 1.0 - _done_from;
		const double percent = rest > 0.0 ? _from + (100.0 - _from) * (done - _done_from) / rest : 100.0;
		_shown = std::max(_shown, std::clamp(percent, 0.0, 100.0));
		return _shown;
	}

	void Reset() { *this = RoutePercentShown(); }

private:
	bool _started{false};
	double _speed_at{0.0};  // [m/s] the speed in force the weights are of
	double _from{0.0};      // [%] shown when the speed changed last
	double _done_from{0.0}; // the share done then, at the speed in force
	double _shown{0.0};     // [%] shown last
};

// How far into its section a route starts: the third word of a request, a whole percent 0-99 ("" = its beginning).
// -1: something else.
inline int StartPercent(const std::string &_word)
{
	if (_word.empty()) {
		return 0;
	}

	if (_word.size() > 2 || _word.find_first_not_of("0123456789") != std::string::npos) {
		return -1;
	}

	return std::stoi(_word);
}

// Where a share (0-1) of a row of jobs is, by the time each is expected to take: the job and how much of it is done.
struct JobPoint {
	std::size_t job{0};
	double share{0.0};
};

inline JobPoint PointOf(const std::vector<double> &_expected, double _share)
{
	double left = 0.0; // [s] to the point

	for (const double expected : _expected) {
		left += expected * _share;
	}

	for (std::size_t i = 0; i < _expected.size(); ++i) {
		if (left < _expected[i]) {
			return {i, left / _expected[i]};
		}

		left -= _expected[i];
	}

	return {};
}

// How long the jobs of a route take and how much of that is done [s]: of the whole route and of the section being walked.
struct RouteTimes {
	double total{0.0};
	double done{0.0};
	double section_total{0.0};
	double section_done{0.0};
};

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
	int section_percent{-1};    // ... and of the section (-1: null)
	int remaining_s{-1};        // [s] to the end of the route at the speed in force; the approach is not in it (-1: null)
	bool approach{false};       // the person goes to where the route or the section begins
	int line{0};                // the line of the file being walked (0: null)
	std::string text;           // that line as written
	std::string job;            // git | don | bekle (empty: null)
	std::string request;        // the last route request as it came
	std::string request_result; // started | error (empty: no request yet)
	std::string request_reason; // why it was refused
	double chosen_speed{0.0};   // [m/s] the speed chosen for the "git" lines (0: the route's own; ChooseSpeed)
};

// How long a refused route request is a warning of the box Rota while a route or the keyboard still moves the
// person [s of real time] (m06 spec, Varsayımlar: "Rota slotunun durum mesajı").
constexpr double kRefusedWarnS = 10.0;

// The box after the last route request was refused. _open: nothing has moved the person since (no route started,
// no keyboard command, the route walked then did not end); _age_s: [s] since the refusal. A warning with its reason
// while nothing moves the person, or for kRefusedWarnS while a route or the keyboard does; then the box tells what
// moves the person, and the refusal stays in output.request.
inline void ShowRefusal(RouteStatus &_s, bool _open, double _age_s)
{
	if (!_open || _s.request_result != "error" || (_s.status == "running" && _age_s > kRefusedWarnS)) {
		return;
	}

	_s.status = "warning";
	_s.reason = _s.request_reason;
}

// The message itself: one line of JSON, the keys of the status message of the boxes of the SİM row (m06 spec
// requirement 13), always all of them, in that order. ayarlar.secilen_hiz_m_s: the chosen speed in force, null for
// the route's own (the record notes when it changed, the interface shows it).
inline std::string StatusJson(const RouteStatus &_s)
{
	char time[32];
	std::snprintf(time, sizeof(time), "%.3f", _s.t_sim);
	char speed[32] = "null";

	if (_s.chosen_speed > 0.0) {
		std::snprintf(speed, sizeof(speed), "%.6g", _s.chosen_speed);
	}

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
	       + ", \"section_percent\": " + (_s.section_percent < 0 ? std::string("null") : std::to_string(_s.section_percent))
	       + ", \"remaining_s\": " + (_s.remaining_s < 0 ? std::string("null") : std::to_string(_s.remaining_s))
	       + ", \"approach\": " + (_s.approach ? "true" : "false")
	       + ", \"line\": " + (_s.line > 0 ? std::to_string(_s.line) : std::string("null"))
	       + ", \"text\": " + (_s.line > 0 ? JsonString(CleanUtf8(_s.text, kLineTextMax)) : std::string("null"))
	       + ", \"job\": " + JsonStringOrNull(_s.job) + ", \"request\": " + request
	       + "}, \"ayarlar\": {\"secilen_hiz_m_s\": " + speed + "}, \"metrikler\": {\"window_s\": 30}, \"gercek\": false}";
}
} // namespace auto_follow
