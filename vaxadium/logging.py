from pathlib import Path
import logging

logger = logging.getLogger()
def add_logging_handlers(filename = 'vaxadium.log'):
    path = Path(filename).expanduser().absolute()
    f_handler = logging.FileHandler(path, mode='w')
    f_handler.setLevel(logging.DEBUG)
    f_format = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    f_handler.setFormatter(f_format)
    logger.setLevel(logging.DEBUG)
    logger.addHandler(f_handler)
    logger.info('log file handler added')




