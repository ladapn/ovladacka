import json
import os
import tempfile
import unittest
from unittest import mock

import ovladacka
from connection.robot_connection import ConnectionLostError, RobotConnection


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


class TestConnectionLost(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = os.path.join(self.tmp.name, 'connection.json')
        with open(self.config, 'w') as f:
            json.dump({'BTLE': {'name': 'test', 'char_uuid': '0000FFE1-0000-1000-8000-00805F9B34FB'}}, f)

    def test_lost_connection_is_logged_and_cleaned_up(self):
        conn = DroppingConnection()
        with mock.patch.object(ovladacka.btle_connection, 'BTLEConnection', return_value=conn), \
                mock.patch.object(ovladacka.keyboard_manager, 'KeyboardManager') as key_mgr, \
                self.assertLogs(ovladacka.logger, 'ERROR') as logs:
            key_mgr.return_value.get_key_nowait.return_value = None
            ovladacka.main(self.config, ovladacka.PACKET_DEF_FILE, os.path.join(self.tmp.name, 'out'))

        self.assertIn('Lost connection to robot: Robot disconnected', logs.output[0])
        self.assertTrue(conn.disconnected)
        key_mgr.return_value.__exit__.assert_called_once()


if __name__ == '__main__':
    unittest.main()
