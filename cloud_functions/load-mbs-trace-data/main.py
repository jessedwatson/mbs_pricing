'''
Author: Jesse Watson 
Date: 2025-05-15 14:00:56
LastEditors: Jesse Watson
LastEditTime: 2025-05-15 14:01:05
'''

from io import StringIO
import pandas as pd
import zipfile
from google.cloud import storage
from google.cloud import bigquery
from flask import Response
import pytz

from datetime import datetime

from auxiliary_variables import SCHEMAS, TABLE_IDS, ZIP_TO_TABLE, CAMEL_TO_SNAKE_FIELDS, DICTIONARIES


storage_client = storage.Client()

BUCKET = storage_client.bucket('mbssource-data')

EASTERN = pytz.timezone("US/Eastern")

TARGET_DATE = datetime.now(EASTERN).date()

def sqltodf(sql, bq_client):
    query_job = bq_client.query(sql)
    return query_job.result().to_dataframe(storage_client=storage_client)

def upload_df_to_bq(df, table_id, schema):
    """
    Upload a DataFrame to BigQuery.


    Args:
        df (pd.DataFrame): The DataFrame to upload.
        table_id (str): Full table ID in the format "project.dataset.table".
        schema (List[bigquery.SchemaField]): BigQuery schema definition.
    """
    client = bigquery.Client()
    job_config = bigquery.LoadJobConfig(schema=schema, write_disposition="WRITE_APPEND")
    job = client.load_table_from_dataframe(df, table_id, job_config=job_config)
    job.result() 
    print(f"Uploaded to {table_id} with {len(df)} rows.")

def rename_columns_to_snake_case(df, mapping):
    """
    Rename columns in the given DataFrame using a CamelCase-to-snake_case mapping.

    Args:
        df (pd.DataFrame): The DataFrame whose columns should be renamed.
        mapping (dict): A dictionary mapping CamelCase column names to snake_case.

    Returns:
        pd.DataFrame: The same DataFrame with renamed columns.
    """
    return df.rename(columns={k: v for k, v in mapping.items() if k in df.columns})
    

def process_zip_from_gcs(zip_blob_name):
    gcs_path = f"{TARGET_DATE}/{zip_blob_name}"
    local_path = f"/tmp/{zip_blob_name}"
    blob = BUCKET.blob(gcs_path)
    blob.download_to_filename(local_path)
    print(f"Downloaded {gcs_path} to {local_path}")

    with zipfile.ZipFile(local_path, 'r') as zip_ref:
        zip_ref.extractall('/tmp')
        csv_filenames = zip_ref.namelist()
    
    csv_path = f"/tmp/{csv_filenames[0]}"
    
    fixed_lines = []
    with open(csv_path, 'r') as f:
        for line in f:
            if line.count('"') % 2 != 0:
                line = line.strip() + '"' + '\n'
            fixed_lines.append(line)
    
    clean_csv = StringIO("".join(fixed_lines))
    df = pd.read_csv(clean_csv)
    df = rename_columns_to_snake_case(df, CAMEL_TO_SNAKE_FIELDS)
    print(f"{zip_blob_name}  Loaded {len(df)} rows")
    return df




def main(request):
    try:
        for zip_name, table_name in ZIP_TO_TABLE.items():
            try:
                globals()[table_name] = process_zip_from_gcs(zip_name)
            except Exception as e:
                print(f"Skipping {zip_name}: {e}")

        upload_datetime = pd.to_datetime(TARGET_DATE)

        for df in [rdid_to_cusip, trace_ref_data, rdid_definition]:
            df['upload_datetime'] = upload_datetime

        trace_ref_data['original_maturity'] = pd.to_numeric(
            trace_ref_data['original_maturity'], errors='coerce'
        )

        for name in DICTIONARIES:
            try:
                print(f"Uploading {name} data to BigQuery table {TABLE_IDS[name]}")
                upload_df_to_bq(globals()[name], TABLE_IDS[name], SCHEMAS[name])
            except Exception as e:
                print(f"[ERROR] Failed to upload '{name}' to {TABLE_IDS[name]}")
                print(f"Reason: {e}")

        return Response("SUCCESS", status=200)

    except Exception as e:
        return Response(f"ERROR: {str(e)}", status=500)