'''
Author: Mitas Ray
Date: 2025-04-15
Last Editor: Mitas Ray
Last Edit Date: 2025-06-03
Description: This script contains functions for feature engineering and data preprocessing for MBS trade data.
'''
import numpy as np
import pandas as pd

from auxiliary_variables import ENCODERS_PICKLE_FILENAME
from gcp_functions import upload_pickle_file_to_google_cloud_storage


def get_most_recent_trade_from_history(trade_history: np.ndarray | None) -> dict:
    '''Extract the first item from the list, or None if empty'''
    if isinstance(trade_history, np.ndarray) and len(trade_history) > 0:
        return trade_history[0]
    else:
        return dict()
    

def basic_feature_analysis(df: pd.DataFrame, features_to_skip: list = []) -> pd.DataFrame:
    if len(features_to_skip) > 0:
        df = df.drop(columns=features_to_skip, errors='ignore')
    
    analysis = pd.DataFrame({
        'Data Type': df.dtypes,
        'Missing Values': df.isnull().sum(),
        'Missing %': df.isnull().mean() * 100,
        'Unique Values': df.nunique(),
        'Sample Values': df.apply(lambda x: x.dropna().unique()[:3])
    })

    # Descriptive statistics only for numeric columns
    numeric_desc = df.describe(include='number').T[['mean', 'std', 'min', '25%', '50%', '75%', 'max']]
    analysis = analysis.join(numeric_desc, how='left')
    return analysis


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

    encoders_were_not_passed_in = encoders is None
    df, encoders = align_categorical_features(df, categorical_features, encoders, performing_inference=performing_inference)
    if not performing_inference and encoders_were_not_passed_in:
        upload_pickle_file_to_google_cloud_storage(encoders, ENCODERS_PICKLE_FILENAME)
    return df, categorical_features, encoders
