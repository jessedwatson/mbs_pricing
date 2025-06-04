'''
Author: Mitas Ray
Date: 2025-04-15
Last Editor: Mitas Ray
Last Edit Date: 2025-06-03
Description: This script retrieves new MBS trade data, processes it, trains a LightGBM model, evaluates its performance and saves it to Google Cloud Storage.
'''
from datetime import datetime
from zoneinfo import ZoneInfo    # use `ZoneInfo` instead of `pytz` for Python >= 3.9

import pandas as pd

import lightgbm as lgb

from auxiliary_variables import PROCESSED_DATA_PICKLE_FILENAME, TRADE_HISTORY_FEATURES, FEATURES_NOT_USED_FOR_PREDICTION
from auxiliary_functions import function_timer
from feature_engineering import convert_object_to_categorical, basic_feature_analysis, get_most_recent_trade_from_history
from train_lightgbm_model import train_lightgbm_model
from gcp_functions import get_bq_results_if_pickle_file_does_not_exist, download_pickle_file_from_google_cloud_storage, upload_unserialized_file_to_google_cloud_storage, get_raw_data_query


now = datetime.now(ZoneInfo('America/New_York'))


def get_old_and_new_data() -> pd.DataFrame:
    '''This function retrieves new MBS trade data from BigQuery.'''
    old_training_df, old_training_df_creation_date_time = download_pickle_file_from_google_cloud_storage(f'automated_training/{PROCESSED_DATA_PICKLE_FILENAME}')
    most_recent_dissemination_date_time = old_training_df['dissemination_date'].max() if old_training_df is not None else None
    query = get_raw_data_query(most_recent_dissemination_date_time.strftime('%Y-%m-%d %H:%M:%S'))
    raw_data_file_name_addendum = f'_{now.strftime("%Y-%m-%d")}' if most_recent_dissemination_date_time is not None else ''
    raw_data_file_name = f'raw_data{raw_data_file_name_addendum}.pkl'
    training_df = get_bq_results_if_pickle_file_does_not_exist(raw_data_file_name, query, save_file_locally=False)    # not saving the file locally when running the code in a cloud function because the file size is too large (`/tmp/` is the only directory in which a file can be written and the limit is 512 MB); pickle file may exist already only when running this script locally
    upload_unserialized_file_to_google_cloud_storage(f'automated_training/{raw_data_file_name}', training_df)
    
    training_df = training_df.rename(columns={"CUSIP": "cusip"})    # when `MATERIALIZED_TRADE_HISTORY_TABLE_NAME` was being created, cusip was accidentally written as CUSIP
    print(f'{len(training_df)} new rows of raw data retrieved from BigQuery')
    return old_training_df, training_df


def process_data(training_df: pd.DataFrame, old_training_df: pd.DataFrame) -> pd.DataFrame:
    '''This function processes the raw data to prepare it for training and combines it with previously processed data.'''
    training_df['most_recent_trade'] = training_df['recent'].apply(get_most_recent_trade_from_history)
    most_recent_trade_df = pd.json_normalize(training_df['most_recent_trade'])    # `pd.json_normalize()` flattens the dictionary into columns
    most_recent_trade_df = most_recent_trade_df[TRADE_HISTORY_FEATURES]
    most_recent_trade_df.columns = [f'last_{col}' for col in most_recent_trade_df.columns]    # Rename the columns
    training_df = pd.concat([training_df.drop(columns='most_recent_trade'), most_recent_trade_df], axis=1)

    training_df['last_seconds_ago'] = (training_df['execution_date_time'] - training_df['last_execution_date_time']).dt.total_seconds()
    training_df = training_df.drop(columns=['last_execution_date_time'])

    if old_training_df is not None:
        training_df = pd.concat([training_df, old_training_df])    # concatenate with the new data first to maintain descending order of `execution_date_time`
        training_df = training_df.sort_values(by=['dissemination_date', 'sequence_number'], ascending=[False, False])    # top most row is the most recent dissemination date and largest sequence number
        training_df = training_df.drop_duplicates(subset=['trade_id', 'cusip'], keep='first')    # keep the most recent trade for each `trade_id` based on `dissemination_date` and `sequence_number`
        training_df = training_df[training_df['mbs_message_type'] != 2]    # remove trades with `mbs_message_type` 2 (cancellations) since these trades have been cancelled and should not be used for training
        training_df = training_df.sort_values(by='execution_date_time', ascending=False)    # sort by `execution_date_time` in descending order so downstream ML operations correctly use the most recent trades first when performing train / validation/ test splits

    upload_unserialized_file_to_google_cloud_storage(f'automated_training/{PROCESSED_DATA_PICKLE_FILENAME}', training_df)
    return training_df


def train_model(training_df: pd.DataFrame) -> lgb.Booster:
    FEATURES_AND_LABEL_PICKLE_FILENAME = 'features_and_label.pkl'
    features_and_label, _ = download_pickle_file_from_google_cloud_storage(f'automated_training/{FEATURES_AND_LABEL_PICKLE_FILENAME}')    # TODO: implement this to load the file from GCS
    (FEATURES_USED_FOR_PREDICTION, LABEL) = features_and_label
    assert LABEL == 'price', f'Label has changed since the last time the features were saved. Please delete `features_and_label.pkl` and run again.\nSaved label: {LABEL}\nCurrent label: price'

    training_df_without_extraneous_features = training_df.drop(columns=FEATURES_NOT_USED_FOR_PREDICTION)
    features_used_for_prediction_from_dataframe = [feature for feature in training_df_without_extraneous_features.columns.tolist() if feature != LABEL]
    assert features_used_for_prediction_from_dataframe == FEATURES_USED_FOR_PREDICTION, (
        f'Features used for prediction have changed since the last time they were saved. Please delete `features_and_label.pkl` and run again. '
        f'\nSaved features: {FEATURES_USED_FOR_PREDICTION}\nCurrent features: {features_used_for_prediction_from_dataframe}'
    )

    assert training_df['execution_date_time'].is_monotonic_decreasing, f"Data is not sorted in reverse order by `execution_date_time`. First 5 rows:\n{training_df.head(5)}\nLast 5 rows:\n{training_df.tail(5)}"

    ENCODERS_PICKLE_FILENAME = 'encoders.pkl'
    ENCODERS, _ = download_pickle_file_from_google_cloud_storage(f'automated_training/{ENCODERS_PICKLE_FILENAME}')

    training_df_without_extraneous_features, CATEGORICAL_FEATURES, ENCODERS = convert_object_to_categorical(training_df_without_extraneous_features, encoders=ENCODERS)
    lightgbm_model = train_lightgbm_model(training_df_without_extraneous_features, CATEGORICAL_FEATURES, LABEL)
    return lightgbm_model


@function_timer
def main():
    '''Main function to run the automated training process.'''
    print(f'Starting automated training at {now.strftime("%Y-%m-%d %H:%M:%S")}')
    old_training_df, training_df = get_old_and_new_data()
    training_df = process_data(training_df, old_training_df)
    print(basic_feature_analysis(training_df, features_to_skip=FEATURES_NOT_USED_FOR_PREDICTION).to_markdown())
    lightgbm_model = train_model(training_df)
    # TODO: compare accuracy to current model and only put it in the `accurate` folder if better, otherwise put it in the `inaccurate` folder; the server should deploy the most recent accurate model
    upload_unserialized_file_to_google_cloud_storage(f'automated_training/lightgbm_models/accurate/lightgbm_model_{now.strftime("%Y-%m-%d")}.pkl', lightgbm_model, upload_creation_datetime=False)


if __name__ == '__main__':
    main()
