"""
MBS AI Pricing Engine - Minimal Implementation
"""
import os
import pickle
import logging
import pandas as pd
import numpy as np
from datetime import datetime
from zoneinfo import ZoneInfo
from google.cloud import bigquery
import lightgbm as lgb

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Define constants
MODEL_PATH = "model.pkl"
TRADE_HISTORY_FEATURES = ['price', 'quantity', 'reporting_party_type', 'contra_party_type']

IDENTIFIERS = ['execution_date_time', 'recent', 'cusip', 'rdid', 'unique_cusip_trade_id']
TRADE_TYPE_FEATURES = ['reporting_party_type', 'contra_party_type']    # TODO: add these as part of user input
TRADE_SPECIFIC_FEATURES = ['change_indicator', 'quantity_indicator']
TRADE_HISTORY_FEATURES = ['price', 'quantity', 'reporting_party_type', 'contra_party_type', 'execution_date_time']
TRADE_HISTORY_FEATURES_POST_PROCESSING = [f'last_{feature}' if feature != 'execution_date_time' else 'last_seconds_ago' for feature in TRADE_HISTORY_FEATURES]    # put `last_` prefix on all of the features an replace `execution_date_time` with `last_seconds_ago`

with open('reference_data_dict.pkl', 'rb') as f:
    reference_data_dict = pickle.load(f)

with open('most_recent_trade_dict.pkl', 'rb') as f:
    most_recent_trade_dict = pickle.load(f)

with open('categorical_features.pkl', 'rb') as f:
    categorical_features = pickle.load(f)


# def get_reference_data(cusip):
#     """Get reference data for a CUSIP from BigQuery."""
#     client = bigquery.Client()
#     query = f"""
#     SELECT cusip, agency, mortgage_product, amortization_type, coupon, wac, wam, 
#            wala, average_loan_size, loan_to_value
#     FROM (
#         SELECT *, ROW_NUMBER() OVER (PARTITION BY cusip ORDER BY upload_datetime DESC) AS row_number
#         FROM `eng-reactor-287421.mbs_data.trace_ref_data`
#     ) 
#     WHERE row_number = 1 AND cusip = @cusip
#     """
    
#     query_params = [bigquery.ScalarQueryParameter("cusip", "STRING", cusip)]
#     job_config = bigquery.QueryJobConfig(query_parameters=query_params)
    
#     try:
#         df = client.query(query, job_config=job_config).result().to_dataframe()
#         return {} if df.empty else df.iloc[0].to_dict()
#     except Exception as e:
#         logger.error(f"Error getting reference data: {e}")
#         return {}

# def get_recent_trade(cusip):
#     """Get most recent trade for a CUSIP from BigQuery."""
#     client = bigquery.Client()
#     query = f"""
#     SELECT price, quantity, reporting_party_type, contra_party_type, execution_date_time
#     FROM `eng-reactor-287421.mbs_auxiliary_views.mbs_materialized_trade_history`
#     WHERE CUSIP = @cusip
#     ORDER BY execution_date_time DESC
#     LIMIT 1
#     """
    
#     query_params = [bigquery.ScalarQueryParameter("cusip", "STRING", cusip)]
#     job_config = bigquery.QueryJobConfig(query_parameters=query_params)
    
#     try:
#         df = client.query(query, job_config=job_config).result().to_dataframe()
#         if df.empty:
#             return {f"last_{f}": np.nan for f in TRADE_HISTORY_FEATURES + ['seconds_ago']}
            
#         row = df.iloc[0]
#         seconds_ago = (datetime.now(ZoneInfo("America/New_York")).replace(tzinfo=None) - 
#                       row['execution_date_time']).total_seconds()
        
#         return {
#             "last_price": row['price'],
#             "last_quantity": row['quantity'],
#             "last_reporting_party_type": row['reporting_party_type'],
#             "last_contra_party_type": row['contra_party_type'],
#             "last_seconds_ago": seconds_ago
#         }
#     except Exception as e:
#         logger.error(f"Error getting recent trade: {e}")
#         return {f"last_{f}": np.nan for f in TRADE_HISTORY_FEATURES + ['seconds_ago']}

def convert_object_to_categorical(df: pd.DataFrame, categorical_features: list = None):
    if categorical_features is None:
        categorical_features = df.select_dtypes(include=['object']).columns.tolist()    # use `.tolist()` here beause `lgb.Dataset` creation requires `categorical_features` to be a list otherwise `pandas.Index object is not a native list`
    df[categorical_features] = df[categorical_features].astype('category')
    return df, categorical_features

def get_reference_data_and_most_recent_trade(cusip: str, quantity: int) -> pd.DataFrame:
    reference_data = reference_data_dict[cusip]
    most_recent_trade = most_recent_trade_dict.get(cusip, {feature: np.nan for feature in TRADE_HISTORY_FEATURES_POST_PROCESSING})
    
    all_features = reference_data | most_recent_trade
    all_features['quantity'] = quantity

    all_features = pd.DataFrame([all_features])
    all_features, _ = convert_object_to_categorical(all_features, categorical_features)    # allows inference with LightGBM model
    return all_features

def calculate_price(cusip, amount, reporting_party_type=None, counterparty_type=None, reporting_party_side=None):
    #print(f"**calculate_price** Calculating price for CUSIP {cusip}, amount: {amount}, reporting_party_type: {reporting_party_type}, counterparty_type: {counterparty_type}, reporting_party_side: {reporting_party_side}")
    """Calculate price for MBS security."""
    # try:
    # Load model
    with open(MODEL_PATH, 'rb') as f:
        model = pickle.load(f)
    #print(f"**calculate_price** Model loaded")
            
    input_df = get_reference_data_and_most_recent_trade(cusip, amount)
    #print(f"**calculate_price** Input dataframe created {input_df}")
    # Predict
    price = float(model.predict(input_df)[0])
    #print(f"**calculate_price** Price predicted {price}")
    
    return {
        "cusip": cusip,
        "predicted_price": round(price, 3)
    }
    
    # except Exception as e:
    #     logger.error(f"Error calculating price: {e}")
    #     return {"error": str(e)}