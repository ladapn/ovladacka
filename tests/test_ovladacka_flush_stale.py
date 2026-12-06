import unittest
from unittest import mock

import ovladacka


class TestRunLoopFlushStale(unittest.TestCase):
    def test_flush_stale_called_on_passes_without_data(self):
        robot_conn = mock.Mock()
        robot_conn.wait_for_notifications.return_value = False
        key_mgr = mock.Mock()
        key_mgr.get_key_nowait.side_effect = [None, None, ovladacka.keyboard_manager.TerminationRequested()]
        data_writer = mock.Mock()

        ovladacka._run_loop(robot_conn, key_mgr, mock.Mock(), data_writer, mock.Mock())

        self.assertEqual(data_writer.flush_stale.call_count, 3)
        data_writer.write.assert_not_called()


if __name__ == '__main__':
    unittest.main()
