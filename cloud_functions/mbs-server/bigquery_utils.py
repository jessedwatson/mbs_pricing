"""
BigQuery utilities for MBS Pricing Engine
"""

from google.cloud import bigquery
import pandas as pd
import logging

logger = logging.getLogger(__name__)

def get_bq_client():
    """Initialize the credentials and the bigquery client."""
    return bigquery.Client()

def sqltodf(sql, bq_client=None):
    if bq_client is None:
        bq_client = get_bq_client()
    return bq_client.query(sql).result().to_dataframe()

def get_cusip_reference_data(cusip):
    sql = f"""
    SELECT
        CUSIP,
        Agency,
        MortgageProduct,
        Coupon,
        OriginalMaturity,
        WAM,
        WALA,
        AverageLoanSize
    FROM
        mbs_auxiliary_views.mbs_materialized_trade_history
    WHERE
        CUSIP = '{cusip}'
    ORDER BY
        ExecutionDateTime DESC
    LIMIT 1
    """
    
    df = sqltodf(sql)
    if len(df) == 0:
        return None
    
    # Convert the first row to a dictionary
    return df.iloc[0].to_dict()