'''
Author: Jesse Watson
Date: 2025-05-22
Last Editor: Jesse Watson
Last Edit Date: 2025-06-10
'''


import functions_framework

import os
from datetime import datetime
import pickle

import numpy as np
import pandas as pd

from google.cloud import bigquery



from auxiliary_variables import DATETIME_FAR_INTO_FUTURE, \
                                EASTERN, \
                                YEAR_MONTH_DAY, \
                                HOUR_MIN_SEC, \
                                FEATURES_FOR_EACH_TRADE_IN_HISTORY, \
                                NUM_OF_DAYS_IN_YEAR, \
                                MAX_TRADES_USED_IN_MODEL, \
                                MAX_NUM_DAYS_FOR_TRADES_IN_HISTORY, \
                                MAX_NUM_TRADES_IN_HISTORY, \
                                trade_history_redis_client, \
                                trade_history_metadata_redis_client
from auxiliary_functions import function_timer, run_five_times_before_raising_redis_connector_error, diff_in_days_two_dates, upload_to_redis_using_mset, sqltodf


def get_sequence_key(timestamp):
    '''Return the Redis key for storing the latest MBS trade sequence number for a given day.'''
    return f"mbs:latest_sequence:{timestamp.strftime(YEAR_MONTH_DAY)}"

def get_latest_sequence_number(timestamp):
    '''Retrieve the latest sequence number for the given day.'''
    key = get_sequence_key(timestamp)
    value = get_value_for_key_in_redis(trade_history_metadata_redis_client, key) 
    number = int(value) if value is not None else -1
    print(f"[Redis GET] {key} = {number}")
    return number, key

def update_latest_sequence_number(key: str, value: int):
    '''Update the latest sequence number in Redis.'''
    trade_history_metadata_redis_client.set(key, value)
    print(f"[Redis SET] {key} = {value}")

@function_timer
def get_mbs_trade_messages_from_bq(beginning_sequence_number, publish_date):
    df = sqltodf(f'''
        SELECT CUSIP as cusip, * except(CUSIP) FROM eng-reactor-287421.mbs_auxiliary_views.trace_with_cusip
        WHERE DATE(dissemination_date) = '{publish_date}'
          AND message_seq_number > {beginning_sequence_number}
        ORDER BY message_seq_number DESC 
    ''')
    latest = int(df.message_seq_number.max()) if not df.empty else beginning_sequence_number
    return df, latest

@function_timer
def get_mbs_trade_messages():
    now = datetime.now(EASTERN).replace(microsecond=0)
    print(f"[INFO] Current timestamp: {now}")

    beginning_seq, redis_key = get_latest_sequence_number(now)
    messages_df, latest_seq = get_mbs_trade_messages_from_bq(beginning_seq, now.date())

    if messages_df.empty:
        print(f"[INFO] No new messages since sequence {beginning_seq}")
    else:
        print(f"[INFO] Retrieved {len(messages_df)} messages since sequence {beginning_seq}")
        print(messages_df.head())

    return messages_df, latest_seq, redis_key


#The following functions up to main were copied and/or modified from https://github.com/Ficc-ai/ficc/blob/ac3f8561883092f9080d94e6d6ff16a747d6b1ed/cloud_functions/fast-trade-history-redis-update-v2/main.py#L305

@run_five_times_before_raising_redis_connector_error
def key_exists_in_redis(redis_client, key):
    '''Created this one line function solely to use the decorator: `run_five_times_before_raising_redis_connector_error`.'''
    return redis_client.exists(key)


@run_five_times_before_raising_redis_connector_error
def get_value_for_key_in_redis(redis_client, key):
    '''Created this one line function solely to use the decorator: `run_five_times_before_raising_redis_connector_error`.'''
    return redis_client.get(key)

def create_trade_history_numpy_array(trade_history_df, max_num_trades):
    trade_history_df = trade_history_df.drop_duplicates(subset='trade_id', keep='first')    # keep the most recently published `trade_id` which we can assume is in descending order of 'dissmination_date' and 'message_seq_number' due to the `.sort_values(...)` statement above
    trade_history_df = trade_history_df[trade_history_df['mbs_message_type'] != 2]    # drop all cancelled trades
    trade_history_df = trade_history_df.sort_values(by=['execution_date_time', 'dissemination_date', 'message_seq_number'], ascending=False)

    current_date_as_datetime = datetime.now(EASTERN).replace(hour=23, minute=59, second=59, microsecond=999999).replace(tzinfo=None)    # set every field not pertaining to the day to be the end of day; set `tzinfo=None` so that we can compute the difference with `trade_datetime` otherwise the following error occurs: `TypeError: Cannot subtract tz-naive and tz-aware datetime-like objects.`
    older_than_max_num_days = diff_in_days_two_dates(current_date_as_datetime, trade_history_df['execution_date_time'], convention='exact') > MAX_NUM_DAYS_FOR_TRADES_IN_HISTORY + 1    # add 1 since the current_date_as_datetime sets all of the values to be the end of the day for the current date
    idx_of_most_recent_trade_older_than_max_num_days = np.argmax(older_than_max_num_days.values) if older_than_max_num_days.any() else len(trade_history_df)    # `np.argmax(series.values)` returns the position of the first `True` value: https://stackoverflow.com/questions/16243955/numpy-first-occurrence-of-value-greater-than-existing-value
    return trade_history_df.head(max(idx_of_most_recent_trade_older_than_max_num_days + MAX_TRADES_USED_IN_MODEL, max_num_trades)).to_numpy()    # keep a trade if the trade is before `MAX_NUM_DAYS_FOR_TRADES_IN_HISTORY` or if the trade is one of the `max_num_trades` most recent trades; also ensures that for a trade that is within `MAX_NUM_DAYS_FOR_TRADES_IN_HISTORY`, we have the `MAX_TRADES_USED_IN_MODEL` most recent trades from that point to be used in the model if we were to do point in time pricing from that point

def get_key_trade_history_pair(key, trade_history, redis_client, max_num_trades, key_transform_func=None, verbose=False, keep_cusip_in_trade_history=False):
    '''`key_transform_func` is helpful in turning a tuple into a primitive type (e.g. string) that can be 
    used as a key for Redis. Redis does not allow tuples to be used as keys.'''
    if key_transform_func is not None: key = key_transform_func(key)
    if verbose: print(f'Calling get_key_trade_history_pair(...) with key={key} and trade_history:\n{trade_history.to_markdown()}')
    features_for_each_trade_in_history = list(FEATURES_FOR_EACH_TRADE_IN_HISTORY.keys())
    if keep_cusip_in_trade_history: features_for_each_trade_in_history.append('cusip')
    trade_history = trade_history[features_for_each_trade_in_history]    # this procedure cannot be done outside of this function since it removes the `cusip` field
    if key_exists_in_redis(redis_client, key):
        old_trade_history = get_value_for_key_in_redis(redis_client, key)
        try:
            old_trade_history = pd.DataFrame(pickle.loads(old_trade_history), columns=features_for_each_trade_in_history)
        except Exception as e:
            print(f'Unable to load old trade history for key: {key} from redis. {type(e)}: {e}')
            print('old_trade_history:\n', pd.DataFrame(pickle.loads(old_trade_history)))
            raise e
        trade_history = pd.concat([trade_history, old_trade_history], ignore_index=True)
    return key, create_trade_history_numpy_array(trade_history, max_num_trades)

@function_timer
def update_trade_history_redis(new_trades, verbose=False):
    '''Update the redis corresponding to the trade history with the rows from `new_trades`. If the CUSIP does not exist 
    in the redis, then create the trade history starting from this trade(s). If the CUSIP does exist, then check if 
    there are new messages for old `trade_id` and substitute those new messages for the old ones. If the 
    `mbs_message_type` is 2 , remove the trade, otherwise, replace the old message with the newest message. Add 
    new trades to the dataframe in descending order of `trade_datetime`.
    NOTE: 0 is an instruction or the first trade message. 2 is to cancel the trade. We see here the trade messages 
    have the same information. '1 indicates modification. '''
    get_cusip_trade_history_pair_caller = lambda cusip, df: get_key_trade_history_pair(cusip, df, trade_history_redis_client, MAX_NUM_TRADES_IN_HISTORY, verbose=verbose)
    # if MULTIPROCESSING:    # this procedure takes less than 1 second during testing, so no need to parallelize this with `multiprocess`
    #     with mp.Pool() as pool_object:    # using template from https://docs.python.org/3/library/multiprocessing.html
    #         cusip_trade_history_pairs = pool_object.starmap(get_cusip_trade_history_pair_caller, new_trades.groupby('cusip'))    # need to use starmap since `get_cusip_trade_history_pair_caller` has multiple arguments: https://stackoverflow.com/questions/5442910/how-to-use-multiprocessing-pool-map-with-multiple-arguments
    # else:
    cusip_trade_history_pairs = [get_cusip_trade_history_pair_caller(cusip, df_for_cusip) for cusip, df_for_cusip in new_trades.groupby('cusip')]

    upload_to_redis_using_mset(cusip_trade_history_pairs, trade_history_redis_client, 'trade history redis')
    return cusip_trade_history_pairs

@function_timer
def main(request):
    df,latest_seq, redis_key = get_mbs_trade_messages()
    if len(df)== 0:
        print(f'No new trades since latest sequence number {latest_seq}')
        return 'SUCCESS'
    df = df.sort_values(by=['dissemination_date', 'message_seq_number'], ascending=False)
    cusip_trade_history_pairs = update_trade_history_redis(df)
    update_latest_sequence_number(redis_key, latest_seq)
    return 'SUCCESS'