import asyncio
import queue
import time
import unittest
from unittest import mock

from bleak.exc import BleakError

from connection import btle_connection
from connection.robot_connection import ConnectionLostError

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

    def test_stalled_write_times_out(self):
        async def write(uuid, data):
            await asyncio.sleep(60)

        self._connect_with(write)
        start = time.monotonic()
        with mock.patch.object(btle_connection, 'WRITE_TIMEOUT', 0.05), self.assertRaises(ConnectionLostError):
            self.conn.write(b':a!')
        self.assertLess(time.monotonic() - start, 1)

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

    def test_client_gets_disconnected_callback(self):
        with mock.patch.object(btle_connection, 'BleakClient') as client_cls:
            client_cls.return_value.connect = mock.AsyncMock()
            client_cls.return_value.start_notify = mock.AsyncMock()
            client_cls.return_value.disconnect = mock.AsyncMock()
            self.conn.address = '00:00:00:00:00:00'
            self.assertTrue(self.conn.connect())
        self.assertEqual(client_cls.call_args.kwargs['disconnected_callback'], self.conn._disconnected_handler)


if __name__ == '__main__':
    unittest.main()
