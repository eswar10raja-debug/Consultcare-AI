from pathlib import Path
import pickle, zipfile
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score, f1_score

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / 'stage1_preprocessed.csv'
MODEL_PATH = ROOT / 'backend/models/consultcare_stage1_common_op.pkl'

# Canonical 20 OP-focused classes. The profile keys are the dataset's exact feature names.
PROFILES = {
    'Diabetes (Type 2)': ['frequent urination', 'thirst', 'fatigue', 'recent weight loss', 'diminished vision'],
    'Hypertension': ['headache', 'dizziness'],  # symptom-only proxy; requires BP measurement confirmation
    'Common Cold': ['sneezing', 'nasal congestion', 'coryza', 'cough', 'sore throat'],
    'Influenza (Flu)': ['fever', 'ache all over', 'cough', 'chills', 'sweating', 'headache'],
    'Dengue': ['fever', 'headache', 'joint pain', 'muscle pain', 'nausea', 'skin rash', 'chills'],
    'Malaria': ['fever', 'chills', 'sweating', 'headache', 'nausea', 'vomiting'],
    'Tuberculosis (TB)': ['cough', 'recent weight loss', 'fever', 'sweating', 'coughing up sputum', 'hemoptysis'],
    'Asthma': ['wheezing', 'shortness of breath', 'cough', 'chest tightness', 'difficulty breathing'],
    'Allergic Rhinitis': ['sneezing', 'nasal congestion', 'coryza', 'itchiness of eye', 'lacrimation'],
    'Migraine': ['headache', 'frontal headache', 'nausea', 'vomiting', 'spots or clouds in vision'],
    'Gastritis': ['upper abdominal pain', 'nausea', 'vomiting', 'stomach bloating', 'burning abdominal pain'],
    'GERD': ['heartburn', 'regurgitation', 'difficulty in swallowing', 'burning chest pain', 'cough'],
    'UTI': ['painful urination', 'frequent urination', 'lower abdominal pain', 'blood in urine'],
    'Anaemia': ['weakness', 'fatigue', 'dizziness', 'feeling cold', 'shortness of breath'],
    'Hypothyroidism': ['fatigue', 'weight gain', 'feeling cold', 'constipation', 'skin dryness, peeling, scaliness, or roughness', 'weakness'],
    'Obesity': ['weight gain', 'joint pain', 'knee pain', 'problems with movement'],  # BMI confirmation required
    'Osteoarthritis': ['joint pain', 'knee pain', 'knee stiffness or tightness', 'joint swelling', 'problems with movement'],
    'Conjunctivitis': ['eye redness', 'lacrimation', 'itchiness of eye', 'pain in eye', 'swollen eye'],
    'Chickenpox': ['fever', 'skin rash', 'itching of skin', 'skin lesion', 'feeling ill'],
    'Skin Fungal Infection': ['itching of skin', 'skin rash', 'skin irritation', 'skin dryness, peeling, scaliness, or roughness', 'skin lesion'],
}

# Existing dataset disease labels that correspond to the 20 canonical UI labels.
SOURCE_LABELS = {
    'Diabetes (Type 2)': ['diabetes'],
    'Hypertension': [],
    'Common Cold': ['common cold'],
    'Influenza (Flu)': ['flu'],
    'Dengue': ['dengue fever'],
    'Malaria': ['malaria'],
    'Tuberculosis (TB)': ['tuberculosis'],
    'Asthma': ['asthma'],
    'Allergic Rhinitis': ['seasonal allergies (hay fever)', 'allergy'],
    'Migraine': ['migraine'],
    'Gastritis': ['gastritis'],
    'GERD': ['gastroesophageal reflux disease (gerd)'],
    'UTI': ['urinary tract infection'],
    'Anaemia': ['anemia', 'iron deficiency anemia'],
    'Hypothyroidism': ['hypothyroidism'],
    'Obesity': ['obesity'],
    'Osteoarthritis': ['osteoarthritis'],
    'Conjunctivitis': ['conjunctivitis'],
    'Chickenpox': ['chickenpox'],
    'Skin Fungal Infection': ['fungal infection of the skin'],
}

# NLP canonical token -> one or more exact feature columns in stage1_preprocessed.csv.
SYMPTOM_TO_FEATURES = {
    'fever': ['fever'], 'cough': ['cough'], 'headache': ['headache'],
    'fatigue': ['fatigue'], 'body_pain': ['ache all over', 'muscle pain'],
    'nausea': ['nausea'], 'vomiting': ['vomiting'], 'diarrhea': ['diarrhea'],
    'chest_pain': ['sharp chest pain'], 'shortness_of_breath': ['shortness of breath', 'difficulty breathing'],
    'sore_throat': ['sore throat'], 'runny_nose': ['nasal congestion', 'coryza'],
    'sneezing': ['sneezing'], 'chills': ['chills'], 'sweating': ['sweating'],
    'loss_of_appetite': ['decreased appetite'], 'weight_loss': ['recent weight loss'],
    'abdominal_pain': ['sharp abdominal pain', 'upper abdominal pain', 'lower abdominal pain'],
    'back_pain': ['back pain', 'low back pain'], 'joint_pain': ['joint pain'],
    'muscle_ache': ['muscle pain'], 'dizziness': ['dizziness'], 'rash': ['skin rash'],
    'itching': ['itching of skin'], 'swelling': ['skin swelling', 'joint swelling'],
    'frequent_urination': ['frequent urination'], 'burning_urination': ['painful urination'],
    'dark_urine': ['unusual color or odor to urine'], 'constipation': ['constipation'],
    'bloating': ['stomach bloating', 'abdominal distention'], 'heartburn': ['heartburn'],
    'acid_reflux': ['regurgitation'], 'weakness': ['weakness'],
    'excessive_thirst': ['thirst'], 'blurred_vision': ['diminished vision', 'spots or clouds in vision'],
    'eye_pain': ['pain in eye'], 'red_eyes': ['eye redness'], 'watery_eyes': ['lacrimation'],
    'weight_gain': ['weight gain'], 'cold_hands_feet': ['feeling cold'],
    'pale_skin': ['pale skin'], 'wheezing': ['wheezing'],
    'night_sweats': ['sweating'], 'blood_in_urine': ['blood in urine'],
    'blood_in_stool': ['blood in stool'], 'stiffness': ['knee stiffness or tightness', 'muscle stiffness or tightness'],
    'itchy_eyes': ['itchiness of eye'], 'skin_redness': ['skin irritation'],
}


def main():
    df = pd.read_csv(CSV)
    if 'diseases' not in df.columns:
        raise ValueError('Expected diseases target column')
    features = [c for c in df.columns if c != 'diseases']
    feature_set = set(features)
    for disease, profile in PROFILES.items():
        missing = [s for s in profile if s not in feature_set]
        if missing:
            raise ValueError(f'{disease}: profile features missing from dataset: {missing}')

    rng = np.random.default_rng(20261219)
    parts = []
    real_counts = {}
    # Keep all authentic rows for selected classes, then augment each class to a comparable size.
    for disease, profile in PROFILES.items():
        labels = SOURCE_LABELS[disease]
        real = df[df['diseases'].isin(labels)][features].copy() if labels else pd.DataFrame(columns=features)
        real_counts[disease] = len(real)
        if len(real):
            real['disease'] = disease
            parts.append(real)
        # Generate varied synthetic samples from the user-approved symptom profile.
        # This is demonstration/training augmentation, not patient evidence.
        target_synthetic = max(350, 700 - len(real))
        arr = np.zeros((target_synthetic, len(features)), dtype=np.uint8)
        idx = {name: i for i, name in enumerate(features)}
        profile_idx = [idx[s] for s in profile]
        for r in range(target_synthetic):
            # Retain a varying subset of the profile (60%-100%) to avoid identical rows.
            keep_prob = rng.uniform(0.62, 0.98)
            for j in profile_idx:
                arr[r, j] = rng.binomial(1, keep_prob)
            # Add small, sparse unrelated symptom noise.
            noise_count = int(rng.integers(0, 4))
            candidates = [j for j in range(len(features)) if j not in profile_idx]
            if noise_count:
                chosen = rng.choice(candidates, size=noise_count, replace=False)
                arr[r, chosen] = 1
        syn = pd.DataFrame(arr, columns=features)
        syn['disease'] = disease
        parts.append(syn)

    train = pd.concat(parts, ignore_index=True)
    X = train[features].astype(np.uint8)
    y = train['disease'].astype(str)
    model = RandomForestClassifier(
        n_estimators=350, max_depth=24, min_samples_leaf=2,
        class_weight='balanced_subsample', random_state=42, n_jobs=-1
    )
    model.fit(X.to_numpy(dtype=np.uint8), y)
    bundle = {
        'model': model,
        'features': features,
        'classes': list(model.classes_),
        'symptom_to_features': SYMPTOM_TO_FEATURES,
        'synthetic_training': True,
        'real_source_counts': real_counts,
        'training_rows': int(len(train)),
        'dataset_note': 'Contains authentic source-dataset rows plus rule-generated synthetic augmentation. Not clinically validated.',
    }
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    with MODEL_PATH.open('wb') as f:
        pickle.dump(bundle, f, protocol=pickle.HIGHEST_PROTOCOL)
    print('saved:', MODEL_PATH, 'bytes:', MODEL_PATH.stat().st_size)
    print('training rows:', len(train), 'features:', len(features), 'classes:', len(model.classes_))
    print('real source counts:')
    for k, v in real_counts.items(): print(f'  {k}: {v}')
    print('NOTE: no clinical performance metrics reported because synthetic rows are not an independent clinical test set.')

if __name__ == '__main__': main()
