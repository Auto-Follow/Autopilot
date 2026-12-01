"""The live ULog of PX4 over MAVLink, as the PX4 bridge (px4_kopru.py, sim_px4_kopru) gets it: the UDP datagrams cut
into MAVLink frames, the chunks of the ULog (LOGGING_DATA, LOGGING_DATA_ACKED) unpacked with struct, joined again
by their sequence numbers into the messages of the ULog format, and the values of the few topics the bridge needs
decoded as they come.

PX4 sends the stream after MAV_CMD_LOGGING_START (logger.cpp start_log_mavlink; PX4's own reader is
Tools/mavlink_ulog_streaming.py): the header of the ULog (formats, parameters, subscriptions) in chunks it waits an
acknowledgement for, then the data in chunks it does not. The formats of the topics are read from the ULog's own
format messages ("F"), so no message definition of PX4 is needed here (nor Kurt's AutoFollowStatus.msg).

Only the standard library. The MAVLink frames other than the two chunks are handed back as bytes (px4_kopru.py
parses them with pymavlink): pymavlink takes ~85 µs a chunk, struct ~5 µs (kp's gate, 28.11: the bridge's CPU 10.7 %
with pymavlink, 5.4 % with struct). The CRC of a frame is not checked: the link is the computer's own loopback.

ULog: PX4 v1.17.0 docs/en/dev_log/ulog_file_format.md. A stream begins with the 16 bytes of the file header (magic,
version, the time it started [µs]); then messages of 2 bytes size, 1 byte type, the body.
"""

import struct
from collections.abc import Callable
from typing import NamedTuple

LOGGING_DATA = 266  # MAVLink message ids
LOGGING_DATA_ACKED = 267
CHUNK_PAYLOAD = 255  # [bytes] the payload of both: sequence, target system and component, length, offset, data[249]
NO_MESSAGE_STARTS = 255  # first_message_offset of a chunk in which no ULog message begins
MAGIC = b"ULog\x01\x12\x35"
FILE_HEADER = 16  # [bytes] magic (7), version (1), timestamp of the start (8, µs)
BASIC = {
    "int8_t": "b", "uint8_t": "B", "int16_t": "h", "uint16_t": "H", "int32_t": "i", "uint32_t": "I",
    "int64_t": "q", "uint64_t": "Q", "float": "f", "double": "d", "bool": "?", "char": "c",
}  # fmt: skip


class Chunk(NamedTuple):
    """One LOGGING_DATA (acked False) or LOGGING_DATA_ACKED (acked True)."""

    acked: bool
    sequence: int
    first_message_offset: int
    data: bytes  # its `length` bytes


def frames(datagram: bytes) -> list[Chunk | bytes]:
    """The MAVLink frames of one UDP datagram, in their order: a chunk of the ULog unpacked, any other frame as its
    bytes. Bytes that start no frame are skipped (as a MAVLink parser does)."""
    out: list[Chunk | bytes] = []
    pos, n = 0, len(datagram)
    while pos < n:
        start = datagram[pos]
        if start == 0xFD and n - pos >= 12:  # MAVLink 2: STX, len, incompat, compat, seq, sys, comp, msgid[3]
            size = datagram[pos + 1]
            end = pos + 12 + size + (13 if datagram[pos + 2] & 1 else 0)  # + CRC (2) [+ signature (13)]
            msgid = datagram[pos + 7] | datagram[pos + 8] << 8 | datagram[pos + 9] << 16
            if msgid in (LOGGING_DATA, LOGGING_DATA_ACKED):
                # MAVLink 2 cuts the zeros at the end of a payload: put them back
                payload = datagram[pos + 10 : pos + 10 + size].ljust(CHUNK_PAYLOAD, b"\0")
                sequence, _, _, length, offset = struct.unpack_from("<HBBBB", payload)
                out.append(Chunk(msgid == LOGGING_DATA_ACKED, sequence, offset, payload[6 : 6 + length]))
            else:
                out.append(datagram[pos:end])
            pos = end
        elif start == 0xFE and n - pos >= 8:  # MAVLink 1 (PX4 talks MAVLink 2, but a frame of 1 is not an error)
            end = pos + 8 + datagram[pos + 1]
            out.append(datagram[pos:end])
            pos = end
        else:
            pos += 1
    return out


# --- Formats and the decoding of a topic ----------------------------------------------------------------------------


class Field(NamedTuple):
    kind: str  # a basic type of BASIC, or the name of another format (nested)
    name: str
    count: int  # 1, or the length of an array


def parse_format(text: str) -> tuple[str, list[Field]]:
    """A format message's text, "name:type field;type field[n];..." -> (name, fields)."""
    name, _, body = text.partition(":")
    fields = []
    for item in body.split(";"):
        if not item.strip():
            continue
        kind, field_name = item.strip().rsplit(" ", 1)
        count = 1
        if kind.endswith("]"):
            kind, size = kind[:-1].split("[")
            count = int(size)
        fields.append(Field(kind, field_name, count))
    return name, fields


class Decoder:
    """The values of one topic from the bytes of its data messages: one struct for the whole message (nested types
    and fields not wanted are skipped as padding), arrays as lists, char arrays as text."""

    def __init__(self, fields: list[Field], sizes: Callable[[str], int | None], wanted: set[str] | None = None) -> None:
        codes, self.names, self.counts, self.texts = ["<"], [], [], []
        self.size = 0
        self.needed = 0  # [bytes] up to the end of the last field decoded: the logger leaves out what comes after
        for field in fields:
            code = BASIC.get(field.kind)
            if code is None:  # a nested format: only its size is needed
                size = sizes(field.kind)
                if size is None:
                    raise ValueError(f"iç içe biçim {field.kind} bilinmiyor")
                codes.append(f"{size * field.count}x")
                self.size += size * field.count
                continue
            width = struct.calcsize(code) * field.count
            self.size += width
            if field.name.startswith("_padding") or (wanted is not None and field.name not in wanted):
                codes.append(f"{width}x")
            elif code == "c":
                codes.append(f"{field.count}s")
                self.names.append(field.name)
                self.counts.append(0)  # 0: text
            else:
                codes.append(f"{field.count}{code}")
                self.names.append(field.name)
                self.counts.append(field.count)
            if self.names and self.names[-1] == field.name:
                self.needed = self.size
        self.struct = struct.Struct("".join(codes))

    def decode(self, data: bytes | bytearray, offset: int = 0, size: int | None = None) -> dict[str, object] | None:
        """{field: value} of the message at offset (its size: the rest of data if not given); None if it ends before
        the last field decoded. PX4's logger writes a topic without the padding at its end (logger.cpp:761,
        o_size_no_padding) though its format names it (_padding0 ... "required for logger"): what is missing at the end
        is taken as zeros, as pyulog does."""
        size = len(data) - offset if size is None else size
        if size < self.needed:
            return None
        if size < self.struct.size:
            data, offset = bytes(data[offset : offset + size]).ljust(self.struct.size, b"\0"), 0
        flat = self.struct.unpack_from(data, offset)
        out: dict[str, object] = {}
        i = 0
        for name, count in zip(self.names, self.counts, strict=True):
            if count == 0:
                out[name] = flat[i].split(b"\0", 1)[0].decode("ascii", "replace")
                i += 1
            elif count == 1:
                out[name] = flat[i]
                i += 1
            else:
                out[name] = list(flat[i : i + count])
                i += count
        return out


def size_of(fields: list[Field], sizes: Callable[[str], int | None]) -> int | None:
    """The size in bytes of a format, None if one of its nested formats is not known."""
    total = 0
    for field in fields:
        code = BASIC.get(field.kind)
        size = struct.calcsize(code) if code else sizes(field.kind)
        if size is None:
            return None
        total += size * field.count
    return total


PARAMETER_TYPES = {"float": "<f", "int32_t": "<i"}


# --- The stream -----------------------------------------------------------------------------------------------------

Sample = Callable[[str, dict[str, object]], None]  # (topic, values) of a decoded data message of multi_id 0


class Stream:
    """One stream, from one LOGGING_START: joins its chunks by sequence number (a gap is told, and the next message
    found again by first_message_offset), parses the ULog messages and decodes the data of the wanted topics
    (instance 0 only). wanted: topic -> the fields to decode (None: all).

    A new file header in the middle (another start time) is a new stream PX4 began on this link by itself: a logger
    started again (sim_kayit does) handles the last commands of vehicle_command again, the bridge's LOGGING_START among
    them (seen 28.11). The stream then begins again: its formats, topics and parameters are the new ones (restarts)."""

    def __init__(
        self, wanted: dict[str, set[str] | None], on_sample: Sample, intervals: dict[str, float] | None = None
    ) -> None:
        """intervals: topic -> [s] samples closer than this to the last decoded one are skipped undecoded (a topic
        PX4 logs faster than the bridge needs it)."""
        self.wanted, self.on_sample = wanted, on_sample
        self.intervals = {topic: round(s * 1e6) for topic, s in (intervals or {}).items()}
        self.parameters: dict[str, float] = {}
        self.problems: list[str] = []  # wanted topics that could not be decoded, and why
        self.buffer = bytearray()
        self.chunks = self.missing = self.gaps = self.again = self.reordered = self.restarts = 0
        self.data_messages = 0
        self.begin()

    def begin(self) -> None:
        """What belongs to one stream (from its file header on)."""
        self.started_us: int | None = None  # the timestamp of the file header: when PX4 started the stream
        self.formats: dict[str, list[Field]] = {}
        self.topics: dict[int, str] = {}  # msg_id -> topic, of the wanted topics (multi_id 0)
        self.decoders: dict[int, Decoder] = {}
        self.every: dict[
            int, int
        ] = {}  # msg_id -> [µs] its interval (self.intervals), for topics that begin with timestamp
        self.last_us: dict[int, int] = {}  # msg_id -> timestamp of its last decoded sample
        self.parameters.clear()  # the same dictionary: who keeps it sees the new values
        self.buffer.clear()
        self.last_sequence: int | None = None
        self.seen: set[int] = set()  # sequence numbers of the last chunks: an acked chunk PX4 sent again
        self.lost_sync = False  # after a gap: no message begins in the chunks yet
        self.header_chunks = self.data_chunks = 0
        self.first_data_us: int | None = None  # the timestamp of the first data message of a wanted topic

    @property
    def header_done(self) -> bool:
        """The header has come (PX4 sends data chunks only after it)."""
        return self.data_chunks > 0

    def add(self, chunk: Chunk) -> None:
        """One chunk, in the order it came."""
        if (
            chunk.acked
            and self.started_us is not None
            and chunk.data[: len(MAGIC)] == MAGIC
            and len(chunk.data) >= FILE_HEADER
            and struct.unpack_from("<Q", chunk.data, 8)[0] != self.started_us
        ):
            self.restarts += 1
            self.begin()
        if chunk.sequence in self.seen:
            self.again += 1  # PX4 sent an acked chunk again (our ack was late): it is here already
            return
        dropped = 0
        if self.last_sequence is not None:
            step = (chunk.sequence - self.last_sequence) & 0xFFFF
            if step > 0x8000:
                self.reordered += 1  # older than the last one: too late, the message it belonged to is gone
                return
            dropped = step - 1
        self.last_sequence = chunk.sequence
        if len(self.seen) > 1024:
            self.seen.clear()
        self.seen.add(chunk.sequence)
        self.chunks += 1
        self.header_chunks += chunk.acked
        self.data_chunks += not chunk.acked
        data = chunk.data
        offset = chunk.first_message_offset
        if self.started_us is None:  # the stream has to begin with the file header
            if data[: len(MAGIC)] != MAGIC:
                return
            self.started_us = struct.unpack_from("<Q", data, 8)[0]
            data = data[FILE_HEADER:]
            offset = offset - FILE_HEADER if offset != NO_MESSAGE_STARTS else offset
        if dropped:
            self.missing += dropped
            self.gaps += 1
            self.buffer.clear()  # the message cut by the gap is lost
            self.lost_sync = True
        if self.lost_sync:
            if offset == NO_MESSAGE_STARTS or offset < 0:
                return
            data = data[offset:]
            self.lost_sync = False
        self.buffer += data
        self.parse()

    def parse(self) -> None:
        """Every whole message in the buffer."""
        buf = self.buffer
        pos, n = 0, len(buf)
        while n - pos >= 3:
            size = buf[pos] | buf[pos + 1] << 8
            if n - pos < size + 3:
                break
            kind = buf[pos + 2]
            start = pos + 3
            pos += size + 3
            if kind == 0x44:  # D: data; most are of topics not wanted: skipped without a copy
                msg_id = buf[start] | buf[start + 1] << 8
                decoder = self.decoders.get(msg_id)
                if decoder is None:
                    continue
                every = self.every.get(msg_id)
                if every is not None and size >= 10:
                    stamp = struct.unpack_from("<Q", buf, start + 2)[0]
                    if stamp - self.last_us.get(msg_id, -every) < every:
                        continue
                    self.last_us[msg_id] = stamp
                values = decoder.decode(buf, start + 2, size - 2)
                if values is not None:
                    self.data_messages += 1
                    if self.first_data_us is None and isinstance(values.get("timestamp"), int):
                        self.first_data_us = values["timestamp"]
                    self.on_sample(self.topics[msg_id], values)
                continue
            body = bytes(buf[start:pos])
            if kind == 0x46:  # F: format
                name, fields = parse_format(body.decode("ascii", "replace"))
                self.formats[name] = fields
            elif kind == 0x41:  # A: a topic is subscribed: multi_id, msg_id, name
                self.subscribe(body[0], body[1] | body[2] << 8, body[3:].decode("ascii", "replace"))
            elif kind == 0x50:  # P: a parameter (in the header, and again when it changes)
                self.parameter(body)
        del buf[:pos]

    def subscribe(self, multi_id: int, msg_id: int, name: str) -> None:
        if multi_id != 0 or name not in self.wanted:
            return
        fields = self.formats.get(name)
        if fields is None:
            self.problems.append(f"{name}: biçimi yok")
            return
        try:
            self.decoders[msg_id] = Decoder(fields, self.size_of_format, self.wanted[name])
        except ValueError as error:
            self.problems.append(f"{name}: {error}")
            return
        self.topics[msg_id] = name
        if name in self.intervals and fields and fields[0] == Field("uint64_t", "timestamp", 1):
            self.every[msg_id] = self.intervals[name]

    def size_of_format(self, name: str) -> int | None:
        fields = self.formats.get(name)
        return size_of(fields, self.size_of_format) if fields is not None else None

    def parameter(self, body: bytes) -> None:
        key_length = body[0]
        kind, _, name = body[1 : 1 + key_length].decode("ascii", "replace").partition(" ")
        code = PARAMETER_TYPES.get(kind)
        value = body[1 + key_length :]
        if code and len(value) >= 4:
            self.parameters[name] = struct.unpack_from(code, value)[0]
