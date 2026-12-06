import queue
import unittest
from unittest import mock

import ovladacka


class TestMainLoop(unittest.TestCase):
    def test_all_queued_data_processed_in_one_pass(self):
        data_queue = queue.Queue()
        for packet in (b'first', b'second', b'third'):
            data_queue.put(packet)

        robot_conn = mock.Mock()
        robot_conn.wait_for_notifications.return_value = True
        key_mgr = mock.Mock()
        # One pass with no key pressed, then quit
        key_mgr.get_key_nowait.side_effect = [None, ovladacka.keyboard_manager.TerminationRequested]
        data_processor = mock.Mock()
        data_processor.process_incoming_data.side_effect = lambda data: data.upper()
        data_writer = mock.Mock()

        ovladacka._run_loop(robot_conn, key_mgr, data_processor, data_writer, data_queue)

        self.assertEqual(robot_conn.wait_for_notifications.call_count, 1)
        self.assertEqual([c.args[0] for c in data_writer.write.call_args_list], [b'FIRST', b'SECOND', b'THIRD'])
        self.assertTrue(data_queue.empty())


if __name__ == '__main__':
    unittest.main()
