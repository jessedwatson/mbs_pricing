'''
Author: Jesse Watson
Date: 2025-05-22
Last Editor: Jesse Watson
Last Edit Date: 2025-06-10
'''

from functools import wraps
import time
import logging as python_logging    # to not confuse with google.cloud.logging
from datetime import timedelta, datetime
import redis
import pickle
import multiprocess as mp    # using `multiprocess` instead of `multiprocessing` because function to be called in `map` is in the same file as the function which is calling it: https://stackoverflow.com/questions/41385708/multiprocessing-example-giving-attributeerror

import urllib3
import requests

import pandas as pd
from pandas.api.types import is_datetime64_any_dtype as is_datetime

from google.cloud import storage, bigquery

from auxiliary_variables import  YEAR_MONTH_DAY, HOUR_MIN_SEC

bq_client = bigquery.Client()


def sqltodf(sql):
    """
    Executes a SQL query using the BigQuery client and returns the result as a pandas DataFrame.

    Note:
    - This function uses the default BigQuery client `.query().to_dataframe()` method, which is appropriate for MBS trade history update.
    - For large queries, consider using the BigQuery Storage API for better performance.
    """
    return bq_client.query(sql).to_dataframe()

# The following functions were copied from https://github.com/Ficc-ai/ficc/blob/ac3f8561883092f9080d94e6d6ff16a747d6b1ed/cloud_functions/fast-trade-history-redis-update-v2/auxiliary_functions.py#L27 onward. 

def function_timer(function_to_time):
    '''This function is to be used as a decorator. It will print out the execution time of `function_to_time`.'''
    @wraps(function_to_time)    # used to ensure that the function name is still the same after applying the decorator when running tests: https://stackoverflow.com/questions/6312167/python-unittest-cant-call-decorated-test
    def wrapper(*args, **kwargs):    # using the same formatting from https://docs.python.org/3/library/functools.html
        print(f'BEGIN {function_to_time.__name__}')
        start_time = time.time()
        result = function_to_time(*args, **kwargs)
        end_time = time.time()
        print(f'END {function_to_time.__name__}. Execution time: {timedelta(seconds=end_time - start_time)}')
        return result
    return wrapper

def run_multiple_times_before_raising_error(errors, max_runs):    # using the same formatting from https://stackoverflow.com/questions/10176226/how-do-i-pass-extra-arguments-to-a-python-decorator
    '''This function customizes the returned decorator for a custom list of `errors` and a number of `max_runs`.
    '''
    def run_multiple_times_before_failing(function):
        '''This function is to be used as a decorator. It will run `function` over and over again until it does not 
        raise an Exception for a maximum of `max_runs` (specified below) times. `max_runs = 1` is the same functionality 
        as not having this decorator. It solves the following problems: (1) GCP limits how quickly files can be 
        downloaded from buckets and raises an `SSLError` or a `KeyError` when the buckets are accessed too quickly in 
        succession, (2) redis infrequently fails due to connectionError which succeeds upon running the function again.'''
        @wraps(function)    # used to ensure that the function name is still the same after applying the decorator when running tests: https://stackoverflow.com/questions/6312167/python-unittest-cant-call-decorated-test
        def wrapper(*args, **kwargs):    # using the same formatting from https://docs.python.org/3/library/functools.html
            nonlocal max_runs    # `max_runs` belongs to the outer scope
            while max_runs > 0:
                try:
                    return function(*args, **kwargs)
                except tuple(errors) as e:
                    max_runs -= 1
                    if max_runs == 0: raise e
                    python_logging.warning(f'{function.__name__} raise error: {e}, but we will re-attempt it {max_runs} more times before failing')    # raise warning of error instead of error itself
                    time.sleep(1)    # have a one second delay to prevent overloading the number of calls
        return wrapper
    return run_multiple_times_before_failing


def run_five_times_before_raising_redis_connector_error(function):
    return run_multiple_times_before_raising_error((redis.exceptions.ConnectionError, redis.exceptions.TimeoutError), 5)(function)

def convert_to_date(date):
    '''Converts an object, either of type pd.Timestamp or datetime.datetime to a 
    datetime.date object.'''
    if isinstance(date, pd.Timestamp): date = date.to_pydatetime()
    if isinstance(date, datetime): date = date.date()
    return date    # assumes the type is datetime.date


def compare_dates(date1, date2):
    '''This function compares two date objects whether they are in Timestamp or datetime.date. 
    The different types are causing a future warning. If date1 occurs after date2, return 1. 
    If date1 equals date2, return 0. Otherwise, return -1.'''
    return (convert_to_date(date1) - convert_to_date(date2)).total_seconds()


def dates_are_equal(date1, date2):
    '''This function directly calls `compare_dates` to check if two dates are equal.'''
    return compare_dates(date1, date2) == 0


def _diff_in_days_two_dates_360_30(end_date, start_date):
    '''This function calculates the difference in days using the 360/30 
    convention specified in MSRB Rule Book G-33, rule (e).'''
    Y2 = end_date.year
    Y1 = start_date.year
    M2 = end_date.month
    M1 = start_date.month
    D2 = end_date.day
    D1 = start_date.day
    D1 = min(D1, 30)
    if D1 == 30: D2 = min(D2, 30)
    return (Y2 - Y1) * 360 + (M2 - M1) * 30 + (D2 - D1)


def _diff_in_days_two_dates_exact(end_date, start_date):
    diff = end_date - start_date
    if isinstance(diff, pd.Series): return diff.dt.days    # https://stackoverflow.com/questions/60879982/attributeerror-timedelta-object-has-no-attribute-dt
    else: return diff.days


ACCEPTED_CONVENTIONS = {'360/30': _diff_in_days_two_dates_360_30, 
                        'exact': _diff_in_days_two_dates_exact}


def diff_in_days_two_dates(end_date, start_date, convention='360/30'):
    if convention not in ACCEPTED_CONVENTIONS:
        print('unknown convention', convention)
        return None
    return ACCEPTED_CONVENTIONS[convention](end_date, start_date)

@run_five_times_before_raising_redis_connector_error
def set_pairs_in_redis(redis_client, pairs: dict):
    '''Created this one line function solely to use the decorator: `run_five_times_before_raising_redis_connector_error`.'''
    return redis_client.mset(pairs)

@function_timer
def upload_to_redis_using_mset(pairs: list, redis_client, redis_name: str = 'redis'):
    '''Add each item in `pairs` to `redis_client`, by first converting it to a dictionary and then using `.mset(...)` 
    Using `.mset(...)` instead of `.set(...)` uploads all the values at once and does not require multiple round trips 
    to the redis server. If we are in testing mode, then we should wipe the redis before using it for production. 
    `redis_name` is used only for printing.
    NOTE: If the only new trade_message is a cancellation message and there is only one trade in the history 
    (for example), we will upload a trade_history with nothing in it. This is good and desirable, because this 
    will overwrite/replace a key/CUSIP with a trade_message that has subsequently been cancelled.'''
    pairs_to_upload_to_redis = {key: pickle.dumps(unpickled_value) for key, unpickled_value in pairs}
    set_pairs_in_redis(redis_client, pairs_to_upload_to_redis)
    print(f'Uploaded {len(pairs_to_upload_to_redis)} keys to {redis_name}')
    return pairs_to_upload_to_redis    # unused return value
    
