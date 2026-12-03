# Seat Allocation Auditor

Modular Streamlit app to compare Excel seat-allocation sheets with one or more PDF seating rosters.

## Files
- `app.py` — Streamlit interface
- `course_manager.py` — dynamic course configuration
- `pdf_parser.py` — PDF table extraction
- `audit_engine.py` — Excel/PDF comparison
- `config/courses.json` — initial course list
- `requirements.txt` — dependencies

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Add courses
Use **Course Management → Add new course** in the sidebar. Enter the course name, short code, duration and optional filename aliases.

## Important
The PDF parser currently handles text-based PDFs with extractable tables. Scanned/image-only PDFs need OCR support. Streamlit Community Cloud has an ephemeral filesystem, so course changes made at runtime may not persist across app restarts or redeployments. For permanent administration, commit updated `config/courses.json` to GitHub or connect persistent storage.
