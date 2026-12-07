import os
import tempfile
import unittest
from unittest.mock import call, mock_open, patch

from ovladacka.data_writers import packet_writer

USND_COLUMNS = ['front', 'right_front', 'right_center', 'right_back']
USND_HEADER = 'tick_ms,front,right_front,right_center,right_back,right_min'


def read_lines(path):
    with open(path + '.csv', 'r', encoding='utf-8') as csv_file:
        return csv_file.read().splitlines()


class PacketWriterTestCase(unittest.TestCase):
    def test_status_packet_writer(self):
        expected_calls = [call('id,tick_ms,commit_id,battery_v_adc,total_i_adc,motor_i_adc,crc\r\n'),
                          call('80,433439,178771540,117,0,0,142\r\n')]

        with patch('ovladacka.data_writers.packet_writer.open', mock_open()) as mocked_file:
            header = ['id', 'tick_ms', 'commit_id', 'battery_v_adc', 'total_i_adc', 'motor_i_adc', 'crc']
            status_writer = packet_writer.StatusPacketWriter('/mock/path', header)

            status_writer.write_packet(80, [80, 433439, 178771540, 117, 0, 0, 142])
            status_writer.close()

        mocked_file().write.assert_has_calls(expected_calls)

    def test_status_packet_writer_writes_before_close(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, 'status')
            status_writer = packet_writer.StatusPacketWriter(path, ['id', 'tick_ms'])
            status_writer.write_packet(80, [80, 433439])

            # Data must be on disk even if close() is never reached (e.g. crash)
            self.assertEqual(read_lines(path), ['id,tick_ms', '80,433439'])
            status_writer.close()

    def test_usnd_packet_writer_writes_complete_row_before_close(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, 'usnd')
            ultrasound_writer = packet_writer.USNDPacketWriter(path, [100, 101, 102, 103], USND_COLUMNS)
            ultrasound_writer.write_packet(100, [100, 35267, 117, 91])
            ultrasound_writer.write_packet(101, [101, 35267, 100, 91])
            ultrasound_writer.write_packet(102, [102, 35267, 101, 91])

            # Row is not complete yet
            self.assertEqual(read_lines(path), [USND_HEADER])

            ultrasound_writer.write_packet(103, [103, 35267, 102, 91])
            self.assertEqual(read_lines(path), [USND_HEADER, '35267,117,100,101,102,100'])
            ultrasound_writer.close()

    def test_usnd_packet_writer_writes_older_incomplete_rows(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, 'usnd')
            ultrasound_writer = packet_writer.USNDPacketWriter(path, [100, 101, 102, 103], USND_COLUMNS)
            # Packet 101 for tick 100 was lost
            ultrasound_writer.write_packet(100, [100, 100, 50, 91])
            ultrasound_writer.write_packet(102, [102, 100, 30, 91])
            ultrasound_writer.write_packet(103, [103, 100, 40, 91])
            for packet_id, value in zip([100, 101, 102, 103], [51, 31, 41, 21]):
                ultrasound_writer.write_packet(packet_id, [packet_id, 200, value, 91])

            self.assertEqual(read_lines(path), [USND_HEADER, '100,50,,30,40,30', '200,51,31,41,21,21'])
            ultrasound_writer.close()

    def test_usnd_packet_writer_writes_rows_when_sensor_never_reports(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, 'usnd')
            ultrasound_writer = packet_writer.USNDPacketWriter(path, [100, 101, 102, 103], USND_COLUMNS)
            # Sensor 103 never reports, so no row ever completes
            tick_count = 1000
            for tick in range(tick_count):
                for packet_id in [100, 101, 102]:
                    ultrasound_writer.write_packet(packet_id, [packet_id, tick, packet_id - 90, 91])

            # Before close(), all but the last MAX_PENDING_ROWS rows must be on disk
            written_ticks = tick_count - packet_writer.MAX_PENDING_ROWS
            expected_rows = [f'{tick},10,11,12,,11' for tick in range(written_ticks)]
            self.assertEqual(read_lines(path), [USND_HEADER] + expected_rows)
            self.assertEqual(len(ultrasound_writer.pending_rows), packet_writer.MAX_PENDING_ROWS)

            ultrasound_writer.close()
            self.assertEqual(read_lines(path), [USND_HEADER] + [f'{tick},10,11,12,,11' for tick in range(tick_count)])

    def test_usnd_packet_writer_flush_stale(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, 'usnd')
            ultrasound_writer = packet_writer.USNDPacketWriter(path, [100, 101, 102, 103], USND_COLUMNS)
            # Incomplete rows for ticks 10 and 20 first seen at host time 100.0 and 100.2, tick 30 at 100.6
            with patch('ovladacka.data_writers.packet_writer.time.monotonic', side_effect=[100.0, 100.2, 100.6]):
                ultrasound_writer.write_packet(100, [100, 10, 1, 91])
                ultrasound_writer.write_packet(100, [100, 20, 2, 91])
                ultrasound_writer.write_packet(101, [101, 10, 3, 91])
                ultrasound_writer.write_packet(100, [100, 30, 4, 91])

            # Nothing is old enough yet
            ultrasound_writer.flush_stale(now=100.0 + packet_writer.MAX_PENDING_AGE_S)
            self.assertEqual(read_lines(path), [USND_HEADER])

            # Ticks 10 and 20 are old, tick 30 is young; order is kept
            ultrasound_writer.flush_stale(now=100.8)
            self.assertEqual(read_lines(path), [USND_HEADER, '10,1,3,,,3', '20,2,,,,'])
            self.assertEqual(list(ultrasound_writer.pending_rows), [30])

            ultrasound_writer.flush_stale(now=101.2)
            self.assertEqual(read_lines(path), [USND_HEADER, '10,1,3,,,3', '20,2,,,,', '30,4,,,,'])
            self.assertEqual(ultrasound_writer.pending_since, {})
            ultrasound_writer.close()

    def test_status_packet_writer_flush_stale_does_nothing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, 'status')
            status_writer = packet_writer.StatusPacketWriter(path, ['id', 'tick_ms'])
            status_writer.flush_stale()
            status_writer.close()
            self.assertEqual(read_lines(path), ['id,tick_ms'])

    def test_usnd_packet_writer_close_writes_incomplete_rows(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, 'usnd')
            ultrasound_writer = packet_writer.USNDPacketWriter(path, [100, 101, 102, 103], USND_COLUMNS)
            ultrasound_writer.write_packet(100, [100, 35267, 117, 91])
            ultrasound_writer.write_packet(101, [101, 35267, 100, 91])
            ultrasound_writer.close()
            # Closing again must not fail nor write anything
            ultrasound_writer.close()

            self.assertEqual(read_lines(path), [USND_HEADER, '35267,117,100,,,100'])

    def test_usnd_packet_writer_close_without_data(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, 'usnd')
            ultrasound_writer = packet_writer.USNDPacketWriter(path, [100, 101, 102, 103], USND_COLUMNS)
            ultrasound_writer.close()

            output_path = path + '.csv'
            self.assertTrue(os.path.exists(output_path))

            with open(output_path, 'r', encoding='utf-8') as csv_file:
                content = csv_file.read()

            self.assertIn('tick_ms,front,right_front,right_center,right_back,right_min', content)
            self.assertEqual(content.strip(), 'tick_ms,front,right_front,right_center,right_back,right_min')

    def test_usnd_packet_writer_pending_rows(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            ultrasound_writer = packet_writer.USNDPacketWriter(os.path.join(temp_dir, 'usnd'), [100, 101, 102, 103],
                                                               USND_COLUMNS)
            ultrasound_writer.write_packet(100, [100, 35267, 117, 91])
            ultrasound_writer.write_packet(101, [101, 35267, 100, 91])

            self.assertDictEqual({35267: {100: 117, 101: 100, 102: None, 103: None}}, ultrasound_writer.pending_rows)
            ultrasound_writer.close()

    def test_usnd_packet_writer_columns_from_header(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, 'usnd')
            # Ids are not 100-103 and not sorted; columns follow the given order
            ultrasound_writer = packet_writer.USNDPacketWriter(path, [7, 5, 6], ['ahead', 'left', 'right'])
            ultrasound_writer.write_packet(5, [5, 10, 20, 0])
            ultrasound_writer.write_packet(6, [6, 10, 15, 0])
            self.assertEqual(read_lines(path), ['tick_ms,ahead,left,right,right_min'])
            ultrasound_writer.write_packet(7, [7, 10, 30, 0])
            ultrasound_writer.write_packet(7, [7, 20, 31, 0])
            ultrasound_writer.close()
            self.assertEqual(read_lines(path), ['tick_ms,ahead,left,right,right_min', '10,30,20,15,15', '20,31,,,'])

    def test_usnd_packet_writer_column_count_mismatch(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, 'usnd')
            with self.assertRaises(ValueError):
                packet_writer.USNDPacketWriter(path, [100, 101], ['front'])
            # No output file is created when the arguments are invalid
            self.assertFalse(os.path.exists(path + '.csv'))


if __name__ == '__main__':
    unittest.main()
