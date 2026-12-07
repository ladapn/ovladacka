import asyncio
import queue
import threading
import time
import unittest
from unittest import mock

from bleak.exc import BleakError

from ovladacka.connection import btle_connection
from ovladacka.connection.robot_connection import ConnectionLostError

NUS_RX = '6E400002-B5A3-F393-E0A9-E50E24DCCA9E'
NUS_TX = '6E400003-B5A3-F393-E0A9-E50E24DCCA9E'
HM10_CHAR = '0000FFE1-0000-1000-8000-00805F9B34FB'


class CharacteristicUuidsTestCase(unittest.TestCase):
    def test_single_characteristic(self):
        self.assertEqual(btle_connection.characteristic_uuids({'char_uuid': HM10_CHAR}), (HM10_CHAR, HM10_CHAR))

    def test_separate_rx_tx_characteristics(self):
        config = {'rx_char_uuid': NUS_RX, 'tx_char_uuid': NUS_TX}
        self.assertEqual(btle_connection.characteristic_uuids(config), (NUS_RX, NUS_TX))

    def test_missing_characteristics(self):
        self.assertRaises(KeyError, btle_connection.characteristic_uuids, {'rx_char_uuid': NUS_RX})


class FakeClient:
    """Stands in for BleakClient; write_gatt_char runs the given coroutine function"""
    def __init__(self, write):
        self.write_gatt_char = write
        self.is_connected = True

    async def disconnect(self):
        return True


class BTLEConnectionTestCase(unittest.TestCase):
    def setUp(self):
        self.data_queue = queue.Queue()
        self.conn = btle_connection.BTLEConnection(None, 'test', HM10_CHAR, HM10_CHAR, self.data_queue)
        self.assertTrue(self.conn._start_loop())
        self.addCleanup(self.conn.disconnect)

    def _connect_with(self, write):
        self.conn.client = FakeClient(write)
        self.conn._connected = True

    def test_write(self):
        written = []

        async def write(uuid, data):
            written.append((uuid, data))

        self._connect_with(write)
        self.conn.write(b':a!')
        self.assertEqual(written, [(HM10_CHAR, b':a!')])

    def _write_stalled(self, link_up):
        """Write to a client that never finishes the write; return the time write() took"""
        async def write(uuid, data):
            await asyncio.sleep(60)

        self._connect_with(write)
        self.conn.client.is_connected = link_up
        start = time.monotonic()
        with mock.patch.object(btle_connection, 'WRITE_TIMEOUT', 0.05):
            try:
                self.conn.write(b':a!')
            finally:
                self.assertLess(time.monotonic() - start, 1)

    def test_stalled_write_is_dropped_while_link_is_up(self):
        self._write_stalled(link_up=True)
        self.assertTrue(self.conn._connected)

    def test_stalled_write_on_dead_link_raises(self):
        self.assertRaises(ConnectionLostError, self._write_stalled, link_up=False)

    def test_bleak_error_on_write(self):
        async def write(uuid, data):
            raise BleakError('Not connected')

        self._connect_with(write)
        with self.assertRaisesRegex(ConnectionLostError, 'Not connected'):
            self.conn.write(b':a!')

    def test_write_when_not_connected(self):
        self.assertRaises(ConnectionLostError, self.conn.write, b':a!')

    def test_disconnect_callback_stops_after_received_data(self):
        async def write(uuid, data):
            pass

        self._connect_with(write)
        self.conn._notification_handler(None, b'data')
        self.conn._disconnected_handler(self.conn.client)

        self.assertTrue(self.conn.wait_for_notifications(0.001))
        self.assertEqual(self.data_queue.get_nowait(), b'data')
        self.assertRaises(ConnectionLostError, self.conn.wait_for_notifications, 0.001)
        self.assertRaises(ConnectionLostError, self.conn.write, b':a!')

    def test_disconnect_wakes_waiting_caller(self):
        self._connect_with(None)
        threading.Timer(0.05, self.conn._disconnected_handler, [self.conn.client]).start()
        start = time.monotonic()
        self.assertRaises(ConnectionLostError, self.conn.wait_for_notifications, 5)
        self.assertLess(time.monotonic() - start, 1)

    def test_callback_from_other_client_is_ignored(self):
        self._connect_with(None)
        self.conn._disconnected_handler(FakeClient(None))
        self.assertTrue(self.conn._connected)
        self.assertFalse(self.conn.wait_for_notifications(0.001))

    def test_disconnecting_flag_reset_when_disconnect_fails(self):
        with mock.patch.object(self.conn, '_stop_loop', side_effect=RuntimeError('boom')), \
                self.assertRaises(RuntimeError):
            self.conn.disconnect()
        self.assertFalse(self.conn._disconnecting)

    def _mock_client(self, client_cls, is_connected):
        client = client_cls.return_value
        client.connect = mock.AsyncMock()
        client.start_notify = mock.AsyncMock()
        client.disconnect = mock.AsyncMock()
        client.is_connected = is_connected
        self.conn.address = '00:00:00:00:00:00'
        return client

    def test_disconnect_while_connecting_fails_connect(self):
        with mock.patch.object(btle_connection, 'BleakClient') as client_cls:
            client = self._mock_client(client_cls, is_connected=False)
            self.assertFalse(self.conn.connect(number_of_retries=1))
        self.assertFalse(self.conn._connected)
        self.assertIsNone(self.conn.client)
        client.disconnect.assert_awaited_once()

    def test_failed_start_notify_disconnects_client(self):
        with mock.patch.object(btle_connection, 'BleakClient') as client_cls:
            client = self._mock_client(client_cls, is_connected=True)
            client.start_notify.side_effect = BleakError('no such characteristic')
            self.assertFalse(self.conn.connect(number_of_retries=1))
        client.disconnect.assert_awaited_once()

    def test_client_gets_disconnected_callback(self):
        with mock.patch.object(btle_connection, 'BleakClient') as client_cls:
            self._mock_client(client_cls, is_connected=True)
            self.assertTrue(self.conn.connect())
        self.assertTrue(self.conn._connected)
        self.assertEqual(client_cls.call_args.kwargs['disconnected_callback'], self.conn._disconnected_handler)

    def test_failed_attempts_are_retried_then_given_up(self):
        with mock.patch.object(btle_connection, 'BleakClient') as client_cls, \
                self.assertLogs(btle_connection.logger) as logs:
            client = self._mock_client(client_cls, is_connected=True)
            client.start_notify.side_effect = BleakError('no such characteristic')
            self.assertFalse(self.conn.connect(number_of_retries=2))
        self.assertEqual(client.connect.await_count, 2)
        messages = [record.getMessage() for record in logs.records]
        self.assertEqual(messages.count('Trying again...'), 1)
        self.assertEqual(messages[-1], 'Giving up')

    def test_exception_from_attempt_is_logged_and_retried(self):
        with mock.patch.object(self.conn, '_connect_async', mock.AsyncMock(side_effect=[RuntimeError('boom'), True])), \
                self.assertLogs(btle_connection.logger) as logs:
            self.assertTrue(self.conn.connect(number_of_retries=2))
        messages = [record.getMessage() for record in logs.records]
        self.assertIn('Connection attempt failed: boom', messages)
        self.assertIn('Trying again...', messages)
        self.assertNotIn('Giving up', messages)


if __name__ == '__main__':
    unittest.main()
