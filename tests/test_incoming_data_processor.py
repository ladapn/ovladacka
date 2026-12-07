import logging
import unittest

from ovladacka.data_parsers import incoming_data_processor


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

    def test_process_incoming_bad_checksum(self):
        packet_definition = {100: {"structure": "<BIIB",
                                   "length": 10},
                             80: {"structure": "<BIIHHHB",
                                  "length": 16}
                             }
        input_data_processor = incoming_data_processor.InputDataProcessor(packet_definition)
        with self.assertLogs(incoming_data_processor.logger, logging.WARNING) as logs:
            input_data_processor.process_incoming_data(data=b'd\xc3\x89\x00\x00u\x00\x00\x006')
        self.assertIn('Broken checksum found, Packet ID: 100', logs.output[0])

    def test_process_incoming_stray_id_byte_before_packet(self):
        packet_definition = {100: {"structure": "<BIIB",
                                   "length": 10},
                             80: {"structure": "<BIIHHHB",
                                  "length": 16}
                             }
        input_data_processor = incoming_data_processor.InputDataProcessor(packet_definition)
        # b'd' == 100 is a known packet ID, but it is just a stray byte, the real packet follows it
        with self.assertLogs(incoming_data_processor.logger, logging.WARNING) as logs:
            processed_data = input_data_processor.\
                process_incoming_data(data=b'dP\x1f\x9d\x06\x00T\xd6\xa7\nu\x00\x00\x00\x00\x00\x8e')

        self.assertIn('Broken checksum found, Packet ID: 100', logs.output[0])
        self.assertEqual(processed_data, [(80, [80, 433439, 178771540, 117, 0, 0, 142])])

    def test_process_incoming_stray_id_byte_between_packets(self):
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

    def test_raw_data_logged_at_debug_level(self):
        input_data_processor = incoming_data_processor.InputDataProcessor({})
        with self.assertLogs(incoming_data_processor.logger, logging.DEBUG) as logs:
            input_data_processor.process_incoming_data(data=b'\x01\x02')
        self.assertEqual(logs.records[0].levelno, logging.DEBUG)
        self.assertIn("b'\\x01\\x02'", logs.output[0])

    def test_raw_data_not_logged_at_info_level(self):
        input_data_processor = incoming_data_processor.InputDataProcessor({})
        with self.assertNoLogs(incoming_data_processor.logger, logging.INFO):
            input_data_processor.process_incoming_data(data=b'\x01\x02')


if __name__ == '__main__':
    unittest.main()
