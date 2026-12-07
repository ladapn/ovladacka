import json
import os
import pathlib
import tempfile
import unittest
from unittest import mock

from ovladacka import app
from ovladacka.connection.robot_connection import ConnectionLostError, RobotConnection


class DroppingConnection(RobotConnection):
    """Connects, delivers no data and then reports the connection lost"""
    def __init__(self, *args):
        self.disconnected = False

    def connect(self, number_of_retries=3):
        return True

    def wait_for_notifications(self, timeout):
        raise ConnectionLostError('Robot disconnected')

    def write(self, data):
        pass

    def disconnect(self):
        self.disconnected = True


# A valid packet 80
PACKET = b'P\x1f\x9d\x06\x00T\xd6\xa7\nu\x00\x00\x00\x00\x00\x8e'


class FailingWriteConnection(DroppingConnection):
    """Has received data waiting in the queue, then fails on the first command"""
    def __init__(self, data_queue):
        super().__init__()
        self.data_queue = data_queue

    def connect(self, number_of_retries=3):
        self.data_queue.put(PACKET)
        self.data_queue.put(PACKET)
        return True

    def write(self, data):
        raise ConnectionLostError('Failed to send data to robot')


class TestConnectionLost(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = os.path.join(self.tmp.name, 'connection.json')
        with open(self.config, 'w') as f:
            json.dump({'BTLE': {'name': 'test', 'char_uuid': '0000FFE1-0000-1000-8000-00805F9B34FB'}}, f)

    def test_lost_connection_is_logged_and_cleaned_up(self):
        conn = DroppingConnection()
        with mock.patch.object(app.btle_connection, 'BTLEConnection', return_value=conn), \
                mock.patch.object(app.keyboard_manager, 'KeyboardManager') as key_mgr, \
                self.assertLogs(app.logger, 'ERROR') as logs:
            key_mgr.return_value.get_key_nowait.return_value = None
            status = app.main(self.config, app.PACKET_DEF_FILE, os.path.join(self.tmp.name, 'out'))

        self.assertEqual(status, app.EXIT_CONNECTION_LOST)
        self.assertIn('Lost connection to robot: Robot disconnected', logs.output[0])
        self.assertTrue(conn.disconnected)
        key_mgr.return_value.__exit__.assert_called_once()


    def test_queued_data_saved_when_write_fails(self):
        out_dir = os.path.join(self.tmp.name, 'out')
        with mock.patch.object(app.btle_connection, 'BTLEConnection',
                               side_effect=lambda *args: FailingWriteConnection(args[-1])), \
                mock.patch.object(app.keyboard_manager, 'KeyboardManager') as key_mgr, \
                self.assertLogs(app.logger, 'ERROR'):
            key_mgr.return_value.get_key_nowait.return_value = app.keyboard_manager.QtCore.Qt.Key.Key_Up
            status = app.main(self.config, app.PACKET_DEF_FILE, out_dir)

        self.assertEqual(status, app.EXIT_CONNECTION_LOST)
        files = [os.path.join(root, name) for root, _, names in os.walk(out_dir) for name in names]
        data_lines = [line for path in files for line in pathlib.Path(path).read_text().splitlines()[1:] if line]
        self.assertEqual(len(data_lines), 2)


if __name__ == '__main__':
    unittest.main()
