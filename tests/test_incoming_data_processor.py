import io
import unittest
import unittest.mock
from data_parsers import incoming_data_processor


class InputDataProcessorTestCase(unittest.TestCase):
    def test_process_incoming_data(self):
        packet_definition = {100: {"structure": "<BIIB",
                                   "length": 10},
                             80: {"structure": "<BIIHHHB",
                                  "length": 16}
                             }
        input_data_processor = incoming_data_processor.InputDataProcessor(packet_definition)

        processed_data = input_data_processor.process_incoming_data(data=b'P\x1f\x9d\x06\x00T\xd6\xa7\nu\x00\x00\x00'
                                                                         b'\x00\x00\x8ed\xc3\x89\x00\x00u\x00\x00\x00[')

        self.assertCountEqual(processed_data,
                              [(80, [80, 433439, 178771540, 117, 0, 0, 142]),
                               (100, [100, 35267, 117, 91])]
                              )

    def test_process_incoming_data_two_bursts(self):
        packet_definition = {100: {"structure": "<BIIB",
                                   "length": 10},
                             80: {"structure": "<BIIHHHB",
                                  "length": 16}
                             }
        input_data_processor = incoming_data_processor.InputDataProcessor(packet_definition)

        processed_data = input_data_processor.\
            process_incoming_data(data=b'P\x1f\x9d\x06\x00T\xd6\xa7\nu\x00\x00\x00\x00\x00\x8ed\xc3\x89')

        processed_data += input_data_processor.\
            process_incoming_data(data=b'\x00\x00u\x00\x00\x00[')

        self.assertCountEqual(processed_data,
                              [(80, [80, 433439, 178771540, 117, 0, 0, 142]),
                               (100, [100, 35267, 117, 91])]
                              )

    @unittest.mock.patch('sys.stdout', new_callable=io.StringIO)
    def test_process_incoming_bad_checksum(self, mock_stdout):
        packet_definition = {100: {"structure": "<BIIB",
                                   "length": 10},
                             80: {"structure": "<BIIHHHB",
                                  "length": 16}
                             }
        input_data_processor = incoming_data_processor.InputDataProcessor(packet_definition)
        processed_data = input_data_processor. \
            process_incoming_data(data=b'd\xc3\x89\x00\x00u\x00\x00\x006')
        self.assertTrue('Broken checksum found, Packet ID: 100' in mock_stdout.getvalue())

    @unittest.mock.patch('sys.stdout', new_callable=io.StringIO)
    def test_process_incoming_stray_id_byte_before_packet(self, mock_stdout):
        packet_definition = {100: {"structure": "<BIIB",
                                   "length": 10},
                             80: {"structure": "<BIIHHHB",
                                  "length": 16}
                             }
        input_data_processor = incoming_data_processor.InputDataProcessor(packet_definition)
        # b'd' == 100 is a known packet ID, but it is just a stray byte, the real packet follows it
        processed_data = input_data_processor.\
            process_incoming_data(data=b'dP\x1f\x9d\x06\x00T\xd6\xa7\nu\x00\x00\x00\x00\x00\x8e')

        self.assertTrue('Broken checksum found, Packet ID: 100' in mock_stdout.getvalue())
        self.assertEqual(processed_data, [(80, [80, 433439, 178771540, 117, 0, 0, 142])])

    @unittest.mock.patch('sys.stdout', new_callable=io.StringIO)
    def test_process_incoming_stray_id_byte_between_packets(self, mock_stdout):
        packet_definition = {100: {"structure": "<BIIB",
                                   "length": 10},
                             80: {"structure": "<BIIHHHB",
                                  "length": 16}
                             }
        input_data_processor = incoming_data_processor.InputDataProcessor(packet_definition)
        # Stray b'd' (100) between two valid packets must not swallow the second one
        processed_data = input_data_processor.\
            process_incoming_data(data=b'd\xc3\x89\x00\x00u\x00\x00\x00['
                                       b'd'
                                       b'P\x1f\x9d\x06\x00T\xd6\xa7\nu\x00\x00\x00\x00\x00\x8e')

        self.assertEqual(processed_data,
                         [(100, [100, 35267, 117, 91]),
                          (80, [80, 433439, 178771540, 117, 0, 0, 142])])


if __name__ == '__main__':
    unittest.main()
