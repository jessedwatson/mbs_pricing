from auxiliary_variables import FEATURES_NOT_USED_FOR_PREDICTION, SPLIT, LIGHTGBM_MODEL_TRAINING_PARAMETERS
from auxiliary_functions import convert_object_to_categorical


# get new data TODO

# process new data TODO

# combine with old data TODO

# train model
FEATURES_AND_LABEL_PICKLE_FILENAME = 'features_and_label.pkl'
features_and_label, _ = load_pickle_file_from_google_cloud_storage(FEATURES_AND_LABEL_PICKLE_FILENAME)    # TODO: implement this to load the file from GCS
(FEATURES_USED_FOR_PREDICTION, LABEL) = features_and_label
assert LABEL == 'price', f'Label has changed since the last time the features were saved. Please delete `features_and_label.pkl` and run again.\nSaved label: {LABEL}\nCurrent label: price'

training_df_without_extraneous_features = training_df.drop(columns=FEATURES_NOT_USED_FOR_PREDICTION)
features_used_for_prediction_from_dataframe = [feature for feature in training_df_without_extraneous_features.columns.tolist() if feature != LABEL]
assert features_used_for_prediction_from_dataframe == FEATURES_USED_FOR_PREDICTION, (
    f'Features used for prediction have changed since the last time they were saved. Please delete `features_and_label.pkl` and run again. '
    f'\nSaved features: {FEATURES_USED_FOR_PREDICTION}\nCurrent features: {features_used_for_prediction_from_dataframe}'
)

## check that `training_df_without_extraneous_features` is sorted by `execution_date_time`
assert training_df['execution_date_time'].is_monotonic_decreasing, f"Data is not sorted in reverse order by `execution_date_time`. First 5 rows:\n{training_df.head(5)}\nLast 5 rows:\n{training_df.tail(5)}"

ENCODERS_PICKLE_FILENAME = 'encoders.pkl'
ENCODERS, _ = load_pickle_file_from_google_cloud_storage(ENCODERS_PICKLE_FILENAME)    # TODO: implement this to load the file from GCS

training_df_without_extraneous_features, CATEGORICAL_FEATURES, ENCODERS = convert_object_to_categorical(training_df_without_extraneous_features, encoders=ENCODERS)


## select the test set as the first part of the split and then the training set because the data is in reverse sorted order by `execution_date_time`
X_test, X_train, y_test, y_train = train_test_split(
    training_df_without_extraneous_features.drop(columns=[LABEL]),
    training_df_without_extraneous_features[LABEL],
    test_size=SPLIT,
    shuffle=False
)
X_valid, X_train, y_valid, y_train = train_test_split(
    X_train,
    y_train,
    test_size=SPLIT,
    shuffle=False
)

train_data = lgb.Dataset(X_train, label=y_train, categorical_feature=CATEGORICAL_FEATURES)
valid_data = lgb.Dataset(X_valid, label=y_valid, reference=train_data, categorical_feature=CATEGORICAL_FEATURES)
test_data = lgb.Dataset(X_test, label=y_test, reference=train_data, categorical_feature=CATEGORICAL_FEATURES)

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

## print out the feature importances TODO

# save the model TODO
## compare accuracy to current model and only deploy if better TODO