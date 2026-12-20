"""Обучение на ранних выдачах, отбор на проверке, оценка на позднем тесте."""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, confusion_matrix,
                             f1_score, precision_score, recall_score)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


ROOT = Path(__file__).resolve().parent
TRAIN_CUTOFF = pd.Timestamp('2026-07-01')
VALID_CUTOFF = pd.Timestamp('2026-08-06')
AS_OF = '2026-12-02'
CATEGORICAL = ['zhanr', 'tema']
NUMERICAL = ['v_predpochteniyah', 'prior_reader_loans', 'prior_reader_known',
             'prior_reader_late', 'prior_book_loans', 'prior_book_mean_rating']
FEATURES = CATEGORICAL + NUMERICAL
DATE_COLUMNS = ['data_vydachi', 'srok_vozvrata', 'data_vozvrata']


def load_data(path):
    frame = pd.read_csv(path, parse_dates=DATE_COLUMNS)
    if frame['vydacha_id'].duplicated().any() or frame['data_vydachi'].isna().any():
        raise ValueError('Ожидались уникальные выдачи с известной датой.')
    if (frame['srok_vozvrata'] < frame['data_vydachi']).any():
        raise ValueError('Срок возврата оказался раньше выдачи.')
    return frame.sort_values(['data_vydachi', 'vydacha_id']).reset_index(drop=True)


def partition(data):
    issue, due, returned = (data[column] for column in DATE_COLUMNS)
    positive = data['target'].eq(1)
    known_from = returned.where(~positive, due + pd.Timedelta(days=1))
    train_known = known_from.where(positive, known_from + pd.Timedelta(days=1)) <= TRAIN_CUTOFF
    validation_known = known_from.where(positive, known_from + pd.Timedelta(days=1)) <= VALID_CUTOFF
    splits = {
        'train': data[issue.lt(TRAIN_CUTOFF) & train_known],
        'validation': data[issue.ge(TRAIN_CUTOFF) & issue.lt(VALID_CUTOFF) & validation_known],
        'test': data[issue.ge(VALID_CUTOFF) & data['target'].notna()],
    }
    for name, frame in splits.items():
        if frame.empty or frame['target'].nunique() != 2:
            raise ValueError(f'Для части {name} нужны известные примеры обоих классов.')
    return splits


def pipeline(classifier):
    num = make_pipeline(SimpleImputer(strategy='median'), StandardScaler())
    cat = make_pipeline(SimpleImputer(strategy='most_frequent'), OneHotEncoder(handle_unknown='ignore'))
    features = ColumnTransformer([('num', num, NUMERICAL), ('cat', cat, CATEGORICAL)])
    return make_pipeline(features, classifier)


def choose_threshold(y, scores):
    candidates = np.unique(np.r_[scores, 0.5])
    return float(max(candidates, key=lambda x: (f1_score(y, scores >= x, zero_division=0), -abs(x - .5), x)))


def evaluate(y, scores, threshold, top_k=5):
    predicted = scores >= threshold
    ranking = np.argsort(-scores, kind='stable')[:top_k]
    return {
        'precision': float(precision_score(y, predicted, zero_division=0)),
        'recall': float(recall_score(y, predicted, zero_division=0)),
        'f1': float(f1_score(y, predicted, zero_division=0)),
        'average_precision': float(average_precision_score(y, scores)),
        'accuracy': float(accuracy_score(y, predicted)),
        'confusion_matrix': confusion_matrix(y, predicted, labels=[0, 1]).tolist(),
        'alert_count': int(predicted.sum()),
        'top_k': len(ranking), 'top_k_hits': int(y.iloc[ranking].sum()),
    }


def describe_split(frame):
    return {'count': len(frame), 'positives': int(frame['target'].sum()),
            'first': frame['data_vydachi'].min().date().isoformat(),
            'last': frame['data_vydachi'].max().date().isoformat()}


def run(data_path=ROOT / 'data' / 'priznaki.csv', output=ROOT / 'results'):
    data = load_data(data_path)
    splits = partition(data)
    train, val, test = (splits[key] for key in ('train', 'validation', 'test'))
    y_train, y_val, y_test = (frame['target'].astype(int) for frame in (train, val, test))
    estimators = {
        'Логистическая регрессия': LogisticRegression(class_weight='balanced', max_iter=500, random_state=42),
        'Случайный лес': RandomForestClassifier(n_estimators=200, max_depth=3, min_samples_leaf=3,
                                               class_weight='balanced', random_state=42),
    }
    models, fitted = [], {}
    for name, estimator in estimators.items():
        model = pipeline(estimator).fit(train[FEATURES], y_train)
        scores = model.predict_proba(val[FEATURES])[:, 1]
        threshold = choose_threshold(y_val, scores)
        fitted[name] = model
        models.append({'model': name, 'threshold': threshold,
                       'validation_f1': float(f1_score(y_val, scores >= threshold, zero_division=0)),
                       'validation_average_precision': float(average_precision_score(y_val, scores))})
    best = max(models, key=lambda entry: (entry['validation_f1'], entry['validation_average_precision']))
    selected = fitted[best['model']]
    test_scores = selected.predict_proba(test[FEATURES])[:, 1]
    history_val = (val['prior_reader_late'] / val['prior_reader_known'].replace(0, np.nan)).fillna(0).to_numpy()
    history_test = (test['prior_reader_late'] / test['prior_reader_known'].replace(0, np.nan)).fillna(0).to_numpy()
    history_threshold = choose_threshold(y_val, history_val)
    baseline = {'name': 'Доля прошлых просрочек читателя', 'threshold': history_threshold,
                **evaluate(y_test, history_test, history_threshold)}
    due_first = test.sort_values(['srok_vozvrata', 'vydacha_id']).head(5)
    returned = test['data_vozvrata'].notna()
    issue = data['data_vydachi']
    metrics = {
        'as_of': AS_OF, 'selected_model': best['model'], 'threshold': best['threshold'],
        'splits': {name: describe_split(frame) for name, frame in splits.items()},
        'test': evaluate(y_test, test_scores, best['threshold']),
        'models': models, 'baseline': baseline, 'feature_columns': FEATURES,
        'numerical_features': NUMERICAL, 'categorical_features': CATEGORICAL,
        'due_date_baseline': {
            'name': 'Ближайший срок возврата', 'top_k': len(due_first),
            'top_k_hits': int(due_first['target'].sum()),
        },
        'test_outcomes': {
            'on_time_returned': int((returned & y_test.eq(0)).sum()),
            'late_returned': int((returned & y_test.eq(1)).sum()),
            'open_overdue': int((~returned & y_test.eq(1)).sum()),
        },
        'excluded_unknown_at_cutoff': {
            'train': int(issue.lt(TRAIN_CUTOFF).sum()) - len(train),
            'validation': int(issue.between(TRAIN_CUTOFF, VALID_CUTOFF, inclusive='left').sum()) - len(val),
        },
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / 'metrics.json').write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    joblib.dump(selected, output / 'model.joblib', compress=3)
    test[['vydacha_id', 'data_vydachi', 'target']].assign(
        score=test_scores, predicted=(test_scores >= best['threshold']).astype(int),
    ).to_csv(output / 'test_predictions.csv', index=False)
    return metrics


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=ROOT / 'data' / 'priznaki.csv')
    parser.add_argument('--output', type=Path, default=ROOT / 'results')
    args = parser.parse_args()
    print(json.dumps(run(args.data, args.output), ensure_ascii=False, indent=2))
