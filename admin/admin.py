from core.Utilities import sys_utils
import sqlalchemy

class AdminAccess:
    cached_engine_ref = {}

    @staticmethod
    def engine_wind():
        engine = sqlalchemy.create_engine("mssql+pymssql://bosera:bosera#9999@v-wind/wind_quant?charset=GB18030")

        return Aengine
