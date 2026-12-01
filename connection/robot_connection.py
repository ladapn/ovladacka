from abc import ABC, abstractmethod


class ConnectionLostError(RuntimeError):
    """
    Raised when the connection to robot is lost or stops responding while in use
    """
    pass


class RobotConnection(ABC):
    """
    Abstract class defining interface for connection to robot.
    """
    @abstractmethod
    def connect(self, number_of_retries=3):
        """
        Initiate connection to robot
        :param int number_of_retries: Total number of attempts to connect, if connection cannot be established,
        defaults to 3
        :return True if connection established, False if connection cannot be established
        """
        pass

    @abstractmethod
    def wait_for_notifications(self, timeout):
        """
        Wait for notification that there are new data from robot available. The method blocks until
        new data is available, or until maximal waiting time elapses
        :param float timeout: maximal waiting time in seconds
        :return True if data received, False in case of timeout
        :raises ConnectionLostError: if the connection was lost and no received data are left
        """
        pass

    @abstractmethod
    def write(self, data):
        """
        Send data to robot
        :param bytes data: data to be sent
        :raises ConnectionLostError: if the data cannot be sent
        """
        pass

    @abstractmethod
    def disconnect(self):
        """
        Disconnects from robot
        """
        pass

    def __enter__(self):
        """Context manager entry method - tries to connect to robot, if connection cannot be established, raises RuntimeError""" 
        if not self.connect():
            raise RuntimeError('Failed to connect to robot')
        
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """
        If context manager is exited, disconnect from robot
        """
        self.disconnect()

