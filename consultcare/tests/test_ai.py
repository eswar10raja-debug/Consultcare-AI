# Tests for the current-consultation common-OP Stage 1 model.
import numpy as np

from backend.services.ai_service import ai_service
from backend.services.nlp_service import nlp_service


def test_model_loads_twenty_common_op_classes():
    assert len(ai_service.classes) == 20
    assert ai_service.synthetic_training is True
    assert len(ai_service.feature_columns) == 328


def test_predictions_are_ranked_and_limited_to_three():
    preds = ai_service.predict_disease(['fever', 'cough', 'body_pain', 'fatigue'])
    assert 1 <= len(preds) <= 3
    scores = [score for _, score in preds]
    assert scores == sorted(scores, reverse=True)
    assert all(0 <= s <= 100 for s in scores)


def test_symptom_vector_uses_dataset_feature_shape():
    vector = ai_service.symptoms_to_vector(['fever'])
    assert np.asarray(vector).shape == (1, 328)


def test_unmapped_symptom_is_reported():
    ai_service.symptoms_to_vector(['unknown_symptom'])
    assert ai_service.last_unmapped_symptoms == ['unknown_symptom']


def test_tamil_script_and_tanglish_symptoms():
    assert 'fever' in nlp_service.process('நோயாளிக்கு காய்ச்சல் இருக்கிறது')['symptoms']
    tanglish = nlp_service.process('Vayiru vali irukku, kaaychal romba irukku')
    assert {'fever', 'abdominal_pain'} <= set(tanglish['symptoms'])
    assert tanglish['detected_language'] == 'tanglish'


def test_stage_one_ignores_historical_symptoms():
    current = ['fever', 'cough']
    assert ai_service.predict_disease(current, ['joint_pain', 'rash']) == ai_service.predict_disease(current)
