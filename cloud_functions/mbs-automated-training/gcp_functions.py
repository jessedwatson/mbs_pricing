'''
Author: Mitas Ray
Date: 2025-04-15
Last Editor: Mitas Ray
Last Edit Date: 2025-06-04
'''
import io
import os
import pickle
from datetime import datetime
from zoneinfo import ZoneInfo
import urllib3
import requests

import pandas as pd

from google.cloud import bigquery, bigquery_storage, storage
from google.api_core.exceptions import TooManyRequests
from google.auth.exceptions import DefaultCredentialsError

from auxiliary_functions import run_multiple_times_before_failing


GCP_STORAGE_BUCKET_NAME = 'mortgage-backed-securities'    # this is the name of the bucket where all data related to MBS automated training is stored


def get_creds():
    # os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = '/Users/mitas/ficc/ficc/mitas_creds.json'
    # os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = '/Users/jesse/base/ficc/creds.json'
    return None


@run_multiple_times_before_failing((DefaultCredentialsError,))    # transient error that occurs during times of high volume usage
def get_bq_client():
    '''This is identical to `ficc/app_engine/server/modules/auxiliary_variables.py::get_bq_client(...).`'''
    get_creds()
    return bigquery.Client()
BQ_CLIENT = get_bq_client()


@run_multiple_times_before_failing((DefaultCredentialsError,))    # transient error that occurs during times of high volume usage
def get_storage_client():
    '''This is identical to `ficc/app_engine/server/modules/auxiliary_variables.py::get_storage_client(...).`'''
    get_creds()
    return storage.Client()
STORAGE_CLIENT = get_storage_client()


def sqltodf(sql_query: str) -> pd.DataFrame:
    '''Nearly identical to `ficc.utils.auxiliary_functions.py`. `bqstorage_client` is an optional argument for speed.'''
    bigquery_results = BQ_CLIENT.query(sql_query).result()
    return bigquery_results.to_dataframe(bqstorage_client=bigquery_storage.BigQueryReadClient())    # optional argument inside `.to_dataframe(...)` is used to significantly speed up the procedure by parallelizing the reads and supporting gRPC-based communication


@run_multiple_times_before_failing((TooManyRequests,), 10)    # google.api_core.exceptions.TooManyRequests: 429 POST
def upload_pickle_file_to_google_cloud_storage(file_name: str, bucket_name: str = GCP_STORAGE_BUCKET_NAME, path_to_file: str = None) -> None:
    '''This function is used to upload data to the cloud bucket. This is identical (without the `storage_client` argument) 
    to `ficc/app_engine/server/modules/ficc/utils/gcp_storage_functions.py::upload_data(...).'''
    if path_to_file is None: path_to_file = file_name
    bucket = STORAGE_CLIENT.get_bucket(bucket_name)
    blob = bucket.blob(file_name)
    blob.upload_from_filename(path_to_file)
    print(f'File from {path_to_file} uploaded to Google cloud storage: {bucket_name}/{file_name}.')


@run_multiple_times_before_failing((TooManyRequests,), 10)    # google.api_core.exceptions.TooManyRequests: 429 POST
def upload_unserialized_file_to_google_cloud_storage(file_name: str, unserialized_file, bucket_name: str = GCP_STORAGE_BUCKET_NAME, upload_creation_datetime: bool = True) -> None:
    '''This function is used to upload `df` to the cloud bucket `bucket_name` as a pickle file with name `file_name`. 
    This procedure allows uploadin the file to Google Cloud Storage withouth having to save the file locally. When 
    running the code in a cloud function the file may be too large to save (`/tmp/` is the only directory in which 
    a file can be written and the limit is 512 MB).'''
    buffer = io.BytesIO()
    if upload_creation_datetime:
        unserialized_file = (unserialized_file, datetime.now(ZoneInfo("America/New_York")))    # add the current date and time to the file so that it can be used to determine when the file was uploaded
    pickle.dump(unserialized_file, buffer)
    buffer.seek(0)

    client = storage.Client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(file_name)

    # Upload directly from memory
    blob.upload_from_file(buffer, content_type='application/octet-stream')
    print(f'DataFrame uploaded to Google cloud storage: {bucket_name}/{file_name}.')


@run_multiple_times_before_failing((KeyError, urllib3.exceptions.SSLError, requests.exceptions.SSLError, TooManyRequests), 10)    # catches KeyError: 'email', KeyError: 'expires_in', urllib3.exceptions.SSLError: [SSL: DECRYPTION_FAILED_OR_BAD_RECORD_MAC] decryption failed or bad, requests.exceptions.SSLError: [SSL: DECRYPTION_FAILED_OR_BAD_RECORD_MAC] decryption failed or bad record mac, google.api_core.exceptions.TooManyRequests: 429 POST
def download_pickle_file_from_google_cloud_storage(file_name: str, bucket_name: str = GCP_STORAGE_BUCKET_NAME):
    '''This function is used to download the data from the GCP storage bucket.
    It is assumed that we will be downloading a pickle file. The decorator solves 
    the following problem: GCP limits how quickly files can be downloaded from 
    buckets and raises an `SSLError` or a `KeyError` when the buckets are accessed 
    too quickly in succession. This is identical (without the `storage_client` argument) to 
    `ficc/app_engine/server/modules/ficc/utils/gcp_storage_functions.py::download_pickle_file(...).'''
    bucket = STORAGE_CLIENT.bucket(bucket_name)
    blob = bucket.blob(file_name)
    if not blob.exists():    # `file_name` in `bucket_name` does not exist
        print(f'File {file_name} does not exist in {bucket_name}.')
        return None, None
    pickle_in = blob.download_as_string()
    data = pickle.loads(pickle_in)
    print(f'File {file_name} downloaded from {bucket_name}.')    # legacy debugging print statement
    return data


@run_multiple_times_before_failing((KeyError, urllib3.exceptions.SSLError, requests.exceptions.SSLError, TooManyRequests), 10)    # catches KeyError: 'email', KeyError: 'expires_in', urllib3.exceptions.SSLError: [SSL: DECRYPTION_FAILED_OR_BAD_RECORD_MAC] decryption failed or bad, requests.exceptions.SSLError: [SSL: DECRYPTION_FAILED_OR_BAD_RECORD_MAC] decryption failed or bad record mac, google.api_core.exceptions.TooManyRequests: 429 POST
def download_most_recently_created_pickle_file_from_google_cloud_storage(prefix: str, bucket_name: str = GCP_STORAGE_BUCKET_NAME, file_has_creation_date_time: bool = True):
    '''This function downloads the most recently created pickle file from the GCP storage bucket with the given prefix. 
    The prefix is used to filter the files in the bucket. If `file_has_creation_date_time` is `True`, then the file is 
    expected to be a tuple of (data, creation_date_time) where `creation_date_time` is a datetime object.'''
    bucket = STORAGE_CLIENT.bucket(bucket_name)
    blobs = bucket.list_blobs(prefix=prefix)
    
    most_recent_blob = None
    for blob in blobs:
        if blob.name.endswith('.pkl'):
            if most_recent_blob is None or blob.updated > most_recent_blob.updated:
                most_recent_blob = blob
    
    if most_recent_blob is None:
        print(f'No pickle files found with prefix {prefix} in bucket {bucket_name}.')
        return None
    
    pickle_in = most_recent_blob.download_as_string()
    data = pickle.loads(pickle_in)
    
    if file_has_creation_date_time:
        data, creation_date_time = data
        print(f'Most recent file {most_recent_blob.name} downloaded from {bucket_name} with creation date time {creation_date_time}.')
    else:
        print(f'Most recent file {most_recent_blob.name} downloaded from {bucket_name}.')
    return data


def get_bq_results_if_pickle_file_does_not_exist(pickle_filename: str, query: str, directory: str = '', save_file_locally: bool = True) -> pd.DataFrame:
    """If the pickle file exists, load the dataframe from it. Otherwise, run the query and save the dataframe to the pickle file."""
    pickle_filename = f'{directory}{pickle_filename}'
    if os.path.exists(pickle_filename):
        print(f'Loading {pickle_filename} ...')
        with open(pickle_filename, 'rb') as f:
            df, saved_query, creation_date_time = pickle.load(f)
        assert saved_query == query, f'Query has changed since the last time the dataframe was saved. Please delete {pickle_filename} and run again.\nSaved query: {saved_query}\nCurrent query: {query}'
        print(f'{pickle_filename} was created on {creation_date_time}.')
    else:
        print(f'Could not find {pickle_filename} so making query in BigQuery ...')
        df = sqltodf(query, BQ_CLIENT)
        if save_file_locally:
            with open(pickle_filename, 'wb') as f:
                pickle.dump((df, query, datetime.now(ZoneInfo("America/New_York"))), f)
            print(f'Saved results to {pickle_filename} after running the query.')
    return df
