import csv
from abc import ABC, abstractmethod

# Number of incomplete ultrasound rows held in memory; when exceeded, the oldest one is written without waiting for its
# missing measurements (e.g. a sensor that stopped reporting)
MAX_PENDING_ROWS = 8


class PacketWriter(ABC):
    """
    Interface defining packet writers
    """
    @abstractmethod
    def write_packet(self, packet_id, packet_data):
        """
        Store packet data somewhere (file, database...)
        :param packet_id: packet id
        :param packet_data: list of values of packet fields
        """
        pass

    @abstractmethod
    def close(self):
        """
        Perform operation needed before writer lifetime ends - usually close a file 
        """
        pass


class USNDPacketWriter(PacketWriter):
    """
    Writer for ultrasound measurement packets. Measurements with the same timestamp are aggregated into one csv row,
    which is written to disk as soon as it is complete, so that data are not lost if the program terminates abruptly
    """
    def __init__(self, path, usnd_packet_ids):
        """
        Constructor method
        :param path: path including name of the output file without extension
        :param usnd_packet_ids: list of all packet ids that can contain ultrasound measurement data, in order of
        columns front, right_front, right_center, right_back
        """
        # Rows not written yet, keyed by timestamp, in order of their first measurement
        self.pending_rows = {}
        self.usnd_packet_ids = usnd_packet_ids
        self.closed = False
        self.usnd_file = open(path + '.csv', 'w', newline='')
        self.usnd_csv = csv.writer(self.usnd_file)
        self.usnd_csv.writerow(['tick_ms', 'front', 'right_front', 'right_center', 'right_back', 'right_min'])
        self.usnd_file.flush()

    def write_packet(self, packet_id, packet_data):
        """
        Add measurement to its row; once the row is complete, write it (and any older incomplete rows) to the file.
        If more than MAX_PENDING_ROWS rows are incomplete, write the oldest one anyway
        :param packet_id: packet id
        :param packet_data: list of values of packet fields
        """
        timestamp = packet_data[1]
        measurement = packet_data[2]
        if timestamp not in self.pending_rows:
            self.pending_rows[timestamp] = dict.fromkeys(self.usnd_packet_ids, None)
        self.pending_rows[timestamp][packet_id] = measurement

        if None not in self.pending_rows[timestamp].values():
            # Older rows still missing a measurement are not going to be completed anymore, write them as well
            self._write_rows_until(timestamp)
        elif len(self.pending_rows) > MAX_PENDING_ROWS:
            # Do not wait forever for measurements that may never come, write the oldest row
            self._write_rows_until(next(iter(self.pending_rows)))

    def _write_rows_until(self, last_timestamp=None):
        """
        Write pending rows in order up to and including the one with last_timestamp (all rows if None) and flush
        """
        for timestamp in list(self.pending_rows):
            measurements = list(self.pending_rows.pop(timestamp).values())
            right_values = [value for value in measurements[1:] if value is not None]
            right_min = min(right_values) if right_values else None
            self.usnd_csv.writerow([timestamp] + measurements + [right_min])
            if timestamp == last_timestamp:
                break
        self.usnd_file.flush()

    def close(self):
        """
        Write remaining incomplete rows and close the output csv file
        """
        if not self.closed:
            self._write_rows_until()
            self.usnd_file.close()
            self.closed = True


class StatusPacketWriter(PacketWriter):
    def __init__(self, path, header):
        """
        Constructor method
        :param str path: path including name of the output file without extension
        :param list[str] header: list of strings corresponding to names of columns in csv header
        """
        self.status_file = open(path + '.csv', 'w', newline='')
        self.status_csv = csv.writer(self.status_file)
        self.status_csv.writerow(header)

    def write_packet(self, packet_id, packet_data):
        """
        Write packet data to csv file and flush it, so that data are not lost if the program terminates abruptly
        :param int packet_id: packed id, currently not used
        :param packet_data: list of values of packet fields
        :return:
        """
        self.status_csv.writerow(packet_data)
        self.status_file.flush()

    def close(self):
        """
        Close the output csv file
        """
        self.status_file.close()

