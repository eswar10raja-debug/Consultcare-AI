# ConsultCare – API Documentation

Base URL: `http://localhost:5000`. All bodies are JSON. Every response has `"success": true|false` and, on errors, a `"message"`.

**Browser requests need the CSRF token.** Every HTML page contains `<meta name="csrf-token" content="...">`; send its value in the `X-CSRFToken` header on every POST / PUT request (the bundled `main.js` does this automatically). Login uses a session cookie.

Common status codes: `400` invalid input · `401` not logged in / wrong role · `403` not allowed for this data · `404` not found · `429` too many requests · `503` OTP delivery not configured.

## Authentication — `/api/auth`

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/patient/register` | Validate data, create OTP (rate limit 5/min) |
| POST | `/patient/verify-otp` | Verify OTP, create the account (max 5 wrong tries) |
| POST | `/patient/login` | Patient login |
| POST | `/doctor/login` | Doctor login |
| POST | `/logout` | Logout |
| GET | `/session` | Current session |

```json
POST /patient/register
{ "name": "Ravi Kumar", "age": 30, "dob": "1995-01-01", "gender": "Male|Female|Other",
  "phone": "9123456780", "location": "Madurai" }

POST /patient/verify-otp   { "phone": "9123456780", "otp": "123456" }
 → { "success": true, "patient_id": "PAT01" }

Patient initial password: date of birth in DDMMYYYY format (e.g. 10 December 2005 → 10122005).
POST /patient/login        { "patient_id": "PAT01", "password": "10122005" }
POST /doctor/login         { "doctor_id": "DOC01", "password": "..." }
```
Login errors always say "Invalid ID or password" (no hint which part was wrong).

## Patients — `/api/patients` (patient login required unless noted)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/profile` | Own profile |
| GET | `/<patient_id>` | Patients: only themselves. Doctors: only patients with an appointment with them |
| GET | `/appointments` | Own appointments (with doctor name) |
| GET | `/records` | Own medical records |
| GET | `/prescriptions` | Own prescriptions |
| GET | `/prescriptions/<id>/download` | PDF (patient: own only; doctor: own or a patient they treat) |
| POST | `/rate-doctor` | `{ "appointment_id", "score": 1-5, "comment" }` — completed appointments only, once each |
| GET | `/notifications` | Latest 20 |

## Appointments — `/api/appointments`

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/slots?doctor_id=DOC01&date=YYYY-MM-DD` | Free and booked times (public) |
| POST | `/book` | Patient: `{ "doctor_id", "date", "time": "HH:MM", "mode": "online|offline", "reason" }`. Date must not be in the past and the time must be in the doctor's availability. The database blocks double-booking. |
| PUT | `/<appointment_id>/cancel` | Patient cancels own pending / confirmed / rescheduled appointment |

## Doctors — `/api/doctors`

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/search?specialization=&location=` | Public doctor list (no passwords) |
| GET | `/profile` | Own profile |
| GET | `/appointments?status=` | Own appointments |
| PUT | `/appointments/<id>` | `{ "status": "confirmed|rejected|completed|rescheduled", "new_date", "new_time" }`. Allowed: pending→confirmed/rejected/rescheduled · confirmed→completed/rescheduled/rejected · rescheduled→confirmed/completed/rejected. `rescheduled` needs a free `new_date` + `new_time`. |
| PUT | `/availability` | `{ "availability": { "monday": ["09:00", "10:00"], ... } }` |
| GET | `/patient/<patient_id>` | Patient file — only if the patient has an appointment with this doctor (else 403) |
| POST | `/speech/process` | `{ "text" }` → language detection, normalized text, symptoms |
| POST | `/ai/analyze` | `{ "text", "manual_symptoms": [], "patient_id" }` → symptoms + ranked predictions + disclaimer |
| POST | `/prescription/draft` | `{ "patient_id", "disease", "symptoms" }` → editable draft (not saved) |
| POST | `/prescription/save` | Saves record + prescription, completes the appointment, notifies the patient |
| GET | `/prescriptions` | Prescriptions issued by this doctor |
| GET | `/prescription/<id>/download` | PDF |
| GET | `/notifications` | Latest 20 |

## Real-time chat (Socket.IO)

Events: `join_consultation {appointment_id}` and `send_message {appointment_id, message}`.
Only the patient and doctor of that appointment can join; the sender name comes from the login session. Messages are not stored.

## Health

`GET /api/health` → `{ "status": "ok", "database": "mysql" }` (HTTP 503 if MySQL is unreachable)
