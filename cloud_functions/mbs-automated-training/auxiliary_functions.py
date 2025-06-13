'''
Author: Mitas Ray
Date: 2025-04-15
Last Editor: Mitas Ray
Last Edit Date: 2025-06-10
'''
import time
from functools import wraps
from datetime import datetime, timedelta

from pandas.tseries.offsets import CustomBusinessDay
from pandas.tseries.holiday import USFederalHolidayCalendar, GoodFriday    # used to create a business day defined on the US federal holiday calendar that can be added or subtracted to a datetime
from pandas.tseries.offsets import BusinessDay as WeekDay    # changing the name for clarity and to avoid confusion since effectively `BusinessDay` refers to a week day so when decrementing with this variable, we can go backwards in terms of week days

from auxiliary_variables import MATERIALIZED_TRADE_HISTORY_TABLE_NAME, QUERY_FEATURES


class USHolidayCalendarWithGoodFriday(USFederalHolidayCalendar):
    rules = USFederalHolidayCalendar.rules + [GoodFriday]
BUSINESS_DAY = CustomBusinessDay(calendar=USHolidayCalendarWithGoodFriday())    # used to skip over holidays when adding or subtracting business days


MAX_RUNS = 10


def remove_hours_and_fractional_seconds_beyond_3_digits(time):
    '''This is identical to `ficc/app_engine/server/modules/ficc/utils/auxiliary_functions.py::remove_hours_and_fractional_seconds_beyond_3_digits(...).'''
    time = str(time)[:-3]    # total of 6 digits after the decimal, so we keep everything but the last 3
    return time[time.find(':') + 1:]    # remove the hours


def function_timer(function_to_time):
    '''This function is to be used as a decorator. It will print out the execution time of `function_to_time`. This is identical to 
    `ficc/app_engine/server/modules/ficc/utils/auxiliary_functions.py::function_timer(...).'''
    @wraps(function_to_time)    # used to ensure that the function name is still the same after applying the decorator when running tests: https://stackoverflow.com/questions/6312167/python-unittest-cant-call-decorated-test
    def wrapper(*args, **kwargs):    # using the same formatting from https://docs.python.org/3/library/functools.html
        print(f'INFO: Begin execution of {function_to_time.__name__}')    # python_logging.info(f'Begin execution of {function_to_time.__name__}')
        start_time = time.time()
        result = function_to_time(*args, **kwargs)
        end_time = time.time()
        print(f'INFO: Execution time of {function_to_time.__name__}: {remove_hours_and_fractional_seconds_beyond_3_digits(timedelta(seconds=end_time - start_time))}')    # python_logging.info(f'Execution time of {function_to_time.__name__}: {remove_hours_and_fractional_seconds_beyond_3_digits(timedelta(seconds=end_time - start_time))}')
        return result
    return wrapper


def run_multiple_times_before_failing(error_types: tuple, max_runs: int = MAX_RUNS, exponential_backoff: bool = False):
    '''This function returns a decorator. It will run `function` over and over again until it does not 
    raise an Exception for a maximum of `max_runs` times. If `exponential_backoff` is set to `True`, then 
    the wait time is increased exponentially, otherwise it is a constant value. This is identical to 
    `ficc/app_engine/server/modules/ficc/utils/auxiliary_functions.py::run_multiple_times_before_failing(...).
    NOTE: max_runs = 1 is the same functionality as not having this decorator.'''
    def decorator(function):
        @wraps(function)    # used to ensure that the function name is still the same after applying the decorator when running tests: https://stackoverflow.com/questions/6312167/python-unittest-cant-call-decorated-test
        def wrapper(*args, **kwargs):    # using the same formatting from https://docs.python.org/3/library/functools.html
            runs_so_far = 0
            while runs_so_far < max_runs:
                try:
                    return function(*args, **kwargs)
                except error_types as e:
                    runs_so_far += 1
                    if runs_so_far >= max_runs:
                        print(f'WARNING: Already caught {type(e)}: {e}, {max_runs} times in {function.__name__}, so will now raise the error')    # python_logging.warning(f'Already caught {type(e)}: {e}, {max_runs} times in {function.__name__}, so will now raise the error')
                        raise e
                    print(f'WARNING: Caught {type(e)}: {e}, and will retry {function.__name__} {max_runs - runs_so_far} more times')    # python_logging.warning(f'Caught {type(e)}: {e}, and will retry {function.__name__} {max_runs - runs_so_far} more times')
                    delay = min(2 ** (runs_so_far - 1), 10) if exponential_backoff else 1
                    time.sleep(delay)    # have a delay to prevent overloading the server
        return wrapper
    return decorator


def get_raw_data_query(start_date_time: str = None):
    '''Create the SQL query to get the data from BigQuery. We use `dissemination_date` as a proxy for `publish_datetime` to 
    get the most recent data since the last time the data was queried.'''
    where_clause = ''
    if start_date_time is not None:
        where_clause = f'WHERE dissemination_date > "{start_date_time}"'    # `dissemination_date` is a proxy for `publish_datetime`
    else:
        print('No start date time provided, so will return all data from the table. This is not recommended for large datasets.')
    
    query = f'''
        SELECT {', '.join(QUERY_FEATURES)} 
        FROM `{MATERIALIZED_TRADE_HISTORY_TABLE_NAME}` 
        {where_clause}
        ORDER BY execution_date_time DESC
    '''
    print('Using the following query to get the raw data from BigQuery:')
    print(query)
    return query


def check_if_previous_week_day_is_a_holiday(datetime_of_interest: datetime) -> bool:
    '''In all cases, `datetime_of_interest` should be the current datetime.'''
    previous_week_day = datetime_of_interest - WeekDay(1)    # get the previous week day
    previous_business_day = datetime_of_interest - BUSINESS_DAY    # get the previous business day
    return previous_week_day != previous_business_day    # if the previous week day is not a business day, then it is a holiday
