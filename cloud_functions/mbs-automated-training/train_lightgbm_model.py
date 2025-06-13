'''
Author: Mitas Ray
Date: 2025-04-15
Last Editor: Mitas Ray
Last Edit Date: 2025-06-04
Description: This script contains functions that train a LightGBM model.
'''
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error

import lightgbm as lgb

from auxiliary_variables import SPLIT, LIGHTGBM_MODEL_TRAINING_PARAMETERS
from auxiliary_functions import function_timer


def split_dataset(training_df: pd.DataFrame, categorical_features: list, label_column_name: str) -> tuple[tuple[lgb.Dataset, pd.DataFrame, pd.Series], tuple[lgb.Dataset, pd.DataFrame, pd.Series], tuple[lgb.Dataset, pd.DataFrame, pd.Series]]:
    '''Splits the dataset into training, validation, and test sets for LightGBM. 
    Select the test set as the first part of the split and then the training set 
    because the data is in reverse sorted order by `execution_date_time`'''
    X_test, X_train, y_test, y_train = train_test_split(
        training_df.drop(columns=[label_column_name]),
        training_df[label_column_name],
        test_size=SPLIT,
        shuffle=False
    )
    X_valid, X_train, y_valid, y_train = train_test_split(
        X_train,
        y_train,
        test_size=SPLIT,
        shuffle=False
    )

    train_data = lgb.Dataset(X_train, label=y_train, categorical_feature=categorical_features)
    valid_data = lgb.Dataset(X_valid, label=y_valid, reference=train_data, categorical_feature=categorical_features)
    test_data = lgb.Dataset(X_test, label=y_test, reference=train_data, categorical_feature=categorical_features)
    return (
        (train_data, X_train, y_train), 
        (valid_data, X_valid, y_valid),
        (test_data, X_test, y_test)
    )


def get_feature_importance(model: lgb.Booster) -> pd.DataFrame:
    '''Returns a DataFrame with feature names and their importance scores from the LightGBM model.'''
    feature_importance = model.feature_importance(importance_type='gain')
    feature_names = model.feature_name()
    importance_df = pd.DataFrame({
        'feature': feature_names,
        'importance': feature_importance
    })
    importance_df = importance_df.sort_values(by='importance', ascending=False).reset_index(drop=True)
    return importance_df


@function_timer
def train_lightgbm_model(training_df: pd.DataFrame, categorical_features: list, label_column_name: str, return_test_set: bool = False) -> lgb.Booster:
    '''Trains a LightGBM model on the provided training DataFrame.'''
    (train_data, X_train, y_train), (valid_data, X_valid, y_valid), (test_data, X_test, y_test) = split_dataset(training_df, categorical_features, label_column_name)
    
    num_data_points = len(training_df)
    print(f'{len(train_data.data)} rows in the training set ({len(train_data.data) / num_data_points:.2%} of the total data)')
    print(f'{len(valid_data.data)} rows in the validation set ({len(valid_data.data) / num_data_points:.2%} of the total data)')
    print(f'{len(test_data.data)} rows in the test set ({len(test_data.data) / num_data_points:.2%} of the total data)')

    model = lgb.train(
        LIGHTGBM_MODEL_TRAINING_PARAMETERS,
        train_data,
        valid_sets=[valid_data]
    )

    # accuracy evaluation
    y_test_pred = model.predict(X_test)
    print('Mean Absolute Error:', mean_absolute_error(y_test_pred, y_test))

    ## predicting the mean. Our model should perform significantly better than this.
    y_train_mean = y_train.mean()
    print('Mean Absolute Error if our model just predicted the mean of the dataset:', mean_absolute_error(y_test, np.full_like(y_test, fill_value=y_train_mean, dtype=np.float64)))

    ## predicting the last trade price. Filling in with training data mean. Our model not outperforming this means that we need better feature engineering to allow other contributions to model accuracy.
    last_trade_price = X_test['last_price'].fillna(y_train_mean)
    print('Mean Absolute Error if our model just predicted the last trade price:', mean_absolute_error(y_test, last_trade_price))

    print(get_feature_importance(model).to_markdown(floatfmt=".0f"))
    if return_test_set:
        return model, (test_data, X_test, y_test)
    else:
        return model
