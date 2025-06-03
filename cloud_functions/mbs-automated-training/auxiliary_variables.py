IDENTIFIERS = ['execution_date_time', 'cusip', 'rdid', 'trade_id']
TRADE_HISTORY = ['recent']
TRADE_SPECIFIC_FEATURES = ['change_indicator', 'quantity_indicator']    # features not in the reference data or trade history
TRADE_HISTORY_FEATURES = ['price', 'quantity', 'execution_date_time', 'trade_type']
TRADE_HISTORY_FEATURES_POST_PROCESSING = [f'last_{feature}' if feature != 'execution_date_time' else 'last_seconds_ago' for feature in TRADE_HISTORY_FEATURES]    # put `last_` prefix on all of the features an replace `execution_date_time` with `last_seconds_ago`

SPLIT = 0.9    # (0.9 * 0.9) 81% training, (0.9 * 0.1) 9% validation, (0.1) 10% test
LIGHTGBM_MODEL_TRAINING_PARAMETERS = {
    'objective': 'regression',
    'metric': 'l1',    # mean absolute error
    'verbosity': -1    # no print messages at all (except critical errors)
}