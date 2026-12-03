# Seat Allocation Auditor

A modular Streamlit application for verifying college examination seat-allocation records.

## Verification rule

- Excel `ROLL NO.` is matched with PDF `Roll No.`
- Excel `SEAT NO` is checked against PDF `Exam Roll No.`
- Excel `STUDENT FULL NAME` is checked against PDF `Name of Student`
- Excel `PRN NUMBER` and PDF `Student ID` are deliberately ignored.

## Project files

- `app.py` — Streamlit dashboard and upload workflow
- `course_manager.py` — course configuration and management
- `pdf_parser.py` — extraction of the college's Exam Roll Number List PDF
- `audit_engine.py` — Roll No. matching and Seat No./Name verification
- `config/courses.json` — initial course list
- `requirements.txt` — Python dependencies

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## PDF compatibility

The parser is designed for text-based PDFs with a table containing:
`Sr. No.`, `Student ID`, `Roll No.`, `Name of Student`, `Exam Roll No.`

Scanned image-only PDFs require OCR and are not handled by this parser version.

## Deployment note

Course changes are written to `config/courses.json`. On Streamlit Community Cloud, runtime filesystem changes may not persist after app restarts or redeployment. Use persistent storage for permanent multi-admin course management.
