import time
from datetime import datetime
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from main import *


def _wait_until(predicate, timeout=1.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


def _assert_iso_timestamp(value):
    dt = datetime.fromisoformat(value)
    assert dt.tzinfo is not None


@pytest.fixture()
def client():
    manager.active_connections.clear()
    with TestClient(app) as c:
        yield c
    manager.active_connections.clear()


def test_connect_adds_user_to_manager(client):
    with client.websocket_connect("/ws/Islam") as ws:
        assert _wait_until(lambda: "Islam" in manager.active_connections)


def test_disconnect_removes_user_from_manager(client):
    with client.websocket_connect("/ws/Islam") as ws:
        assert _wait_until(lambda: "Islam" in manager.active_connections)

    assert _wait_until(lambda: "Islam" not in manager.active_connections)


def test_broadcast_message_to_all_active_clients(client):
    with client.websocket_connect("/ws/SLAMAN21") as ws_sal, \
         client.websocket_connect("/ws/IBRAGIM") as ws_ibr, \
         client.websocket_connect("/ws/SAFULAH") as ws_saf:

        assert _wait_until(lambda: {"SLAMAN21", "IBRAGIM", "SAFULAH"} <= set(manager.active_connections))

        ws_sal.receive_json() 
        ws_sal.receive_json()  
        ws_ibr.receive_json() 

        ws_sal.send_json({"text": "Вечер в хату!"})

        for ws in (ws_sal, ws_ibr, ws_saf):
            msg = ws.receive_json()
            assert msg["type"] == "message"
            assert msg["text"] == "Вечер в хату!"


def test_broadcast_after_one_client_disconnects(client):
    with client.websocket_connect("/ws/SLAMAN21") as ws_sal:
        assert _wait_until(lambda: "SLAMAN21" in manager.active_connections)

        with client.websocket_connect("/ws/IBRAGIM") as ws_ibr:
            assert _wait_until(lambda: "IBRAGIM" in manager.active_connections)
            ws_sal.receive_json()

        assert _wait_until(lambda: "IBRAGIM" not in manager.active_connections, timeout=4.0)

        msg = ws_sal.receive_json()
        assert msg["type"] == "system"
        assert "IBRAGIM" in msg["text"]

        ws_sal.send_json({"text": "После отключения"})
        msg = ws_sal.receive_json()
        assert msg["type"] == "message"
        assert msg["text"] == "После отключения"
        assert msg["username"] == "SLAMAN21"


def test_duplicate_username_is_rejected_and_server_stays_alive(client):
    with client.websocket_connect("/ws/Islam") as ws1:
        assert _wait_until(lambda: "Islam" in manager.active_connections)

        try:
            with client.websocket_connect("/ws/Islam") as ws2:
                msg = ws2.receive_json()
                assert msg["type"] == "system"
                assert "занято" in msg["text"]
        except WebSocketDisconnect:
            pass

        assert "Islam" in manager.active_connections

        ws1.send_json({"text": "Еще живой"})
        msg = ws1.receive_json()
        assert msg["type"] == "message"
        assert msg["text"] == "Еще живой"


def test_message_structure(client):
    with client.websocket_connect("/ws/SALMAN21") as sender, \
         client.websocket_connect("/ws/IBRAGIM") as receiver:

        assert _wait_until(lambda: {"SALMAN21", "IBRAGIM"} <= set(manager.active_connections))
        sender.receive_json()

        sender.send_json({"text": "Здаров как жизнь?"})
        msg = receiver.receive_json()

        assert msg["type"] == "message"
        assert msg["username"] == "SALMAN21"
        assert msg["text"] == "Здаров как жизнь?"
        assert "timestamp" in msg


def test_timestamp_format(client):
    with client.websocket_connect("/ws/SLAMAN21") as ws_sal, \
         client.websocket_connect("/ws/IBRAGIM") as ws_ibr:

        assert _wait_until(lambda: {"SLAMAN21", "IBRAGIM"} <= set(manager.active_connections))

        join_msg = ws_sal.receive_json()
        _assert_iso_timestamp(join_msg["timestamp"])

        ws_sal.send_json({"text": "time"})
        msg_sal = ws_sal.receive_json()
        msg_ibr = ws_ibr.receive_json()

        _assert_iso_timestamp(msg_sal["timestamp"])
        _assert_iso_timestamp(msg_ibr["timestamp"])


def test_invalid_json_does_not_break_chat(client):
    with client.websocket_connect("/ws/SLAMAN21") as ws_sal, \
         client.websocket_connect("/ws/IBRAGIM") as ws_ibr:

        assert _wait_until(lambda: {"SLAMAN21", "IBRAGIM"} <= set(manager.active_connections))
        ws_sal.receive_json()

        ws_sal.send_text("not a json")
        err = ws_sal.receive_json()
        assert err["type"] == "system"

        ws_ibr.send_json({"text": "Еще живой"})
        assert ws_sal.receive_json()["text"] == "Еще живой"
        assert ws_ibr.receive_json()["text"] == "Еще живой"


def test_cyrillic_username_and_emoji_text(client):
    name = "Ислам"

    with client.websocket_connect(f"/ws/{quote(name)}") as sender, \
         client.websocket_connect("/ws/Receiver") as receiver:

        assert _wait_until(lambda: {name, "Receiver"} <= set(manager.active_connections))
        sender.receive_json() 
        sender.send_json({"text": "Привет"})
        msg = receiver.receive_json()

        assert msg["username"] == name
        assert msg["text"] == "Привет"