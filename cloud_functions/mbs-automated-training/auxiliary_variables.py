'''
Author: Mitas Ray
Date: 2025-04-15
Last Editor: Mitas Ray
Last Edit Date: 2025-06-10
'''
PROCESSED_DATA_PICKLE_FILENAME = 'processed_data.pkl'
ENCODERS_PICKLE_FILENAME = 'encoders.pkl'

IDENTIFIERS = ['execution_date_time', 'dissemination_date', 'cusip', 'rdid', 'trade_id']
TRADE_HISTORY = ['recent']
TRADE_SPECIFIC_FEATURES = ['change_indicator', 'quantity_indicator']    # features not in the reference data or trade history
TRADE_HISTORY_FEATURES = ['price', 'quantity', 'execution_date_time', 'trade_type']
TRADE_HISTORY_FEATURES_POST_PROCESSING = [f'last_{feature}' if feature != 'execution_date_time' else 'last_seconds_ago' for feature in TRADE_HISTORY_FEATURES]    # put `last_` prefix on all of the features an replace `execution_date_time` with `last_seconds_ago`
FEATURES_NOT_USED_FOR_PREDICTION = IDENTIFIERS + TRADE_HISTORY + TRADE_SPECIFIC_FEATURES

MATERIALIZED_TRADE_HISTORY_TABLE_NAME = 'mbs_auxiliary_views.mbs_materialized_trade_history'
QUERY_FEATURES = [
    'CUSIP', 
    'rdid', 
    'trade_id',    # RTRS control number equivalent
    'trade_type',    # Trade direction that we create
    'quantity', 
    'price', 
    'execution_date_time',    # trade_datetime equivalent; matches the date and time on https://www.finra.org/finra-data/fixed-income/mbs/trade
    'dissemination_date',    # publish_datetime equivalent
    'quantity_indicator', 
    'recent',    # trade history
    'coupon', 
    'wac', 
    'wam', 
    'wala', 
    'average_loan_size', 
    'loan_to_value', 
    'agency', 
    'mortgage_product', 
    'amortization_type', 
    'change_indicator', 
    'message_seq_number'
]

SPLIT = 0.9    # (0.9 * 0.9) 81% training, (0.9 * 0.1) 9% validation, (0.1) 10% test
LIGHTGBM_MODEL_TRAINING_PARAMETERS = {
    'objective': 'regression',
    'metric': 'l1',    # mean absolute error
    'verbosity': -1    # no print messages at all (except critical errors)
}
