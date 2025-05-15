'''
Author: Jesse Watson jesse@ficc.ai
Date: 2025-05-15 14:00:56
LastEditors: Jesse Watson jesse@ficc.ai
LastEditTime: 2025-05-15 14:01:05
FilePath: /mbs/cloud_functions/auxiliary_variables.py
Description: 这是默认设置,请设置`customMade`, 打开koroFileHeader查看配置 进行设置: https://github.com/OBKoro1/koro1FileHeader/wiki/%E9%85%8D%E7%BD%AE
'''
from google.cloud import bigquery


ZIP_FILENAMES = [
    'RDIDToCusip.zip',
    'ReferenceData.zip',
    'RDIDDefinition.zip',
]

CAMEL_TO_SNAKE_FIELDS = {
    "RDID": "rdid",
    "Cusip": "cusip",
    "upload_datetime": "upload_datetime",
    "Agency": "agency",
    "MortgageProduct": "mortgage_product",
    "AmortizationType": "amortization_type",
    "Coupon": "coupon",
    "OriginalMaturity": "original_maturity",
    "WAC": "wac",
    "WAM": "wam",
    "WALA": "wala",
    "AverageLoanSize": "average_loan_size",
    "LoanToValue": "loan_to_value",
    "RDIDDescription": "rdid_description",
    "Description": "description",

}


DICTIONARIES = {
    'rdid_to_cusip': [
        ("rdid", "STRING"),
        ("cusip", "STRING"),
        ("upload_datetime", "DATETIME"),
    ],

    'trace_ref_data': [
        ("cusip", "STRING"),
        ("description", "STRING"),
        ("agency", "STRING"),
        ("mortgage_product", "STRING"),
        ("amortization_type", "STRING"),
        ("original_maturity", "FLOAT"),
        ("coupon", "FLOAT"),
        ("wac", "FLOAT"),
        ("wam", "FLOAT"),
        ("wala", "FLOAT"),
        ("average_loan_size", "FLOAT"),
        ("loan_to_value", "FLOAT"),
        ("upload_datetime", "DATETIME"),
    ],

    'rdid_definition': [
        ("rdid", "STRING"),
        ("agency", "STRING"),
        ("mortgage_product", "STRING"),
        ("amortization_type", "STRING"),
        ("coupon", "FLOAT"),
        ("original_maturity", "FLOAT"),
        ("wac", "FLOAT"),
        ("wam", "FLOAT"),
        ("wala", "FLOAT"),
        ("average_loan_size", "FLOAT"),
        ("loan_to_value", "FLOAT"),
        ("rdid_description", "STRING"),
        ("upload_datetime", "DATETIME"),
    ],
}



ZIP_TO_TABLE = dict(zip(ZIP_FILENAMES, DICTIONARIES))

SCHEMAS = {
    name: [bigquery.SchemaField(field, dtype) for field, dtype in fields]
    for name, fields in DICTIONARIES.items()
}


DATASET = 'mbs_data'

TABLE_IDS = {
    name: f'{DATASET}.{name}' for name in DICTIONARIES
}


