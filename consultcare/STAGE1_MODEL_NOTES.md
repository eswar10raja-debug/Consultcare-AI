# ConsultCare AI — Stage 1 Common OP Model Notes

## Scope

Stage 1 contains 20 common outpatient disease labels. It uses symptoms extracted from the current consultation only. Past consultation symptoms are intentionally not sent to this model; they are reserved for the planned Stage 2 module.

## Model files

- Model bundle: `backend/models/consultcare_stage1_common_op.pkl`
- Training script: `scripts/train_stage1_common_op.py`
- Source feature table: `stage1_preprocessed.csv`
- Runtime dependencies used to train the bundle: `scikit-learn==1.8.0`, `numpy==2.3.5`, `pandas==2.2.3`

## Training data note

The training bundle combines rows from the supplied preprocessed dataset with rule-generated synthetic symptom samples. Synthetic samples were added to make the class set usable for prototype development where the source dataset had very few examples. They are not real patient records, and they do not establish clinical validity.

Source rows found for each selected label:

| Model label | Source rows |
|---|---:|
| Diabetes (Type 2) | 1 |
| Hypertension | 0 |
| Common Cold | 905 |
| Influenza (Flu) | 679 |
| Dengue | 3 |
| Malaria | 15 |
| Tuberculosis (TB) | 23 |
| Asthma | 904 |
| Allergic Rhinitis | 1,815 |
| Migraine | 221 |
| Gastritis | 679 |
| GERD | 448 |
| UTI | 910 |
| Anaemia | 1,014 |
| Hypothyroidism | 74 |
| Obesity | 3 |
| Osteoarthritis | 896 |
| Conjunctivitis | 909 |
| Chickenpox | 104 |
| Skin Fungal Infection | 683 |

The model has 328 input features and 20 output classes. No accuracy/F1 claim is reported: a holdout split containing generated samples would not be a valid independent clinical evaluation.

## Clinical limitations

- Diabetes needs blood glucose and/or HbA1c testing.
- Hypertension needs properly measured blood pressure and may have no symptoms.
- Obesity needs BMI/clinical measurements.
- Dengue, malaria and TB require clinical assessment and appropriate confirmatory investigations.
- All displayed percentages are uncalibrated model scores, not medical probabilities.
- The model is an experimental decision-support prototype. A qualified clinician must review all suggestions and make the diagnosis.
