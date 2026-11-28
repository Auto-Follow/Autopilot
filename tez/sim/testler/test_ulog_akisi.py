"""ulog_akisi.py: PX4's live ULog over MAVLink, from the bytes of the UDP datagrams to the values of a topic (the
PX4 bridge, m06 spec requirement 14). The streams are made up (sahte.FakeUlog); no PX4, no Kurt's module."""

import math
import struct

import pytest
from pymavlink import mavutil  # MAVLink 2: conftest.py sets MAVLINK20 before any test imports pymavlink

import ulog_akisi
from sahte import AUTO_FOLLOW_FIELDS, PX4_FIELDS, FakeUlog, chunk_frame, ulog_format, ulog_subscription
from ulog_akisi import Chunk, Stream


def mav() -> object:
    return mavutil.mavlink.MAVLink(None, srcSystem=1, srcComponent=1)


def feed(stream: Stream, chunks: list, skip: set[int] = frozenset()) -> None:
    for i, (acked, sequence, offset, data) in enumerate(chunks):
        if i not in skip:
            stream.add(Chunk(acked, sequence, offset, data))


def recording(wanted: dict) -> tuple[Stream, list]:
    got: list = []
    return Stream(wanted, lambda topic, values: got.append((topic, values))), got


def stream_with_samples(n: int = 30) -> FakeUlog:
    ulog = FakeUlog(start_us=48_500_000).topic("auto_follow_status").topic("vehicle_attitude")
    ulog.header(AF_VEL_MAX=5.0, AF_K_FF=1.0, SDLOG_MODE=0)
    for i in range(n):
        t = 50_000_000 + 20_000 * i
        ulog.data("vehicle_attitude", timestamp=t, q=[1.0, 0.0, 0.0, 0.0])
        ulog.data("auto_follow_status", timestamp=t, state=1, accept_count=100 + i, los_frd=[0.8, 0.0, 0.6],
                  mode_active=True, vel_cmd=[1.5, -0.25])  # fmt: skip
    return ulog


# --- frames ---------------------------------------------------------------------------------------------------------


def test_the_chunks_are_unpacked_and_the_other_frames_given_as_they_are():
    m = mav()
    plain = chunk_frame(m, False, 7, 255, b"\x01\x02" + bytes(200))  # zeros at the end: MAVLink 2 cuts them
    acked = chunk_frame(m, True, 8, 3, b"abcdef")
    beat = m.heartbeat_encode(2, 12, 0, 0, 0).pack(m)
    out = list(ulog_akisi.frames(b"\x00\x55" + plain + beat + acked))
    assert out[0] == Chunk(False, 7, 255, b"\x01\x02" + bytes(200))
    assert out[1] == beat
    assert out[2] == Chunk(True, 8, 3, b"abcdef")
    assert len(out) == 3
    assert len(plain) < 12 + 255  # the frame really was cut


def test_a_signed_frame_is_skipped_whole():
    m = mav()
    beat = bytearray(m.heartbeat_encode(2, 12, 0, 0, 0).pack(m))
    beat[2] |= 1  # incompat flag "signed": 13 bytes of signature after the CRC
    signed = bytes(beat) + bytes(13)
    out = list(ulog_akisi.frames(signed + chunk_frame(m, False, 1, 0, b"x")))
    assert out == [signed, Chunk(False, 1, 0, b"x")]


# --- Stream ---------------------------------------------------------------------------------------------------------


def test_a_stream_gives_the_header_time_the_parameters_and_every_sample_of_the_wanted_topics():
    stream, got = recording({"auto_follow_status": None})
    feed(stream, stream_with_samples().chunks())
    assert stream.started_us == 48_500_000
    assert stream.parameters == {"AF_VEL_MAX": 5.0, "AF_K_FF": 1.0, "SDLOG_MODE": 0}
    assert [topic for topic, _ in got] == ["auto_follow_status"] * 30
    first = got[0][1]
    assert first["timestamp"] == 50_000_000
    assert first["los_frd"] == pytest.approx([0.8, 0.0, 0.6])
    assert first["vel_cmd"] == pytest.approx([1.5, -0.25])
    assert first["mode_active"] is True and first["state"] == 1 and first["accept_count"] == 100
    assert math.isnan(first["range_est"])
    assert "_padding0" not in first
    assert {name for _, name in AUTO_FOLLOW_FIELDS if not name.startswith("_")} == set(first)
    assert stream.first_data_us == 50_000_000
    assert stream.missing == 0 and stream.gaps == 0
    assert stream.header_done


def test_only_the_wanted_fields_are_decoded():
    stream, got = recording({"vehicle_attitude": {"timestamp", "q"}})
    feed(stream, stream_with_samples(3).chunks())
    assert [values for _, values in got] == [
        {"timestamp": 50_000_000 + 20_000 * i, "q": [1.0, 0.0, 0.0, 0.0]} for i in range(3)
    ]


def test_the_header_is_done_with_the_first_plain_chunk():
    stream, _ = recording({})
    chunks = stream_with_samples().chunks()
    acked = [c for c in chunks if c[0]]
    feed(stream, acked)
    assert not stream.header_done and stream.header_chunks == len(acked)
    feed(stream, [c for c in chunks if not c[0]][:1])
    assert stream.header_done


def test_after_a_gap_the_next_message_is_found_again():
    stream, got = recording({"auto_follow_status": None})
    chunks = stream_with_samples(60).chunks()
    data = [i for i, c in enumerate(chunks) if not c[0]]
    lost = data[5]
    feed(stream, chunks, skip={lost})
    assert stream.missing == 1 and stream.gaps == 1
    counts = [values["accept_count"] for _, values in got]
    assert counts == sorted(counts)
    assert 50 < len(counts) < 60  # the samples in and around the lost chunk are lost, the others are not
    assert len(set(counts)) == len(counts)


def test_a_chunk_where_no_message_begins_is_skipped_after_a_gap():
    stream, got = recording({"auto_follow_status": None})
    ulog = FakeUlog().topic("auto_follow_status", AUTO_FOLLOW_FIELDS + [("uint8_t[600]", "big")]).header()
    for i in range(4):
        ulog.data("auto_follow_status", timestamp=i, accept_count=i)
    chunks = ulog.chunks()
    data = [i for i, c in enumerate(chunks) if not c[0]]
    without_start = [i for i in data if chunks[i][2] == 255]
    assert without_start  # a message of ~780 bytes: chunks in which none begins
    feed(stream, chunks, skip={without_start[0] - 1})
    assert [values["accept_count"] for _, values in got] == [i for i in range(4) if i >= 1]


def test_a_chunk_sent_again_or_late_is_not_used_twice():
    stream, got = recording({"auto_follow_status": None})
    chunks = stream_with_samples(5).chunks()
    again = [chunks[0], *chunks[:3], chunks[1], *chunks[3:]]
    feed(stream, again)
    assert stream.again == 2 and stream.missing == 0
    assert len(got) == 5


def test_a_stream_must_begin_with_the_file_header():
    stream, got = recording({"auto_follow_status": None})
    chunks = stream_with_samples().chunks()
    feed(stream, chunks[1:])  # joined in the middle (an old stream): nothing
    assert stream.started_us is None and got == []


def test_a_nested_format_is_skipped_by_its_size():
    stream, got = recording({"outer": None})
    ulog = FakeUlog()
    ulog.messages.append(ulog_format("inner", [("uint32_t", "a"), ("float[2]", "b")]))
    ulog.topic("outer", [("uint64_t", "timestamp"), ("inner[2]", "parts"), ("float", "after")]).header()
    body = struct.pack("<H", 0) + struct.pack("<Q", 5) + bytes(24) + struct.pack("<f", 2.5)
    ulog.messages.append(struct.pack("<HB", len(body), ord("D")) + body)
    feed(stream, ulog.chunks())
    assert got == [("outer", {"timestamp": 5, "after": 2.5})]


def test_a_topic_whose_format_is_not_known_is_told():
    stream, _ = recording({"outer": None})
    ulog = FakeUlog().topic("outer", [("uint64_t", "timestamp"), ("missing", "part")]).header()
    feed(stream, ulog.chunks())
    assert stream.problems == ["outer: iç içe biçim missing bilinmiyor"]


def test_a_second_instance_of_a_topic_is_not_decoded():
    stream, _ = recording({"vehicle_attitude": None})
    ulog = FakeUlog()
    ulog.messages.append(ulog_format("vehicle_attitude", PX4_FIELDS["vehicle_attitude"]))
    ulog.messages.append(ulog_subscription(0, "vehicle_attitude", multi_id=1))
    ulog.header()
    feed(stream, ulog.chunks())
    assert stream.topics == {}


def test_a_new_header_in_the_middle_of_a_stream_begins_it_again():
    """sim_kayit starts PX4's logger again; the new logger handles the last commands of vehicle_command again (the
    bridge's LOGGING_START among them) and sends a new header on the same link without being asked (seen 28.11)."""
    stream, got = recording({"auto_follow_status": None})
    first = stream_with_samples(5).chunks()
    second = FakeUlog(start_us=60_000_000).topic("vehicle_attitude").topic("auto_follow_status").header(AF_K_FF=0.5)
    for i in range(5):
        second.data("auto_follow_status", timestamp=61_000_000 + i, accept_count=900 + i)
    feed(stream, first)
    feed(stream, [first[0]])  # the first chunk of this stream sent again (a late ack): not a new stream
    assert stream.restarts == 0
    feed(stream, second.chunks(first_sequence=first[-1][1] + 1))
    assert stream.restarts == 1 and stream.started_us == 60_000_000
    assert stream.parameters == {"AF_K_FF": 0.5}
    assert [v["accept_count"] for _, v in got] == [100, 101, 102, 103, 104, 900, 901, 902, 903, 904]
    assert stream.first_data_us == 61_000_000 and stream.header_done


def test_a_new_stream_may_count_its_chunks_from_zero():
    stream, got = recording({"auto_follow_status": None})
    feed(stream, stream_with_samples(5).chunks(first_sequence=500))
    second = FakeUlog(start_us=60_000_000).topic("auto_follow_status").header()
    second.data("auto_follow_status", timestamp=61_000_000, accept_count=7)
    feed(stream, second.chunks(first_sequence=0))
    assert stream.restarts == 1 and stream.reordered == 0
    assert got[-1][1]["accept_count"] == 7


def test_a_topic_faster_than_needed_is_decoded_every_interval_only():
    stream = Stream({"vehicle_attitude": None}, lambda topic, values: got.append(values["timestamp"]),
                    {"vehicle_attitude": 0.02})  # fmt: skip
    got: list = []
    ulog = FakeUlog().topic("vehicle_attitude").header()
    for i in range(25):  # 250 a second
        ulog.data("vehicle_attitude", timestamp=1_000_000 + 4_000 * i, q=[1.0, 0.0, 0.0, 0.0])
    feed(stream, ulog.chunks())
    assert got == [1_000_000 + 20_000 * k for k in range(5)]


def test_a_message_without_its_padding_at_the_end_is_decoded():
    """PX4's logger writes a topic without the padding at its end (logger.cpp:761, o_size_no_padding), though its
    format names it (vehicle_status: uint8_t _padding0[6] "required for logger"): a message shorter than the format by
    that padding is whole (rd's trial sim 29.11: vehicle_status, vehicle_attitude and Follow Target's three topics were
    never decoded from the stream). Shorter than the last field it needs, it is not."""
    _, fields = ulog_akisi.parse_format("vehicle_status:uint64_t timestamp;uint8_t nav_state;uint8_t _padding0[7]")
    decoder = ulog_akisi.Decoder(fields, lambda name: None)
    message = struct.pack("<QB", 47_252_000, 19)  # 9 bytes: the 7 bytes of padding not written
    assert decoder.decode(message) == {"timestamp": 47_252_000, "nav_state": 19}
    assert decoder.decode(message + b"\0" * 7) == {"timestamp": 47_252_000, "nav_state": 19}
    assert decoder.decode(message[:8]) is None
    wanted = ulog_akisi.Decoder(fields, lambda name: None, {"timestamp"})
    assert wanted.decode(message[:8]) == {"timestamp": 47_252_000}  # what is not wanted at the end need not be there
