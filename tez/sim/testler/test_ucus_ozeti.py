"""The summary of a real flight (ucus_ozeti.py). The ULogs are real files, written message by message with sahte's
FakeUlog and read by pyulog; the Pi's records are lines of insan_tespiti's format (Vision, branch m10)."""

import json
import math
import struct
import sys

import pytest

import sahte
import ucus_ozeti as uo

STATUS = [("uint64_t", "timestamp"), ("uint8_t", "nav_state"), ("uint8_t", "nav_state_user_intention"),
          ("uint8_t", "arming_state"), ("bool", "failsafe")]  # fmt: skip
POSITION = [*sahte.PX4_FIELDS["vehicle_local_position"], ("float", "heading")]
LAND = [("uint64_t", "timestamp"), ("bool", "landed")]
COMMAND = [("uint64_t", "timestamp"), ("double", "param5"), ("double", "param6"),
           *(("float", f"param{i}") for i in (1, 2, 3, 4, 7)), ("uint32_t", "command"), ("uint8_t", "source_system"),
           ("uint16_t", "source_component")]  # fmt: skip
ACTION = [("uint64_t", "timestamp"), ("uint8_t", "action"), ("uint8_t", "source"), ("uint8_t", "mode")]
POSITION_MODE, HOLD, FOLLOW, RETURN = 2, 4, 23, 5
SHIFT = 731.25  # [s] the Pi's clock is ahead of the Pixhawk's by this


def us(t):
    return round(t * 1e6)


def said(t, text, level="4"):
    """A message PX4 logged (ULog "L")."""
    return sahte.ulog_message("L", level.encode() + struct.pack("<Q", us(t)) + text.encode())


def direction(t):
    """The unit vector the Pi sent at t: ahead and down, slowly turning, so that no two are the same."""
    yaw, down = 0.1 * math.sin(0.7 * t), math.radians(35 + 0.05 * t)
    v = (math.cos(down) * math.cos(yaw), math.cos(down) * math.sin(yaw), math.sin(down))
    return [round(x, 6) for x in v]


def flight(
    path, modes, extra=(), lost=(), check=6, follow=True, first=100.0, last=140.0, landed_until=102.0, **parameters
):
    """A ULog of first ... last s: modes = [(t, nav_state, failsafe, intention)]; lost = [(a, b)]: KAYIP_BEKLE there;
    extra = messages put at the end. The person is 12 m away, 1 m further than wanted."""
    log = sahte.FakeUlog(us(first)).topic("vehicle_status", STATUS).topic("vehicle_local_position", POSITION)
    log.topic("vehicle_land_detected", LAND).topic("vehicle_command", COMMAND).topic("action_request", ACTION)
    if follow:
        log.topic("auto_follow_status")
    log.header(MAV_SYS_ID=1, AF_VEL_MAX=2.0, **parameters)
    refused = no_target = accepted = 0
    for i in range(round((last - first) * 50)):
        t = first + i / 50
        mode = [m for m in modes if m[0] <= t + 1e-9][-1]
        if i % 5 == 0 or any(abs(m[0] - t) < 1e-9 for m in modes):
            log.data("vehicle_status", timestamp=us(t), nav_state=mode[1], failsafe=mode[2],
                     nav_state_user_intention=mode[3], arming_state=2)  # fmt: skip
        if i % 5 == 0:
            z = 0.3 if t < landed_until else -9.7
            log.data("vehicle_local_position", timestamp=us(t), x=1.0, y=2.0, z=z, vx=0.6, vy=0.8, vz=0.0,
                     xy_valid=True, heading=0.0)  # fmt: skip
            log.data("vehicle_land_detected", timestamp=us(t), landed=t < landed_until)
        if follow:
            active = mode[1] == FOLLOW
            gone = any(a <= t < b for a, b in lost)
            accepted, no_target = accepted + (not gone), no_target + (gone and check == 6)
            refused += gone and check == 5
            los = direction(t)
            log.data("auto_follow_status", timestamp=us(t), mode_active=active, mode_nav_state=FOLLOW,
                     state=(2 if gone else 1) if active else 0, check_result=check if gone else 0,
                     los_timestamp=us(t - 0.002), los_age=40.0, los_frd=los, los_ned=los, los_target=not gone,
                     accept_count=accepted, no_target_count=no_target, reject_age_count=refused, latency=60.0,
                     range_est=12.0, range_desired=11.0, vel_cmd=[0.6, 0.8], vel_cmd_law=[3.0, 0.0])  # fmt: skip
    log.messages += extra
    # as in a file of PX4: every format and parameter first, then the subscriptions, then the data
    log.messages.sort(key=lambda m: {ord("A"): 1, ord("D"): 2, ord("L"): 2}.get(m[2], 0))
    header = sahte.ULOG_MAGIC + b"\x01" + struct.pack("<Q", us(first))
    path.write_bytes(header + b"".join(log.messages))
    return path


def command(t, number, system, param1=0.0):
    fields = {"timestamp": us(t), "command": number, "source_system": system, "source_component": 1, "param1": param1}
    return ("vehicle_command", fields)


def pi_record(path, first=90.0, last=145.0, lost=(), end=True, version=2, vector=direction, cut=""):
    """insan_tespiti's record on the Pi's clock: 30 frames a second, a person in each but in lost = [(a, b)]. The frame
    of a sample the Pixhawk logged at t was taken 42 ms earlier (los_age and the arrival, as flight() writes them)."""
    rows = [{"tur": "baslik", "bicim_surumu": version, "model": {"ad": "yolov8n"},
             "donusum": {"ana_boyut": [1920, 1080]},
             "baslangic_duvar_saati": "2026-12-29T14:00:00.000+03:00"}]  # fmt: skip
    for i in range(round((last - first) * 50)):
        t = first + i / 50
        gone = any(a <= t < b for a, b in lost)
        person = {"x1": 900.0, "y1": 400.0, "x2": 960.0, "y2": 560.0, "cx": 930.0, "cy": 480.0, "conf": 0.8}
        rows.append({"tur": "kare", "kare_no": i + 1, "sensor_ts_ns": round((t - 0.042 + SHIFT) * 1e9),
                     "sureler_ms": {"cikarim": 10.0}, "sensorden_frd_ms": None if gone else 43.0,
                     "insanlar": [] if gone else [person],
                     "secilen": None if gone else {"sira": 0, "govde": vector(t), "aci_der": {}}})  # fmt: skip
    rows += [{"tur": "bitis", "sebep": "SIGINT"}] if end else []
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n" + cut, encoding="utf-8")
    return path


STAY = [(100.0, POSITION_MODE, False, POSITION_MODE)]
ONE_FOLLOW = [*STAY, (110.0, FOLLOW, False, FOLLOW), (130.0, POSITION_MODE, False, POSITION_MODE)]


def test_a_flight_without_the_follow_mode_has_the_flight_and_says_so(tmp_path):
    s = uo.summarize(uo.read_flight(flight(tmp_path / "log.ulg", STAY, follow=False)))
    assert s["takip"] is None and s["takipler"] == [] and s["pi"] is None and s["uyarilar"] == []
    assert s["ucus"]["en_yuksek_m"] == pytest.approx(10.0, abs=0.01)  # from the ground it left, not PX4's origin
    assert s["ucus"]["havada_s"] == pytest.approx(38.0, abs=0.2)
    text = uo.text_report(s)
    assert "AUTO FOLLOW hiç açılmamış" in text and "ölçülemeyenler" in text


def test_a_log_that_begins_in_the_air_has_its_height_from_px4s_origin(tmp_path):
    s = uo.summarize(uo.read_flight(flight(tmp_path / "log.ulg", STAY, landed_until=0.0)))
    assert s["ucus"]["en_yuksek_m"] == pytest.approx(9.7, abs=0.01)


def test_a_follow_is_measured_and_the_losses_have_their_reason(tmp_path):
    log = flight(tmp_path / "log.ulg", ONE_FOLLOW, lost=[(115.0, 116.0), (120.0, 122.0)])
    s = uo.summarize(uo.read_flight(log))
    follow = s["takip"]
    assert len(s["takipler"]) == 1 and s["takipler"][0]["basi_s"] == 110.0
    assert follow["sure_s"] == pytest.approx(20.0, abs=0.05)
    assert follow["durum_takip_yuzde"] == pytest.approx(85.0, abs=0.3)
    assert follow["kayip_bekle_girisi"] == 2 and follow["en_uzun_kayip_bekle_s"] == pytest.approx(2.0, abs=0.05)
    assert follow["kayip_nedenleri"] == {uo.CHECKS[6]: 2} and follow["reddedilen_mesaj"] == {}
    assert follow["uzaklik_ortanca_m_kestirim"] == 12.0 and follow["uzaklik_hatasi_ortanca_m_kestirim"] == 1.0
    assert follow["istenen_hiz_ortanca_m_s"] == pytest.approx(1.0) and follow["hiz_kirpma_yuzde"] == 100.0
    assert 0 < follow["yon_hatasi_mutlak_ortalama_derece_kestirim"] < 6
    # what needs the person's true place is not there, not even empty
    assert not set(uo.NEEDS_TRUTH) & set(follow)


def test_refused_samples_are_counted_by_their_reason(tmp_path):
    s = uo.summarize(uo.read_flight(flight(tmp_path / "log.ulg", ONE_FOLLOW, lost=[(115.0, 116.0)], check=5)))
    assert s["takip"]["reddedilen_mesaj"] == {uo.CHECKS[5]: 50}
    assert "mesaj bayat (AF_DATA_TOUT): 1" in uo.text_report(s)


def test_two_follows_are_added_up_without_what_was_between_them(tmp_path):
    modes = [*ONE_FOLLOW, (134.0, FOLLOW, False, FOLLOW)]
    s = uo.summarize(
        uo.read_flight(flight(tmp_path / "log.ulg", modes, lost=[(112.0, 113.0), (131.0, 133.0), (135.0, 136.0)]))
    )
    assert [f["cikis"] for f in s["takipler"]][1] == "günlük bitti"
    assert s["takip"]["sure_s"] == pytest.approx(26.0, abs=0.1)
    assert s["takip"]["kayip_bekle_girisi"] == 2
    assert s["takip"]["hedef_yok_mesaji"] == 100  # not the 100 of 131-133 s, in Position
    assert "2. takip" in uo.text_report(s)


@pytest.mark.parametrize(
    ("change", "data", "messages", "reason"),
    [
        ((130.0, POSITION_MODE, False, POSITION_MODE), [], [said(129.98, f"[commander] {uo.STICKS_TEXT}\t", "6")],
         "kumanda: pilot stickleri oynattı"),
        ((130.0, POSITION_MODE, False, POSITION_MODE), [("action_request", {"timestamp": us(129.98), "action": 5})], [],
         "kumanda: mod anahtarı"),
        ((130.0, HOLD, False, HOLD), [command(129.98, 176, 255)], [], "yer istasyonu (sistem 255)"),
        ((130.0, HOLD, False, HOLD), [command(129.98, 176, 1)], [], "PX4'ün komut satırı"),
        ((130.0, HOLD, False, HOLD), [command(129.98, 100001, 1, 4.0)], [], "takip modu istedi"),
        ((130.0, RETURN, True, FOLLOW), [], [said(129.9, "[health_and_arming_checks] Low battery\t")],
         "PX4 failsafe: Low battery"),
        # a ground station that only asks for a message has not changed the mode
        ((130.0, HOLD, False, HOLD), [command(129.98, 512, 255)], [], "PX4 kendisi (dışarıdan istek yok)"),
    ],
)  # fmt: skip
def test_who_ended_the_follow(change, data, messages, reason, tmp_path):
    modes = [*STAY, (110.0, FOLLOW, False, FOLLOW), change]
    fake = sahte.FakeUlog().topic("vehicle_status", STATUS).topic("vehicle_local_position", POSITION)
    fake.topic("vehicle_land_detected", LAND).topic("vehicle_command", COMMAND).topic("action_request", ACTION)
    before = len(fake.messages)
    for topic, fields in data:
        fake.data(topic, **fields)
    log = flight(tmp_path / "log.ulg", modes, extra=[*fake.messages[before:], *messages])
    s = uo.summarize(uo.read_flight(log))
    assert s["takipler"][0]["cikis"].endswith(f" · {reason}")


def test_a_failsafe_that_ends_goes_back_to_the_chosen_mode(tmp_path):
    modes = [*STAY, (120.0, HOLD, True, POSITION_MODE), (125.0, POSITION_MODE, False, POSITION_MODE)]
    changes = uo.mode_changes(uo.read_flight(flight(tmp_path / "log.ulg", modes)))
    assert [c["neden"] for c in changes] == [
        "günlüğün başında",
        "PX4 failsafe",
        "PX4 failsafe bitti, seçili moda döndü",
    ]


FLAGS = [("uint64_t", "timestamp"), ("bool", "manual_control_signal_lost"), ("bool", "geofence_breached"),
         ("uint8_t", "battery_warning")]  # fmt: skip


def with_flags(rows):
    """failsafe_flags' messages for flight(extra=...), which has six topics before it."""
    fake = sahte.FakeUlog()
    fake.ids = {f"topic {i}": (i, []) for i in range(6)}
    fake.topic("failsafe_flags", FLAGS)
    for t, values in rows:
        fake.data("failsafe_flags", timestamp=us(t), **values)
    return fake.messages


def test_the_cause_of_a_failsafe_is_its_flag_not_the_sound_px4_plays(tmp_path):
    """Seen in the pilot's rehearsal (spec m25): the last message before it was the alarm tone's name. RC lost: Hold
    for COM_FAIL_ACT_T, then Return; both have the same cause."""
    modes = [*STAY, (110.0, FOLLOW, False, FOLLOW), (120.0, HOLD, True, FOLLOW), (125.0, RETURN, True, FOLLOW),
             (130.0, POSITION_MODE, False, POSITION_MODE)]  # fmt: skip
    flags = with_flags([(100.0, {}), (119.98, {"manual_control_signal_lost": True}), (128.0, {})])
    extra = [*flags, said(119.99, "[tone_alarm] battery warning (fast)")]
    changes = uo.mode_changes(uo.read_flight(flight(tmp_path / "log.ulg", modes, extra=extra)))
    assert [c["neden"] for c in changes[2:]] == [
        "PX4 failsafe: kumanda sinyali kesildi",
        "PX4 failsafe: kumanda sinyali kesildi",
        "kumanda: pilot stickleri oynattı",  # another mode than the one chosen before: PX4 wrote no message for it
    ]


def test_the_two_clocks_are_matched_by_the_directions(tmp_path):
    log = flight(tmp_path / "log.ulg", ONE_FOLLOW, lost=[(115.0, 117.0)])
    s = uo.summarize(
        uo.read_flight(log), uo.read_pi(pi_record(tmp_path / "o.jsonl", lost=[(91.0, 109.0), (115.0, 117.0)]))
    )
    pi = s["pi"]
    assert pi["saat"]["fark_s"] == pytest.approx(-SHIFT, abs=1e-3)
    assert s["uyarilar"] == []
    assert pi["kayit"]["kisi_bulunan_kare_yuzde"] == pytest.approx(100 * 35 / 55, abs=0.3)
    follow = pi["takipler"][0]  # not the 18 s on the ground before it
    assert follow["kisi_bulunan_kare_yuzde"] == pytest.approx(90.0, abs=0.3)
    assert follow["bulunamama_sayisi"] == 1 and follow["en_uzun_bulunamama_s"] == pytest.approx(2.0, abs=0.05)
    assert follow["kutu_yuksekligi_ortanca_px"] == 160.0 and follow["kare_hizi_hz"] == pytest.approx(50.0, abs=0.1)
    assert "İki saat eşlendi" in uo.text_report(s)


@pytest.mark.parametrize("vector", [lambda t: direction(t + 500), lambda t: [0.8, 0.0, 0.6]])
def test_the_record_of_another_flight_or_of_a_still_person_is_not_matched(vector, tmp_path):
    log = flight(tmp_path / "log.ulg", ONE_FOLLOW)
    s = uo.summarize(uo.read_flight(log), uo.read_pi(pi_record(tmp_path / "o.jsonl", vector=vector)))
    assert s["pi"]["saat"] is None and s["pi"]["takipler"] == []
    assert any("eşlenemedi" in w for w in s["uyarilar"])
    assert "Bütün kayıt" in uo.text_report(s)


def test_a_pi_record_cut_by_a_power_loss_is_read_to_its_last_whole_line(tmp_path):
    record = uo.read_pi(pi_record(tmp_path / "o.jsonl", end=False, cut='{"tur":"kare","kare_no":99,"sens'))
    assert len(record.frames) == 2750
    assert len(record.warnings) == 1 and "yarıda kesilmiş" in record.warnings[0]


def test_skipped_frames_and_a_box_at_the_edge_are_counted(tmp_path):
    frames = uo.read_pi(pi_record(tmp_path / "o.jsonl")).frames
    frames.loc[:99, "x1"] = 0.5
    fewer = frames.drop(index=range(200, 210))
    m = uo.pi_metrics(fewer, (1920, 1080))
    assert m["atlanan_kare"] == 10 and m["en_uzun_kare_araligi_s"] == pytest.approx(0.22, abs=1e-3)
    assert m["kutu_kenarda_yuzde"] == pytest.approx(100 * 100 / 2740)


def test_format_1_has_no_choice_the_surest_person_is_taken():
    low, high = ({"x1": x, "y1": 0.0, "x2": x + 10, "y2": 20.0, "conf": c} for x, c in ((5.0, 0.4), (50.0, 0.9)))
    row = uo.frame_row({"tur": "kare", "sensor_ts_ns": 2_000_000_000, "insanlar": [low, high]})
    assert row["t"] == 2.0 and row["people"] == 2 and row["confidence"] == 0.9 and row["x1"] == 50.0 and "x" not in row


@pytest.mark.parametrize(
    ("name", "content", "says"),
    [("bos.ulg", b"", "okunamadı"), ("bozuk.ulg", b"ULog\x01\x12\x35\x01" + b"\0" * 8, "günlükte yok"),
     ("yok.ulg", None, "yok"), ("video.ulg", b"RIFFxxxx" * 9, "okunamadı")],
)  # fmt: skip
def test_a_file_that_is_no_ulog_is_told(name, content, says, tmp_path, monkeypatch):
    path = tmp_path / name
    if content is not None:
        path.write_bytes(content)
    lines = []
    monkeypatch.setattr(sys, "argv", ["ucus_ozeti", str(path)])
    assert uo.main(lambda text, **_: lines.append(text)) == 1
    assert lines[0].startswith("HATA: ") and name in lines[0] and says in lines[0]
    assert not list(tmp_path.glob("*_ozet.*"))


@pytest.mark.parametrize(
    ("text", "says"),
    [("", "'baslik' yok"), ("bu bir metin\n", "'baslik' yok"),
     ('{"tur":"baslik","bicim_surumu":7}\n', "biçim sürümü 7"),
     ('{"tur":"baslik","bicim_surumu":2}\n', "işlenmiş kare yok")],
)  # fmt: skip
def test_a_pi_record_of_another_kind_is_refused_with_the_reason(text, says, tmp_path):
    path = tmp_path / "o.jsonl"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=says):
        uo.read_pi(path)


def test_the_summary_is_written_beside_the_log_and_the_records_stay_as_they_are(tmp_path, monkeypatch):
    log, pi = flight(tmp_path / "log_7.ulg", ONE_FOLLOW), pi_record(tmp_path / "oturum_0007.jsonl")
    before = log.read_bytes(), pi.read_bytes()
    monkeypatch.setattr(sys, "argv", ["ucus_ozeti", str(log), str(pi)])
    lines = []
    assert uo.main(lambda text, **_: lines.append(text)) == 0
    assert (log.read_bytes(), pi.read_bytes()) == before
    assert (tmp_path / "log_7_ozet.txt").read_text(encoding="utf-8") == lines[0]
    data = json.loads((tmp_path / "log_7_ozet.json").read_text(encoding="utf-8"))
    assert data["takip"]["sure_s"] == pytest.approx(20.0, abs=0.05) and data["parametreler"] == {"AF_VEL_MAX": 2.0}
