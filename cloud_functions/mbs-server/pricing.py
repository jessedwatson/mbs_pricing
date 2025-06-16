"""
MBS AI Pricing Engine Server on a Cloud Function
Written by Gil Shulman
Date: 2025-06-02
Last updated: 2025-06-03
"""

import os
import pickle
import pandas as pd
import numpy as np
import redis
from datetime import datetime
from zoneinfo import ZoneInfo
from google.cloud import storage
from auxiliary_functions import run_five_times_before_raising_redis_connector_error


# Initialize Redis clients for local development
# redis-cli -p 6379    # for mbs-reference-data-deque
# redis-cli -p 6380    # for mbs-trade-history

# Note: In production, these should be set to the actual Redis instances:
# -L 6379:10.252.29.123:6379 \ mbs-reference-data-deque
# -L 6380:10.76.97.155:6379  # mbs-trade-history

ref_redis_client = redis.Redis(host='10.252.29.123', port=6379, db=0, decode_responses=False) #localhost | 10.252.29.123
trades_redis_client = redis.Redis(host='10.76.97.155', port=6379, db=0, decode_responses=False) #localhost | 10.76.97.155

def get_latest_model_path():
    """Get the latest model from GCS bucket"""
    client = storage.Client()
    bucket = client.bucket('mortgage-backed-securities')
    
    # List all model files in the path
    blobs = bucket.list_blobs(prefix='automated_training/lightgbm_models/accurate/model_')
    
    # Get all model file names and sort by date
    model_files = []
    for blob in blobs:
        if blob.name.endswith('.pkl'):
            model_files.append(blob.name)
    
    if not model_files:
        raise ValueError("No model files found in GCS bucket")
    
    # Sort to get the latest (files are named with dates YYYY-MM-DD)
    latest_model = sorted(model_files)[-1]
    
    # Download the model to a temporary location
    blob = bucket.blob(latest_model)
    local_path = f"/tmp/{os.path.basename(latest_model)}"
    blob.download_to_filename(local_path)
    
    print(f"Downloaded latest model: {latest_model}")
    return local_path

MODEL_PATH = None  # Will be set dynamically
ENCODERS_PICKLE_FILENAME = 'encoders.pkl'
FEATURES_AND_LABEL_PICKLE_FILENAME = 'features_and_label.pkl'
TRADE_HISTORY_FEATURES = ['price', 'quantity', 'execution_date_time', 'trade_type']
TRADE_HISTORY_FEATURES_POST_PROCESSING = [f'last_{feature}' if feature != 'execution_date_time' else 'last_seconds_ago' for feature in TRADE_HISTORY_FEATURES]    # put `last_` prefix on all of the features an replace `execution_date_time` with `last_seconds_ago`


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

REFERENCE_DATA_FEATURES = [
    "cusip",
    "rdid",
    "wac",
    "wam",
    "wala",
    "average_loan_size",
    "loan_to_value",
    "agency",
    "mortgage_product",
    "amortization_type",
    "description",
    "coupon",
    "trace_ref_data_upload_datetime",
    "trace_ref_data_valid_from_date",
    "trace_ref_data_valid_to_date",
    "rdid_to_cusip_upload_datetime",
    "rdid_to_cusip_valid_from_date",
    "rdid_to_cusip_valid_to_date"
]

FEATURES_TO_SKIP = [
    'cusip', 'rdid', 'description', 'trace_ref_data_upload_datetime', 
    'trace_ref_data_valid_from_date', 'trace_ref_data_valid_to_date',
    'rdid_to_cusip_upload_datetime', 'rdid_to_cusip_valid_from_date', 
    'rdid_to_cusip_valid_to_date'
]

def load_pickle_file_if_it_exists(pickle_filename: str, with_creation_date_time: bool = True):
    """Load pickle file using the notebook's pattern - objects are saved as (obj, timestamp)"""
    if os.path.exists(pickle_filename):
        print(f'Loading {pickle_filename} ...')
        with open(pickle_filename, 'rb') as f:
            obj = pickle.load(f)
        if with_creation_date_time and isinstance(obj, tuple):
            actual_obj, creation_date_time = obj
            print(f'{pickle_filename} was created on {creation_date_time}.')
            return actual_obj
        else:
            return obj
    else:
        print(f'Could not find {pickle_filename}.')
        return None

@run_five_times_before_raising_redis_connector_error
def get_reference_data_from_redis(cusip: str):
    """Get reference data from Redis with retry logic"""
    return ref_redis_client.get(cusip)

@run_five_times_before_raising_redis_connector_error  
def get_trade_data_from_redis(cusip: str):
    """Get trade data from Redis with retry logic"""
    return trades_redis_client.get(cusip)

def align_categorical_features(
        df: pd.DataFrame, 
        categorical_features: list, 
        encoders: dict = None, 
        performing_inference: bool = False
    ) -> tuple[pd.DataFrame, dict]:
    '''Need to align categorical features to ensure consistent ordering across different datasets since 
    LightGBM treats categorical features as integer-encoded categories with a specific set of allowable 
    values (category dtype). If two separate DataFrames are processed independently, their categorical 
    features might have different internal category orders, even if the column names and dtypes match. 
    When performing inference, we must use the encoders as the training data, and these cannot be 
    generated from the input dataframe (data upon which we are performing inference).'''
    if not performing_inference:
        encoders_from_data = {
            col: sorted(df[col].cat.categories)
            for col in categorical_features
            if col in df.columns
        }
        # Capture aligned & sorted category levels
        if encoders is None:
            encoders = encoders_from_data
        else:
            assert encoders == encoders_from_data, f"Encoders do not match. Encoders from data: {encoders_from_data}, Encoders from function: {encoders}"
    else:
        assert encoders is not None, "Encoders must be provided when performing inference."
    
    # Sort categories alphabetically for consistency
    for col in categorical_features:
        if col in df.columns:
            df[col] = df[col].cat.set_categories(encoders[col])
    
    return df, encoders

def convert_object_to_categorical(
        df: pd.DataFrame, 
        categorical_features: list = None, 
        encoders: dict = None, 
        performing_inference: bool = False
    ) -> tuple[pd.DataFrame, list, dict]:
    if categorical_features is None:
        if encoders is None:
            categorical_features = df.select_dtypes(include=['object']).columns.tolist()    # these should only contain features that are being used for prediction and so all object features should be categorical
            print(f"Creating the categorical features since they were not provided ...")
        else:
            categorical_features = list(encoders.keys())
            
    print(f"Converting the following {len(categorical_features)} features to categorical: {categorical_features}")
    print("Existing columns:", df.columns.tolist())
    
    missing = [col for col in categorical_features if col not in df.columns]
    assert len(missing) == 0, f"Categorical features missing from the dataframe: {missing}."

    df[categorical_features] = df[categorical_features].astype('category')
    columns_with_category_dtype = df.select_dtypes(include=['category']).columns.tolist()
    assert len(columns_with_category_dtype) == len(categorical_features), f"Not all categorical features were converted to category dtype. {len(columns_with_category_dtype)} out of {len(categorical_features)} were converted."

    df, encoders = align_categorical_features(df, categorical_features, encoders, performing_inference=performing_inference)
    return df, categorical_features, encoders

def get_reference_data_and_most_recent_trade(cusip: str, quantity: int, trade_type: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    VALID_TRADE_TYPES = ['dealer_dealer', 'dealer_buy', 'dealer_sell']
    assert trade_type in VALID_TRADE_TYPES, f'Trade type {trade_type} is not valid. Valid trade types are: {VALID_TRADE_TYPES}' #keep this, saves us from making mistakes
    
    # Load encoders and features used for prediction:
    ENCODERS = load_pickle_file_if_it_exists('encoders.pkl')
    FEATURES_USED_FOR_PREDICTION, _ = load_pickle_file_if_it_exists('features_and_label.pkl')
    # TODO: Delete  - FEATURES_USED_FOR_PREDICTION, _ = features_and_label
        
    # Get reference data from Redis:
    ref_data_raw = get_reference_data_from_redis(cusip)

    # Redis client is set with decode_responses=False, so data is already bytes?
    ref_data_deque = pickle.loads(ref_data_raw)
    # Get the most recent reference data (first item in deque)? 
    ref_array = ref_data_deque[0] #TODO: check if this is correct, it is based on the notebook logic
    
    print(f"\nReference data from Redis (numpy array): {ref_array}")
    
    # Convert numpy array to dictionary using REFERENCE_DATA_FEATURES as keys
    reference_data = {}
    for i, feature in enumerate(REFERENCE_DATA_FEATURES):
        # Skip features NOT needed for model prediction (IDs, timestamps, etc.)
        if feature in FEATURES_TO_SKIP:
            continue
        value = ref_array[i]
        # Handle NaN values properly
        if pd.isna(value):
            reference_data[feature] = np.nan
        else:
            reference_data[feature] = value
    
    print(f"\nMapped reference_data dict: {reference_data}")

    
    # Get trade history from Redis
    trade_data_raw = get_trade_data_from_redis(cusip)
    
    if trade_data_raw:
        # Redis client is set with decode_responses=False, data is bytes?
        trade_data_deque = pickle.loads(trade_data_raw)
        # TODO: Get the most recent trade (first item in deque) - is this correct?
        trade_array = trade_data_deque[0]
        
        print(f"\nTrade data from Redis (numpy array): {trade_array}")
        
        # Extract relevant trade features
        # Need to map FEATURES_FOR_EACH_TRADE_IN_HISTORY to get indices
        trade_features_indices = {feature: i for i, feature in enumerate(FEATURES_FOR_EACH_TRADE_IN_HISTORY.keys())}
        
        most_recent_trade = {}
        # Use TRADE_HISTORY_FEATURES from notebook: ['price', 'quantity', 'execution_date_time', 'trade_type']
        for feature in TRADE_HISTORY_FEATURES:
            if feature in trade_features_indices:
                value = trade_array[trade_features_indices[feature]]
                if feature == 'execution_date_time':
                    # Calculate seconds ago
                    seconds_ago = (datetime.now(ZoneInfo("America/New_York")).replace(tzinfo=None) - 
                                 pd.to_datetime(value)).total_seconds()
                    most_recent_trade['last_seconds_ago'] = seconds_ago
                else:
                    most_recent_trade[f'last_{feature}'] = value
        
        print(f"\nMapped most_recent_trade dict: {most_recent_trade}")
    else:
        # Notebook logic: use NaN for all features if no trade history
        most_recent_trade = {feature: np.nan for feature in TRADE_HISTORY_FEATURES_POST_PROCESSING}
        print(f"\nNo trade history found, using NaN values")
    
    # Combine all features (notebook logic)
    all_features = reference_data | most_recent_trade
    all_features['quantity'] = quantity
    all_features['trade_type'] = trade_type
    
    print(f"\nCombined all_features dict: {all_features}")

    # Convert to DataFrame
    all_features = pd.DataFrame([all_features])
        
    all_features, _, _ = convert_object_to_categorical(all_features, None, ENCODERS, performing_inference=True)
    
    # Split features exactly like notebook
    extra_features = list(set(all_features.columns) - set(FEATURES_USED_FOR_PREDICTION))
    
    print(f"\nFinal DataFrame:")
    print(all_features)
    print(f"\nExtra features not used for prediction: {extra_features}")
    
    return all_features[FEATURES_USED_FOR_PREDICTION], all_features[extra_features]

def calculate_price(cusip, amount, trade_type):
    global MODEL_PATH
    
    # Get latest model if not already loaded
    if MODEL_PATH is None:
        MODEL_PATH = get_latest_model_path()
    
    with open(MODEL_PATH, 'rb') as f:
        model = pickle.load(f)
            
    input_df, _ = get_reference_data_and_most_recent_trade(cusip, amount, trade_type)
    print(f"**calculate_price** Input dataframe created \n {input_df.to_markdown()}")
    
    # Predict
    price = float(model.predict(input_df)[0])
    print(f"**calculate_price** Price predicted {price}")
    
    # Extract features for the response that React expects
    features = input_df.iloc[0]
    
    return {
        "cusip": cusip,
        "predicted_price": round(price, 3),
        "agency": str(features.get('agency', '')),
        "program": str(features.get('mortgage_product', '')),  # mortgage_product maps to program
        "coupon": float(features.get('coupon', 0)) if pd.notna(features.get('coupon')) else None,
        "wam": float(features.get('wam', 0)) if pd.notna(features.get('wam')) else None,
        "wala": float(features.get('wala', 0)) if pd.notna(features.get('wala')) else None,
        "issue_date": None,  # Not available in our data
        "maturity_date": None  # Not available in our data
    }
    
