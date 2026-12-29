from nvi_beheer.db.models.base import Base
from nvi_shared.config import ConfigDatabase
from nvi_shared.db import Database as SharedDatabase


class Database(SharedDatabase):
    def __init__(self, config_database: ConfigDatabase):
        super().__init__(config_database, Base.metadata)
