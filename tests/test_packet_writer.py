import os
import tempfile
import unittest
from unittest.mock import patch, mock_open, call
from data_writers import packet_writer

USND_COLUMNS = ['front', 'right_front', 'right_center', 'right_back']


class PacketWriterTestCase(unittest.TestCase):
    def test_status_packet_writer(self):
        expected_calls = [call('id,tick_ms,commit_id,battery_v_adc,total_i_adc,motor_i_adc,crc\r\n'),
                          call('80,433439,178771540,117,0,0,142\r\n')]

        with patch('data_writers.packet_writer.open', mock_open()) as mocked_file:
            header = ['id', 'tick_ms', 'commit_id', 'battery_v_adc', 'total_i_adc', 'motor_i_adc', 'crc']
            status_writer = packet_writer.StatusPacketWriter('/mock/path', header)

            status_writer.write_packet(80, [80, 433439, 178771540, 117, 0, 0, 142])
            status_writer.close()

        mocked_file().write.assert_has_calls(expected_calls)

    def test_usnd_packet_writer(self):
        ultrasound_writer = packet_writer.USNDPacketWriter('/mock/path', [100, 101, 102, 103], USND_COLUMNS)
        ultrasound_writer.write_packet(100, [100, 35267, 117, 91])
        ultrasound_writer.write_packet(101, [101, 35267, 100, 91])

        expected_dict = {35267: {100: 117,
                                 101: 100,
                                 102: None,
                                 103: None}
                         }

        self.assertDictEqual(expected_dict, ultrasound_writer.data_frame_dict)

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

    def test_usnd_packet_writer_column_count_mismatch(self):
        with self.assertRaises(ValueError):
            packet_writer.USNDPacketWriter('/mock/path', [100, 101], ['front'])




if __name__ == '__main__':
    unittest.main()
