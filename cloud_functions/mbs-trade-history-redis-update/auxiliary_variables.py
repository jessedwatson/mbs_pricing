import os
import redis
from datetime import datetime
from pytz import timezone


MULTIPROCESSING = False

_redis_port = '6379'

_trade_history_redis_host = os.environ.get('REDISHOST', '10.76.97.155')
trade_history_redis_client = redis.Redis(host=_trade_history_redis_host, port=_redis_port, db=0)
trade_history_metadata_redis_client = redis.Redis(host=_trade_history_redis_host, port=_redis_port, db=1) #using db 1 for metadata to avoid conflicts with the main trade history in db 0


EASTERN = timezone('US/Eastern')

YEAR_MONTH_DAY = '%Y-%m-%d'
HOUR_MIN_SEC = '%H:%M:%S'

DATETIME_FAR_INTO_FUTURE = datetime(2100, 1, 1, 0, 0, 0, 0)

MAX_NUM_TRADES_IN_HISTORY = 32

MAX_NUM_TRADES_IN_SIMILAR_TRADE_HISTORY = 64    # wanted a value larger than 32 in case the last many trades were from the same CUSIP and so chose the next power of 2

MAX_NUM_DAYS_FOR_TRADES_IN_HISTORY = 390    # number of days for which if there are more than `MAX_NUM_TRADES_IN_HISTORY` for a particular CUSIP, then we keep only those that are within `MAX_NUM_DAYS_FOR_TRADES_IN_HISTORY` from the current datetime for the trade history redis; similar logic for the similar trade history redis; this value should be the same as `MAX_NUM_DAYS_FOR_REFERENCE_DATA_POINT_IN_TIME` in `cloud_functions/reference_data_redis_update/main.py`
MAX_TRADES_USED_IN_MODEL = 5    # yield spread with similar trades model uses 5 trades in the history, dollar price model uses 2 trades in the history, and so this value is max(2, 5) = 5

NUM_OF_MONTHS_IN_YEAR = 12
NUM_OF_WEEKS_IN_YEAR = 52
NUM_OF_DAYS_IN_YEAR = 360

FEATURES_FOR_EACH_TRADE_IN_HISTORY = {
    'cusip': 'STRING',
    'TRACE_INST_ORDR_ASC': 'INTEGER',
    'TRACE_INST_ORDR_DESC': 'INTEGER',
    'as_of_indicator': 'STRING',
    'ats_indicator': 'STRING',
    'bsym': 'STRING',
    'change_indicator': 'STRING',
    'contra_party_type': 'STRING',
    'corrected_dissemination_date': 'TIMESTAMP',
    'corrected_message_seq_number': 'INTEGER',
    'dissemination_date': 'TIMESTAMP',
    'exchange': 'STRING',
    'execution_date_time': 'DATETIME',
    'factor': 'FLOAT',
    'finra_created_date': 'DATETIME',
    'finra_trade_type_id': 'INTEGER',
    'high_price': 'FLOAT',
    'last_sale_price': 'FLOAT',
    'low_price': 'FLOAT',
    'mbs_message_type': 'INTEGER',
    'message_seq_number': 'INTEGER',
    'original_dissemination_date': 'TIMESTAMP',
    'original_message_seq_number': 'INTEGER',
    'price': 'FLOAT',
    'quantity': 'INTEGER',
    'quantity_indicator': 'STRING',
    'rdid': 'STRING',
    'rdid_to_cusip_valid_from_date': 'DATETIME',
    'rdid_to_cusip_valid_to_date': 'DATETIME',
    'remuneration': 'STRING',
    'reporting_party_side': 'INTEGER',
    'reporting_party_type': 'STRING',
    'sale_condition_3': 'STRING',
    'sale_condition_4': 'STRING',
    'settlement_date': 'DATE',
    'special_price_indicator': 'STRING',
    'sub_product_type': 'STRING',
    'symbol': 'STRING',
    'trace_cusip': 'STRING',
    'trace_valid_from_date': 'TIMESTAMP',
    'trace_valid_to_date': 'TIMESTAMP',
    'trade_id': 'STRING',
    'trade_type': 'STRING'
}