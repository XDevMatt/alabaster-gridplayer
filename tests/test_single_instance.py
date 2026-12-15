"""The file-open pipe speaks length-prefixed JSON, never pickle."""

import os
import pickle
import socket
import threading
import time
import uuid
from multiprocessing import connection

import pytest

from gridplayer.params import env
from gridplayer.utils import single_instance as si


def test_json_roundtrip_files():
    payload = {"v": 1, "files": ["https://example.com/a.mp4"], "pid": 7}
    encoded = si.encode_message(payload)

    length = int.from_bytes(encoded[:4], "big")
    body = encoded[4:]

    assert length == len(body)
    assert si.decode_message(body) == payload


def test_pickle_payload_is_rejected():
    pickled = pickle.dumps(["C:\\secret\\file.mp4"])

    with pytest.raises(si.ProtocolError, match="pickle"):
        si.decode_message(pickled)


def test_pickle_framed_as_length_is_rejected():
    """An old multiprocessing.connection client writes pickle first."""

    pickled = pickle.dumps(["https://evil.example/x"])

    with pytest.raises(si.ProtocolError):
        si.decode_message(pickled[:4] + pickled)


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"{not json",
        b'"just a string"',
        b"[]",
        b'{"v": 2, "files": []}',
        b"\x80\x04\x95",
    ],
)
def test_malformed_payload_is_rejected(raw):
    with pytest.raises(si.ProtocolError):
        si.decode_message(raw)


def test_files_must_be_a_list_of_strings():
    with pytest.raises(si.ProtocolError, match="list of strings"):
        si.validate_open_items("C:\\Windows\\notepad.exe")

    with pytest.raises(si.ProtocolError, match="list of strings"):
        si.validate_open_items([1, 2])


def test_too_many_files_are_rejected():
    with pytest.raises(si.ProtocolError, match="too many"):
        si.validate_open_items(["https://example.com/a"] * (si.MAX_OPEN_ITEMS + 1))


def test_overlong_path_is_rejected():
    with pytest.raises(si.ProtocolError, match="too long"):
        si.validate_open_items(["https://example.com/" + "a" * si.MAX_ITEM_CHARS])


def test_existing_local_file_is_kept(tmp_path):
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"x")

    assert si.validate_open_items([str(video)]) == [str(video)]


def test_existing_directory_is_kept(tmp_path):
    folder = tmp_path / "clips"
    folder.mkdir()

    assert si.validate_open_items([str(folder)]) == [str(folder)]


def test_missing_file_is_dropped(tmp_path):
    missing = tmp_path / "gone.mp4"

    assert si.validate_open_items([str(missing)]) == []


def test_allowed_url_is_kept():
    assert si.validate_open_items(["https://example.com/a.mp4"]) == [
        "https://example.com/a.mp4"
    ]


def test_header_and_body_share_one_deadline():
    seen = []

    class Client:
        def recv_exact(self, n, deadline):
            seen.append(deadline)
            if len(seen) == 1:
                return (2).to_bytes(4, "big")
            return b"{}"

    assert si._recv_payload(Client()) == b"{}"
    assert seen[0] == seen[1]


def test_a_read_past_the_deadline_waits_no_further():
    left, right = socket.socketpair()
    client = si._UnixSocketClient(left)

    try:
        started = time.monotonic()
        with pytest.raises(TimeoutError):
            client.recv_exact(4, started - 1)
        assert time.monotonic() - started < 0.5
    finally:
        client.close()
        right.close()


def test_the_same_sid_is_this_user():
    assert si.same_pipe_user("S-1-5-21-1", "S-1-5-21-1")


def test_a_different_sid_is_not_this_user():
    assert not si.same_pipe_user("S-1-5-21-1", "S-1-5-21-2")
    assert not si.same_pipe_user(None, "S-1-5-21-1")
    assert not si.same_pipe_user("S-1-5-21-1", None)


def test_a_pipe_owned_by_someone_else_is_not_the_primary(monkeypatch):
    closed = []
    sent = []
    client = type("Client", (), {"close": lambda self: closed.append(1)})()

    monkeypatch.setattr(si, "is_other_instance_running", lambda: True)
    monkeypatch.setattr(si, "_connect_to_primary", lambda deadline: client)
    monkeypatch.setattr(si, "_primary_is_ours", lambda connected: False)
    monkeypatch.setattr(si, "_send_bytes", lambda *args: sent.append(args))

    assert si.is_delegated_to_primary(["gridplayer", r"C:\clips\a.mp4"]) is False
    assert sent == []
    assert closed == [1]


def test_a_pipe_owned_by_this_user_is_handed_the_files(monkeypatch):
    sent = []
    client = type("Client", (), {"close": lambda self: None, "peer_pid": 4})()

    monkeypatch.setattr(si, "is_other_instance_running", lambda: True)
    monkeypatch.setattr(si, "_connect_to_primary", lambda deadline: client)
    monkeypatch.setattr(si, "_primary_is_ours", lambda connected: True)
    monkeypatch.setattr(si, "_send_bytes", lambda *args: sent.append(args))

    assert si.is_delegated_to_primary(["gridplayer", "https://example.com/a.mp4"])
    assert sent


def test_pipe_client_asks_only_to_be_identified():
    assert si.SECURITY_SQOS_PRESENT == 0x00100000
    assert si.SECURITY_IDENTIFICATION == 0x00010000
    assert si.PIPE_CLIENT_FLAGS == (
        si.SECURITY_SQOS_PRESENT | si.SECURITY_IDENTIFICATION
    )


def test_disallowed_scheme_is_dropped():
    assert si.validate_open_items(["file:///C:/Windows/notepad.exe"]) == []
    assert si.validate_open_items(["smb://host/share/a.mp4"]) == []
    assert si.validate_open_items(["vlc://open"]) == []


def test_payload_larger_than_the_cap_is_rejected():
    with pytest.raises(si.ProtocolError, match="too large"):
        si.encode_message(
            {"v": 1, "files": ["https://x/" + "a" * si.MAX_PAYLOAD_BYTES]}
        )


@pytest.fixture
def isolated_pipe(monkeypatch):
    """A pipe name of our own, so a running player is not in the way."""

    name = rf"\\.\pipe\gridplayer-test-{uuid.uuid4().hex}" if env.IS_WINDOWS else None
    if name:
        monkeypatch.setattr(si, "S_NAME", name)
    return name


@pytest.mark.skipif(not env.IS_WINDOWS, reason="Windows named pipe")
def test_listener_rejects_pickle_on_the_pipe(isolated_pipe, tmp_path):
    listener = si._init_listener()
    assert listener is not None
    assert listener.pipe_mode & si.PIPE_REJECT_REMOTE_CLIENTS

    received = []
    errors = []

    def serve():
        try:
            client = listener.accept()
            with client:
                try:
                    si.decode_message(si._recv_payload(client))
                except si.ProtocolError as e:
                    errors.append(e)
                else:
                    received.append("accepted")
        finally:
            listener.close()

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    time.sleep(0.1)

    client = si._connect_client(isolated_pipe)
    try:
        client.send_all(pickle.dumps(["https://evil.example/a.mp4"]))
    finally:
        client.close()

    thread.join(timeout=5)
    assert errors
    assert received == []


@pytest.mark.skipif(not env.IS_WINDOWS, reason="Windows named pipe")
def test_old_multiprocessing_client_cannot_use_the_pipe(isolated_pipe):
    """The previous pickle framing set message mode, which this pipe refuses."""

    listener = si._init_listener()
    assert listener is not None

    def serve():
        try:
            client = listener.accept()
            client.close()
        except OSError:
            pass
        finally:
            listener.close()

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    time.sleep(0.1)

    try:
        with pytest.raises(OSError, match="parameter is incorrect"):
            connection.Client(isolated_pipe, "AF_PIPE")
    finally:
        listener.close()
        thread.join(timeout=5)


@pytest.mark.skipif(not env.IS_WINDOWS, reason="Windows named pipe")
def test_listener_accepts_json_list_of_real_files(isolated_pipe, tmp_path):
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"x")

    listener = si._init_listener()
    assert listener is not None

    received = []

    def serve():
        try:
            client = listener.accept()
            with client:
                payload = si.decode_message(si._recv_payload(client))
                received.append(si.validate_open_items(payload["files"]))
        finally:
            listener.close()

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    time.sleep(0.1)

    client = si._connect_client(isolated_pipe)
    try:
        si._send_bytes(
            client,
            si.encode_message(
                {"v": 1, "files": [str(video), "vlc://nope"], "pid": os.getpid()}
            ),
        )
    finally:
        client.close()

    thread.join(timeout=5)
    assert received == [[str(video)]]


@pytest.mark.skipif(not env.IS_WINDOWS, reason="Windows named pipe")
def test_listener_rejects_malformed_json_on_the_pipe(isolated_pipe):
    listener = si._init_listener()
    assert listener is not None

    errors = []

    def serve():
        try:
            client = listener.accept()
            with client:
                try:
                    si.decode_message(si._recv_payload(client))
                except si.ProtocolError as e:
                    errors.append(str(e))
        finally:
            listener.close()

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    time.sleep(0.1)

    client = si._connect_client(isolated_pipe)
    try:
        body = b"{not json"
        client.send_all(len(body).to_bytes(4, "big") + body)
    finally:
        client.close()

    thread.join(timeout=5)
    assert errors
