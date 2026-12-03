import re
import pandas as pd


def clean_ids(series):
    """Normalize identifiers without converting missing values to 'nan'."""
    return (
        series.fillna("")
        .astype(str)
        .str.strip()
        .str.replace(r"\.0$", "", regex=True)
    )


def _find_column(columns, exact_names=(), contains=()):
    """Find one source column, preferring exact normalized heading matches."""
    def norm(value):
        return re.sub(r"[^A-Z0-9]", "", str(value).upper())

    normalized = {col: norm(col) for col in columns}

    for target in exact_names:
        target_norm = norm(target)
        for col, label in normalized.items():
            if label == target_norm:
                return col

    for token in contains:
        token_norm = norm(token)
        for col, label in normalized.items():
            if token_norm in label:
                return col

    return None


def map_excel_columns(df):
    """
    Map the user's Excel format:
    ROLL NO. -> Roll No (Excel)
    SEAT NO -> Seat No (Excel)
    STUDENT FULL NAME -> Name (Excel)

    PRN NUMBER and other unrelated columns are deliberately ignored.
    """
    df = df.copy()

    roll_col = _find_column(
        df.columns,
        exact_names=("ROLL NO.", "ROLL NO", "ROLL NUMBER"),
        contains=("ROLL NO", "ROLL NUMBER")
    )
    seat_col = _find_column(
        df.columns,
        exact_names=("SEAT NO", "SEAT NO."),
        contains=("SEAT NO", "SEAT NUMBER")
    )
    name_col = _find_column(
        df.columns,
        exact_names=("STUDENT FULL NAME", "NAME OF STUDENT", "STUDENT NAME"),
        contains=("STUDENT FULL NAME", "NAME OF STUDENT", "STUDENT NAME")
    )

    if roll_col is None:
        raise ValueError(
            "Could not find the Excel ROLL NO. column. "
            "Expected a heading such as 'ROLL NO.' or 'ROLL NO'."
        )
    if seat_col is None:
        raise ValueError(
            "Could not find the Excel SEAT NO column. "
            "Expected a heading such as 'SEAT NO'."
        )
    if name_col is None:
        raise ValueError(
            "Could not find the Excel student name column. "
            "Expected a heading such as 'STUDENT FULL NAME'."
        )

    result = pd.DataFrame(index=df.index)
    result["Roll No (Excel)"] = clean_ids(df[roll_col])
    result["Seat No (Excel)"] = clean_ids(df[seat_col])
    result["Name (Excel)"] = df[name_col].fillna("").astype(str).str.strip()

    # Preserve useful original headings for audit traceability.
    result["Excel Roll Column"] = str(roll_col)
    result["Excel Seat Column"] = str(seat_col)
    result["Excel Name Column"] = str(name_col)

    return result


def combine_pdf_data(frames):
    """Combine extracted PDF rosters while preserving source-file details."""
    valid = [frame for frame in frames if frame is not None and not frame.empty]

    columns = [
        "Roll No (PDF)", "Exam Roll No (PDF)", "Name (PDF)",
        "Source PDF", "PDF Page"
    ]
    if not valid:
        return pd.DataFrame(columns=columns)

    combined = pd.concat(valid, ignore_index=True)

    for col in columns:
        if col not in combined.columns:
            combined[col] = ""

    for col in ["Roll No (PDF)", "Exam Roll No (PDF)"]:
        combined[col] = clean_ids(combined[col])

    combined["Name (PDF)"] = (
        combined["Name (PDF)"].fillna("").astype(str).str.strip()
    )

    return combined[columns]


def run_audit(excel_df, pdf_df):
    """
    Match students using Roll No. only.
    Then independently verify Seat No. and Student Name.
    PRN and Student ID are not used.
    """
    excel = map_excel_columns(excel_df)

    if pdf_df is None or pdf_df.empty:
        raise ValueError("No student records were extracted from the PDF roster.")

    pdf = pdf_df.copy()

    required_pdf = ["Roll No (PDF)", "Exam Roll No (PDF)", "Name (PDF)"]
    for col in required_pdf:
        if col not in pdf.columns:
            pdf[col] = ""

    pdf["Roll No (PDF)"] = clean_ids(pdf["Roll No (PDF)"])
    pdf["Exam Roll No (PDF)"] = clean_ids(pdf["Exam Roll No (PDF)"])
    pdf["Name (PDF)"] = pdf["Name (PDF)"].fillna("").astype(str).str.strip()

    excel = excel[excel["Roll No (Excel)"] != ""].copy()
    pdf = pdf[pdf["Roll No (PDF)"] != ""].copy()

    if excel.empty:
        raise ValueError("No valid Roll No. values were found in the Excel sheet.")
    if pdf.empty:
        raise ValueError(
            "No PDF Roll No. values were extracted. "
            "Check the PDF table headings or parser."
        )

    # Identify duplicates before merging.
    excel_dup = excel["Roll No (Excel)"].duplicated(keep=False)
    pdf_dup = pdf["Roll No (PDF)"].duplicated(keep=False)
    excel.loc[:, "Duplicate Roll No (Excel)"] = excel_dup
    pdf.loc[:, "Duplicate Roll No (PDF)"] = pdf_dup

    merged = pd.merge(
        excel,
        pdf,
        left_on="Roll No (Excel)",
        right_on="Roll No (PDF)",
        how="outer",
        indicator=True,
        suffixes=("_Excel", "_PDF")
    )

    def compare_name(excel_name, pdf_name):
        a = re.sub(r"\s+", " ", str(excel_name or "").strip()).casefold()
        b = re.sub(r"\s+", " ", str(pdf_name or "").strip()).casefold()
        return "MATCH" if a == b else "MISMATCH"

    def evaluate(row):
        if row["_merge"] == "left_only":
            return "MISSING IN PDF"
        if row["_merge"] == "right_only":
            return "EXTRA IN PDF"

        if bool(row.get("Duplicate Roll No (Excel)", False)) or bool(
            row.get("Duplicate Roll No (PDF)", False)
        ):
            return "DUPLICATE ROLL NO"

        seat_excel = str(row.get("Seat No (Excel)", "")).strip()
        seat_pdf = str(row.get("Exam Roll No (PDF)", "")).strip()
        name_excel = str(row.get("Name (Excel)", "")).strip()
        name_pdf = str(row.get("Name (PDF)", "")).strip()

        seat_status = "MATCH" if seat_excel == seat_pdf else "MISMATCH"
        name_status = compare_name(name_excel, name_pdf)

        if seat_status == "MATCH" and name_status == "MATCH":
            return "MATCHED"

        issues = []
        if seat_status == "MISMATCH":
            issues.append("SEAT NO MISMATCH")
        if name_status == "MISMATCH":
            issues.append("NAME MISMATCH")
        return " + ".join(issues)

    merged["Seat No Verification"] = merged.apply(
        lambda row: (
            "NOT AVAILABLE"
            if row["_merge"] != "both"
            else (
                "MATCH"
                if str(row.get("Seat No (Excel)", "")).strip()
                == str(row.get("Exam Roll No (PDF)", "")).strip()
                else "MISMATCH"
            )
        ),
        axis=1
    )

    merged["Name Verification"] = merged.apply(
        lambda row: (
            "NOT AVAILABLE"
            if row["_merge"] != "both"
            else compare_name(
                row.get("Name (Excel)", ""),
                row.get("Name (PDF)", "")
            )
        ),
        axis=1
    )

    merged["Verification Status"] = merged.apply(evaluate, axis=1)

    # Keep the report readable and do not expose the internal merge marker.
    return merged.drop(columns=["_merge"], errors="ignore")
