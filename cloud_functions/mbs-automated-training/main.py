'''
Author: Mitas Ray
Date: 2025-04-15
Last Editor: Mitas Ray
Last Edit Date: 2025-06-10
Description: This script retrieves new MBS trade data, processes it, trains a LightGBM model, evaluates its performance and saves it to Google Cloud Storage.
             NOTE: when deploying this script to Google Cloud Run, the environment of the base image must be Ubuntu Full instead of Ubuntu since Ubuntu does not include libgomp.so.1 which is needed for LightGBM.
             NOTE: when testing: (1) set `UPLOADING_FILES_TO_GOOGLE_CLOUD_STORAGE` to `False` to avoid uploading files to GCS, (2) set `RUNNING_LOCALLY` to `True` to save files locally, (3) call `get_old_and_new_data(...)` with `get_new_data=False` to skip fetching new data from BigQuery, (4) set credentials appropriately in `gcp_functions.py`.
'''
import os
from datetime import datetime
from zoneinfo import ZoneInfo    # use `ZoneInfo` instead of `pytz` for Python >= 3.9
import pickle

import pandas as pd
from sklearn.metrics import mean_absolute_error

import lightgbm as lgb

from auxiliary_variables import PROCESSED_DATA_PICKLE_FILENAME, ENCODERS_PICKLE_FILENAME, TRADE_HISTORY_FEATURES, TRADE_HISTORY, FEATURES_NOT_USED_FOR_PREDICTION
from auxiliary_functions import function_timer, get_raw_data_query, check_if_previous_week_day_is_a_holiday
from feature_engineering import convert_object_to_categorical, basic_feature_analysis, get_most_recent_trade_from_history
from train_lightgbm_model import train_lightgbm_model
from gcp_functions import get_bq_results_if_pickle_file_does_not_exist, download_pickle_file_from_google_cloud_storage, download_most_recently_created_pickle_file_from_google_cloud_storage, upload_unserialized_file_to_google_cloud_storage
from email_functions import send_no_new_data_email


RUNNING_LOCALLY = False    # set to `True` when running the code locally
UPLOADING_FILES_TO_GOOGLE_CLOUD_STORAGE = True    # set to `False` when running the code locally to avoid uploading files to GCS; this is useful for testing purposes

now = datetime.now(ZoneInfo('America/New_York'))


@function_timer
def get_old_and_new_data(get_new_data: bool = True) -> pd.DataFrame:
    '''This function retrieves new MBS trade data from BigQuery.'''
    old_training_df, old_training_df_creation_date_time = download_pickle_file_from_google_cloud_storage(f'automated_training/{PROCESSED_DATA_PICKLE_FILENAME}')
    if not get_new_data and old_training_df is not None:
        return old_training_df, None    # if not getting new data, return the old training data and `None` for the new training data
    
    most_recent_dissemination_date_time = old_training_df['dissemination_date'].max() if old_training_df is not None else None
    query = get_raw_data_query(most_recent_dissemination_date_time.strftime('%Y-%m-%d %H:%M:%S') if most_recent_dissemination_date_time is not None else None)
    raw_data_file_name_addendum = f'_{now.strftime("%Y-%m-%d")}' if most_recent_dissemination_date_time is not None else ''
    raw_data_file_name = f'raw_data{raw_data_file_name_addendum}.pkl'
    training_df = get_bq_results_if_pickle_file_does_not_exist(raw_data_file_name, query, save_file_locally=RUNNING_LOCALLY)    # not saving the file locally when running the code in a cloud function because the file size is too large (`/tmp/` is the only directory in which a file can be written and the limit is 512 MB); pickle file may exist already only when running this script locally
    num_new_rows = len(training_df)
    print(f'{num_new_rows} new rows of raw data retrieved from BigQuery')
    
    if num_new_rows > 0:
        # if UPLOADING_FILES_TO_GOOGLE_CLOUD_STORAGE:
        #     upload_unserialized_file_to_google_cloud_storage(f'automated_training/raw_data/{raw_data_file_name}', training_df)
        training_df = training_df.rename(columns={"CUSIP": "cusip"})    # when `MATERIALIZED_TRADE_HISTORY_TABLE_NAME` was being created, cusip was accidentally written as CUSIP
    
    return old_training_df, training_df, query


@function_timer
def process_data(training_df: pd.DataFrame, old_training_df: pd.DataFrame) -> pd.DataFrame:
    '''This function processes the raw data to prepare it for training and combines it with previously processed data.'''
    if training_df is None or len(training_df) == 0:
        return old_training_df    # if there is no new data, return the old training data
    
    training_df['most_recent_trade'] = training_df['recent'].apply(get_most_recent_trade_from_history)
    most_recent_trade_df = pd.json_normalize(training_df['most_recent_trade'])    # `pd.json_normalize()` flattens the dictionary into columns
    most_recent_trade_df = most_recent_trade_df[TRADE_HISTORY_FEATURES]
    most_recent_trade_df.columns = [f'last_{col}' for col in most_recent_trade_df.columns]    # Rename the columns
    training_df = pd.concat([training_df.drop(columns='most_recent_trade'), most_recent_trade_df], axis=1)

    training_df['last_seconds_ago'] = (training_df['execution_date_time'] - training_df['last_execution_date_time']).dt.total_seconds()
    training_df = training_df.drop(columns=['last_execution_date_time'] + TRADE_HISTORY)    # drop the trade history column since it requires a lot of memory and is no longer needed
    training_df = training_df.sort_values(by=['dissemination_date', 'message_seq_number'], ascending=[False, False])    # top most row is the most recent dissemination date and largest sequence number (`message_seq_number`)
    training_df = training_df.drop(columns='message_seq_number')    # drop `message_seq_number` since the original processed data file did not contain it, so concatenation will fail if the new data contains it

    if old_training_df is not None:
        training_df = pd.concat([training_df, old_training_df])    # concatenate with the new data first to maintain descending order of `execution_date_time`
        training_df = training_df.sort_values(by='dissemination_date', ascending=False)    # top most row is the most recent dissemination date; pandas sorting is stable so message_seq_number will stay in descending order for the same `dissemination_date`
        training_df = training_df.drop_duplicates(subset=['trade_id', 'cusip'], keep='first')    # keep the most recent trade for each `trade_id` based on `dissemination_date` and `message_seq_number`
        # training_df = training_df[training_df['mbs_message_type'] != 2]    # remove trades with `mbs_message_type` 2 (cancellations) since these trades have been cancelled and should not be used for training
        training_df = training_df.sort_values(by='execution_date_time', ascending=False)    # sort by `execution_date_time` in descending order so downstream ML operations correctly use the most recent trades first when performing train / validation/ test splits

    if UPLOADING_FILES_TO_GOOGLE_CLOUD_STORAGE:
        upload_unserialized_file_to_google_cloud_storage(f'automated_training/{PROCESSED_DATA_PICKLE_FILENAME}', training_df)
    if RUNNING_LOCALLY:
        with open(PROCESSED_DATA_PICKLE_FILENAME, 'wb') as f:
            pickle.dump((training_df, datetime.now(ZoneInfo("America/New_York"))), f)    # save the processed data locally for testing purposes
    return training_df


def get_features_and_label() -> tuple[list, str]:
    '''This function retrieves the features and label used for training from a pickle file stored in Google Cloud Storage.'''
    FEATURES_AND_LABEL_PICKLE_FILENAME = 'features_and_label.pkl'
    features_and_label, _ = download_pickle_file_from_google_cloud_storage(f'automated_training/{FEATURES_AND_LABEL_PICKLE_FILENAME}')
    (FEATURES_USED_FOR_PREDICTION, LABEL) = features_and_label
    assert LABEL == 'price', f'Label has changed since the last time the features were saved. Please delete `features_and_label.pkl` and run again.\nSaved label: {LABEL}\nCurrent label: price'
    return FEATURES_USED_FOR_PREDICTION, LABEL


def get_encoders() -> dict:
    '''This function retrieves the encoders used for categorical features from a pickle file stored in Google Cloud Storage.'''
    encoders, _ = download_pickle_file_from_google_cloud_storage(f'automated_training/{ENCODERS_PICKLE_FILENAME}')
    return encoders


def train_model(training_df: pd.DataFrame, return_test_set: bool = False) -> lgb.Booster:
    FEATURES_USED_FOR_PREDICTION, LABEL = get_features_and_label()

    original_columns_set = set(training_df.columns)
    extraneous_features = [feature for feature in FEATURES_NOT_USED_FOR_PREDICTION if feature in original_columns_set]
    print(f'Dropping the following extraneous features from the training DataFrame: {extraneous_features}')
    training_df_without_extraneous_features = training_df.drop(columns=extraneous_features)
    features_used_for_prediction_from_dataframe = [feature for feature in training_df_without_extraneous_features.columns.tolist() if feature != LABEL]
    assert features_used_for_prediction_from_dataframe == FEATURES_USED_FOR_PREDICTION, (
        f'Features used for prediction have changed since the last time they were saved. Please delete `features_and_label.pkl` and run again. '
        f'\nSaved features: {FEATURES_USED_FOR_PREDICTION}\nCurrent features: {features_used_for_prediction_from_dataframe}'
    )

    assert training_df['execution_date_time'].is_monotonic_decreasing, f"Data is not sorted in reverse order by `execution_date_time`. First 5 rows:\n{training_df.head(5)}\nLast 5 rows:\n{training_df.tail(5)}"

    ENCODERS = get_encoders()
    training_df_without_extraneous_features, CATEGORICAL_FEATURES, ENCODERS = convert_object_to_categorical(training_df_without_extraneous_features, encoders=ENCODERS)
    lightgbm_model, test_set = train_lightgbm_model(training_df_without_extraneous_features, CATEGORICAL_FEATURES, LABEL, return_test_set=return_test_set)
    return lightgbm_model, test_set


def compare_mae_to_currently_deployed_model(lightgbm_model: lgb.Booster, X_test: pd.DataFrame, y_test: pd.Series) -> bool:
    '''This function compares the MAE of the newly trained model to the currently deployed model. 
    If the new model is more accurate, it returns `True`, otherwise `False`.'''
    currently_deployed_model = download_most_recently_created_pickle_file_from_google_cloud_storage('automated_training/lightgbm_models/accurate/', file_has_creation_date_time=False)    # download the most recently created model (which is the one deployed) from the GCS bucket; if no model exists, this will return `None`
    if currently_deployed_model is None:
        print('No currently deployed model found. Assuming the new model is more accurate.')
        return True    # if no currently deployed model, assume the new model is more accurate
    currently_deployed_model_mae = mean_absolute_error(currently_deployed_model.predict(X_test), y_test)
    new_model_mae = mean_absolute_error(lightgbm_model.predict(X_test), y_test)
    print(f'Currently deployed model MAE: {currently_deployed_model_mae}')
    print(f'New model MAE: {new_model_mae}')
    if new_model_mae <= currently_deployed_model_mae:
        print('New model is more accurate than the currently deployed model.')
        return True
    else:
        print('New model is less accurate than the currently deployed model.')
        return False


@function_timer
def main(args):
    '''Main function to run the automated training process.'''
    print(f'Starting automated training at {now.strftime("%Y-%m-%d %H:%M:%S")}')

    if RUNNING_LOCALLY and os.path.exists(PROCESSED_DATA_PICKLE_FILENAME):
        print(f'Loading processed data from {PROCESSED_DATA_PICKLE_FILENAME} ...')
        with open(PROCESSED_DATA_PICKLE_FILENAME, 'rb') as f:
            training_df, training_df_creation_date_time = pickle.load(f)
        print(f'Processed data was created on {training_df_creation_date_time}.')
    else:
        old_training_df, training_df, new_data_query = get_old_and_new_data()
        if len(training_df) == 0:
            previous_business_day_is_a_holiday = check_if_previous_week_day_is_a_holiday(now)
            if previous_business_day_is_a_holiday:
                print('No new data for MBS, but this is expected since the previous business day was a holiday. Exiting without training a new model.')
            else:
                send_no_new_data_email(f'No new data for MBS. This is unexpected because the previous business day was not a holiday.', new_data_query)
            return 'SUCCESS'    # if no new data, exit without training a new model
        training_df = process_data(training_df, old_training_df)
    
    print(basic_feature_analysis(training_df, features_to_skip=FEATURES_NOT_USED_FOR_PREDICTION).to_markdown())
    lightgbm_model, (_, X_test, y_test) = train_model(training_df, return_test_set=True)
    new_model_is_more_accurate_than_previous_model = compare_mae_to_currently_deployed_model(lightgbm_model, X_test, y_test)
    
    lightgbm_model_filename = f'model_{now.strftime("%Y-%m-%d")}.pkl'
    if UPLOADING_FILES_TO_GOOGLE_CLOUD_STORAGE:
        folder = 'accurate' if new_model_is_more_accurate_than_previous_model else 'inaccurate'
        upload_unserialized_file_to_google_cloud_storage(f'automated_training/lightgbm_models/{folder}/{lightgbm_model_filename}', lightgbm_model, upload_creation_datetime=False)
    if RUNNING_LOCALLY:
        with open(lightgbm_model_filename, 'wb') as f:
            pickle.dump(lightgbm_model, f)    # save the model locally for testing purposes
        print(f'Model saved to {lightgbm_model_filename}')
    
    return 'SUCCESS'


if __name__ == '__main__':
    main(None)
