import os
import pathlib
import queue
import tempfile
import unittest
from unittest import mock

import ovladacka
from connection import simulated_connection
from connection.robot_connection import ConnectionLostError
from data_parsers import incoming_data_processor, packet_definition_reader


class FakeClock:
    """Replaces time.monotonic and time.sleep so that tests do not need to wait"""
    def __init__(self):
        self.now = 1000.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class SimTestCase(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        # Replace only the time module seen by simulated_connection, not the one used by everything else
        patcher = mock.patch.object(simulated_connection, 'time', self.clock)
        patcher.start()
        self.addCleanup(patcher.stop)


class TestSimConnection(SimTestCase):
    def setUp(self):
        super().setUp()
        self.queue = queue.Queue()
        self.conn = simulated_connection.SimConnection(self.queue, packet_period=0.1)

    def test_connect_succeeds(self):
        with self.conn as conn:
            self.assertIs(conn, self.conn)

    def test_timeout_before_next_burst(self):
        self.conn.connect()
        self.assertFalse(self.conn.wait_for_notifications(0.05))
        self.assertAlmostEqual(self.clock.now, 1000.05)
        self.assertTrue(self.queue.empty())

    def test_burst_sent_every_period(self):
        self.conn.connect()
        self.assertTrue(self.conn.wait_for_notifications(1.0))
        self.assertAlmostEqual(self.clock.now, 1000.1)
        self.queue.get_nowait()
        self.assertFalse(self.conn.wait_for_notifications(0.04))
        self.assertTrue(self.conn.wait_for_notifications(0.1))
        self.assertAlmostEqual(self.clock.now, 1000.2)
        self.assertEqual(self.queue.qsize(), 1)

    def test_no_extra_burst_after_caller_was_busy(self):
        self.conn.connect()
        # The caller was busy for several periods
        self.clock.now += 0.35
        self.assertTrue(self.conn.wait_for_notifications(0.001))
        self.queue.get_nowait()
        # Missed bursts are not sent, the next one is due a period after the late one
        self.assertFalse(self.conn.wait_for_notifications(0.001))
        self.assertTrue(self.queue.empty())
        self.assertFalse(self.conn.wait_for_notifications(0.098))
        self.assertTrue(self.conn.wait_for_notifications(0.01))
        self.assertAlmostEqual(self.clock.now, 1000.45)

    def test_queued_data_reported_without_waiting(self):
        self.conn.connect()
        self.queue.put(b'data')
        self.assertTrue(self.conn.wait_for_notifications(1.0))
        self.assertEqual(self.clock.now, 1000.0)

    def test_burst_holds_valid_packets(self):
        packet_def = packet_definition_reader.read_packet_definition(ovladacka.PACKET_DEF_FILE)
        processor = incoming_data_processor.InputDataProcessor(packet_def)
        self.conn.connect()
        self.conn.wait_for_notifications(1.0)

        packets = processor.process_incoming_data(self.queue.get_nowait())

        self.assertEqual([packet_id for packet_id, _ in packets], [100, 101, 102, 103, 80])
        # All packets of a burst share the timestamp, which is time since connecting in ms
        self.assertEqual({data[1] for _, data in packets}, {100})

    def test_not_connected(self):
        with self.assertRaises(ConnectionLostError):
            self.conn.wait_for_notifications(0.1)
        with self.assertRaises(ConnectionLostError):
            self.conn.write(b':a!')

        self.conn.connect()
        self.conn.write(b':a!')
        self.conn.disconnect()
        with self.assertRaises(ConnectionLostError):
            self.conn.wait_for_notifications(0.1)


class TestSimulationMode(SimTestCase):
    def test_main_runs_without_connection_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = os.path.join(tmp, 'out')
            with mock.patch.object(ovladacka.keyboard_manager, 'KeyboardManager') as key_mgr, \
                    mock.patch.object(ovladacka.btle_connection, 'BTLEConnection') as btle_conn, \
                    self.assertNoLogs(ovladacka.logger, 'ERROR'):
                # Run the loop for a simulated second (each loop iteration waits NOTIFICATION_TIMEOUT), then quit
                key_mgr.return_value.get_key_nowait.side_effect = \
                    [None] * 1000 + [ovladacka.keyboard_manager.TerminationRequested()]
                ovladacka.main(os.path.join(tmp, 'missing.json'), ovladacka.PACKET_DEF_FILE, out_dir, simulate=True)

            btle_conn.assert_not_called()
            files = {name: pathlib.Path(root, name).read_text().splitlines()
                     for root, _, names in os.walk(out_dir) for name in names}

        self.assertEqual(len(files), 2)
        for lines in files.values():
            # Header plus about ten bursts
            self.assertGreaterEqual(len([line for line in lines[1:] if line]), 9)


if __name__ == '__main__':
    unittest.main()
