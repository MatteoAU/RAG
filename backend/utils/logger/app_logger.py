import logging
import sys
from pathlib import Path
from logging.handlers import RotatingFileHandler
from utils.config.settings import get_settings

settings = get_settings()

class LoggerSetup:
    def __init__(self):
        self.log_level = logging.DEBUG if settings.debug else logging.INFO
        self.log_file = str(Path(__file__).parent.parent.parent / "app.log")
        self.logger = None

    def setup_logger(self, name: str = "RAG") -> logging.Logger:
        if self.logger:
            return self.logger

        logger = logging.getLogger(name)
        logger.setLevel(self.log_level)

        if logger.handlers:
            return logger

        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s",
            datefmt='%Y-%m-%d %H:%M:%S'
        )

        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(self.log_level)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

        log_path = Path(self.log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = RotatingFileHandler(
            self.log_file,
            maxBytes=10_485_760,
            backupCount=5,
            encoding='utf-8'
        )
        file_handler.setLevel(self.log_level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        self.logger = logger
        return logger


logger_setup = LoggerSetup()
logger = logger_setup.setup_logger()


def get_logger() -> logging.Logger:
    return logger
