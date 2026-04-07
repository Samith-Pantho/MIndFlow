from database import Base, engine
from iLogger import Logger

logger = Logger("MindFlow:backend")

logger.info("Creating tables...")
Base.metadata.create_all(bind=engine)
logger.info("Done.")
