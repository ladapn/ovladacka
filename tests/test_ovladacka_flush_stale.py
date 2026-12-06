import os
import queue
import tempfile
import unittest
from unittest import mock

import ovladacka
from data_writers import input_data_writer, packet_writer

PACKET_DEFINITION = {packet_id: {"writer": "ultrasound", "name": "ultrasound",
                                 "header": ['front', 'right_front', 'right_center', 'right_back']}
                     for packet_id in [100, 101, 102, 103]}
PACKET_DEFINITION[80] = {"writer": "generic", "name": "status", "header": ["id", "tick_ms"]}
USND_HEADER = 'tick_ms,front,right_front,right_center,right_back,right_min'


class FakeClock:
    """Replacement for time.monotonic() that only moves when told to"""
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class TestRunLoopFlushStale(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.clock = FakeClock()
        patcher = mock.patch('data_writers.packet_writer.time.monotonic', self.clock)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.data_queue = queue.Queue()
        self.data_writer = input_data_writer.InputDataWriter(PACKET_DEFINITION, self.tmp.name, 'run')
        self.addCleanup(self.data_writer.close)
        # Queue items are already parsed packets
        self.data_processor = mock.Mock()
        self.data_processor.process_incoming_data.side_effect = lambda packet: [(packet[0], packet)]

    def read_lines(self, name):
        with open(os.path.join(self.tmp.name, 'run_' + name + '.csv')) as csv_file:
            return csv_file.read().splitlines()

    def run_loop(self, robot_conn, keys):
        key_mgr = mock.Mock()
        key_mgr.get_key_nowait.side_effect = keys + [ovladacka.keyboard_manager.TerminationRequested()]
        ovladacka._run_loop(robot_conn, key_mgr, self.data_processor, self.data_writer, self.data_queue)

    def test_flush_stale_called_on_passes_without_data(self):
        robot_conn = mock.Mock()
        robot_conn.wait_for_notifications.return_value = False
        data_writer = mock.Mock()
        key_mgr = mock.Mock()
        key_mgr.get_key_nowait.side_effect = [None, None, ovladacka.keyboard_manager.TerminationRequested()]

        ovladacka._run_loop(robot_conn, key_mgr, mock.Mock(), data_writer, queue.Queue())

        self.assertEqual(data_writer.flush_stale.call_count, 3)
        data_writer.write.assert_not_called()

    def test_stalled_pass_does_not_split_row(self):
        self.data_queue.put([100, 10, 1, 91])

        def stalled_write(cmd):
            # The other readings of tick 10 arrive while the write blocks for longer than MAX_PENDING_AGE_S
            self.clock.now += 2 * packet_writer.MAX_PENDING_AGE_S
            for packet_id in [101, 102, 103]:
                self.data_queue.put([packet_id, 10, 2, 91])

        robot_conn = mock.Mock()
        robot_conn.wait_for_notifications.side_effect = lambda timeout: not self.data_queue.empty()
        robot_conn.write.side_effect = stalled_write

        self.run_loop(robot_conn, [None, ovladacka.keyboard_manager.QtCore.Qt.Key.Key_Up] + [None] * 5)

        # One complete row, written before close()
        self.assertEqual(self.read_lines('ultrasound'), [USND_HEADER, '10,1,2,2,2,2'])

    def test_flush_while_status_packets_keep_arriving(self):
        packets = [[100, 10, 1, 91]]

        def packet_arrives(timeout):
            # Every pass receives a packet: one ultrasound reading, then only status packets
            self.clock.now += 0.2
            self.data_queue.put(packets.pop() if packets else [80, int(self.clock.now)])
            return True

        robot_conn = mock.Mock()
        robot_conn.wait_for_notifications.side_effect = packet_arrives

        self.run_loop(robot_conn, [None] * 5)

        # The incomplete row is written before close() even though no pass was without data
        self.assertEqual(self.read_lines('ultrasound'), [USND_HEADER, '10,1,,,,'])
        self.assertEqual(len(self.read_lines('status')), 5)


if __name__ == '__main__':
    unittest.main()
