"""Experimental Stage 2 history model. Scores are not clinical probabilities."""
from pathlib import Path
import json

from catboost import CatBoostClassifier
from sklearn.feature_extraction.text import CountVectorizer
import numpy as np
from scipy.sparse import csr_matrix, hstack

COLUMNS = ("current_symptoms", "history_diseases", "history_symptoms", "history_medicines")


def _strings(value):
    if not value:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple)):
        return [s for item in value for s in _strings(item)]
    if isinstance(value, dict):
        # Only medicine names, not dosage or instructions, match training text.
        return _strings(value.get("name", ""))
    return []


def history_from_records(records):
    """Records must be prior visits, newest first; keep at most three."""
    recent = list(records)[:3]
    diseases, symptoms, medicines = [], [], []
    for record in recent:
        if record.disease:
            diseases.append(str(record.disease))
        symptoms.append("; ".join(_strings(record.symptoms)))
        prescription = record.prescription or {}
        if isinstance(prescription, dict):
            medicines.append("; ".join(_strings(prescription.get("medicines", []))))
        else:
            medicines.append("")
    return diseases, symptoms, medicines


class Stage2Service:
    def __init__(self):
        path = Path(__file__).resolve().parents[1] / "models" / "stage2"
        # Native CatBoost and JSON vocabulary avoid cross-version sklearn pickle loading.
        self.model = CatBoostClassifier()
        self.model.load_model(str(path / "stage2_catboost.cbm"))
        config = json.loads((path / "preprocessing.json").read_text(encoding="utf-8"))
        self.vectorizers = {
            c: CountVectorizer(token_pattern=r"(?u)\b\w+\b", binary=True,
                               vocabulary=config["vocabularies"][c])
            for c in COLUMNS
        }
        self.classes = config["classes"]
        expected = sum(len(config["vocabularies"][c]) for c in COLUMNS) + 1
        if expected != len(self.model.feature_names_):
            raise ValueError("Stage 2 feature count mismatch")
        if not np.array_equal(self.model.classes_, np.arange(len(self.classes))):
            raise ValueError("Stage 2 label mapping mismatch")

    def predict(self, symptoms, records):
        records = list(records)
        if not records:
            return []
        diseases, past_symptoms, medicines = history_from_records(records)
        # Match the training format: JSON list strings, binary word counts.
        fields = {
            "current_symptoms": "; ".join(s.replace("_", " ") for s in symptoms),
            "history_diseases": json.dumps(diseases, ensure_ascii=False),
            "history_symptoms": json.dumps(past_symptoms, ensure_ascii=False),
            "history_medicines": json.dumps(medicines, ensure_ascii=False),
        }
        parts = [self.vectorizers[c].transform([fields[c]]) for c in COLUMNS]
        # Training used the total prior visit count, not the capped history length.
        parts.append(csr_matrix([[len(records)]]))
        features = hstack(parts).tocsr()
        if not any(part.nnz for part in parts[1:4]):
            return []  # No recognized history tokens: keep Stage 1 suggestions.
        probs = self.model.predict_proba(features)[0]
        order = np.argsort(probs)[::-1][:3]
        return [(str(self.classes[int(self.model.classes_[i])]),
                 round(float(probs[i]) * 100, 2)) for i in order]


stage2_service = Stage2Service()
