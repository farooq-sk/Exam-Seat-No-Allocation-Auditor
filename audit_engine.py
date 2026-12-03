
import re
import pandas as pd


# ============================================================
# 1. COMMON CLEANING FUNCTIONS
# ============================================================

def clean_ids(series):
    """
    Clean Roll Numbers and Seat Numbers.
    Prevents values such as 9966.0 and nan.
    """

    return (
        series.fillna("")
        .astype(str)
        .str.strip()
        .str.replace(r"\.0$", "", regex=True)
    )


def normalize_heading(value):
    """
    Normalize Excel and PDF headings.

    Examples:
    ROLL NO.          -> ROLLNO
    STUDENT FULL NAME -> STUDENTFULLNAME
    SEAT NO           -> SEATNO
    """

    return re.sub(
        r"[^A-Z0-9]",
        "",
        str(value).upper().strip()
    )


# ============================================================
# 2. IDENTIFY EXCEL COLUMNS
# ============================================================

def identify_columns(columns):
    """
    Identify the three required Excel columns:
    Roll No.
    Seat No.
    Student Full Name

    PRN Number is deliberately ignored.
    """

    normalized = {
        col: normalize_heading(col)
        for col in columns
    }

    def find_heading(accepted_names):

        for col, heading in normalized.items():

            if heading in accepted_names:
                return col

        return None

    roll_col = find_heading({
        "ROLLNO",
        "ROLLNUMBER"
    })

    seat_col = find_heading({
        "SEATNO",
        "SEATNUMBER"
    })

    name_col = find_heading({
        "STUDENTFULLNAME",
        "STUDENTNAME",
        "NAMEOFSTUDENT",
        "FULLNAME"
    })

    return roll_col, seat_col, name_col


# ============================================================
# 3. AUTOMATIC EXCEL HEADER DETECTION
# ============================================================

def map_excel_columns(df):
    """
    Automatically detect Excel headings.

    Supports headings in the first row or within the
    first 20 rows of the worksheet.

    Required fields:

    Excel ROLL NO.          -> Roll No (Excel)
    Excel SEAT NO           -> Seat No (Excel)
    Excel STUDENT FULL NAME -> Name (Excel)

    PRN NUMBER is ignored.
    """

    df = df.copy()

    # First check whether pandas has already read the
    # correct header row.
    roll_col, seat_col, name_col = identify_columns(
        df.columns
    )

    # If headings are not identified, search worksheet rows.
    if not all([roll_col, seat_col, name_col]):

        header_row = None

        for row_index in range(min(20, len(df))):

            row_values = df.iloc[row_index].tolist()

            roll, seat, name = identify_columns(row_values)

            if all([roll, seat, name]):

                header_row = row_index
                break

        if header_row is not None:

            # Set the detected row as column headings.
            df.columns = [
                str(value).strip()
                for value in df.iloc[header_row].tolist()
            ]

            # Remove title rows and the header row.
            df = df.iloc[header_row + 1:].reset_index(
                drop=True
            )

            roll_col, seat_col, name_col = identify_columns(
                df.columns
            )

    # Validate all required columns.
    if roll_col is None:

        raise ValueError(
            "Could not identify the Excel ROLL NO. column. "
            "Expected heading: ROLL NO. or ROLL NO."
        )

    if seat_col is None:

        raise ValueError(
            "Could not identify the Excel SEAT NO column. "
            "Expected heading: SEAT NO."
        )

    if name_col is None:

        raise ValueError(
            "Could not identify the Excel STUDENT FULL NAME "
            "column."
        )

    # Create a clean standardized DataFrame.
    result = pd.DataFrame(index=df.index)

    result["Roll No (Excel)"] = clean_ids(
        df[roll_col]
    )

    result["Seat No (Excel)"] = clean_ids(
        df[seat_col]
    )

    result["Name (Excel)"] = (
        df[name_col]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    # Remove completely empty student records.
    result = result[
        (result["Roll No (Excel)"] != "")
        | (result["Seat No (Excel)"] != "")
        | (result["Name (Excel)"] != "")
    ].copy()

    return result.reset_index(drop=True)


# ============================================================
# 4. COMBINE MULTIPLE PDF ROSTERS
# ============================================================

def combine_pdf_data(frames):
    """
    Combine records extracted from multiple PDF files.

    PDF fields:
    Roll No (PDF)
    Exam Roll No (PDF)
    Name (PDF)
    """

    valid_frames = [
        frame
        for frame in frames
        if frame is not None and not frame.empty
    ]

    columns = [
        "Roll No (PDF)",
        "Exam Roll No (PDF)",
        "Name (PDF)",
        "Source PDF",
        "PDF Page"
    ]

    if not valid_frames:

        return pd.DataFrame(columns=columns)

    combined = pd.concat(
        valid_frames,
        ignore_index=True
    )

    for col in columns:

        if col not in combined.columns:
            combined[col] = ""

    combined["Roll No (PDF)"] = clean_ids(
        combined["Roll No (PDF)"]
    )

    combined["Exam Roll No (PDF)"] = clean_ids(
        combined["Exam Roll No (PDF)"]
    )

    combined["Name (PDF)"] = (
        combined["Name (PDF)"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    return combined[columns]


# ============================================================
# 5. STUDENT NAME COMPARISON
# ============================================================

def compare_names(excel_name, pdf_name):
    """
    Compare student names without considering
    uppercase/lowercase or extra spaces.

    Example:
    ANSARI AKIB RASHID
    Ansari Akib Rashid

    Result: MATCH
    """

    excel_value = re.sub(
        r"\s+",
        " ",
        str(excel_name or "").strip()
    ).casefold()

    pdf_value = re.sub(
        r"\s+",
        " ",
        str(pdf_name or "").strip()
    ).casefold()

    if excel_value == pdf_value:

        return "MATCH"

    return "MISMATCH"


# ============================================================
# 6. MAIN AUDIT ENGINE
# ============================================================

def run_audit(excel_df, pdf_df):
    """
    Main verification function.

    Matching rule:

    1. Match Excel Roll No. with PDF Roll No.
    2. Verify Excel Seat No. against PDF Exam Roll No.
    3. Verify Excel Student Name against PDF Name.

    PRN Number and Student ID are NOT used.

    Returns a complete audit DataFrame.
    """

    # --------------------------------------------------------
    # A. Prepare Excel records
    # --------------------------------------------------------

    excel = map_excel_columns(excel_df)

    # --------------------------------------------------------
    # B. Validate PDF records
    # --------------------------------------------------------

    if pdf_df is None or pdf_df.empty:

        raise ValueError(
            "No student records were extracted from the PDF."
        )

    pdf = pdf_df.copy()

    required_pdf_columns = [
        "Roll No (PDF)",
        "Exam Roll No (PDF)",
        "Name (PDF)"
    ]

    for col in required_pdf_columns:

        if col not in pdf.columns:
            pdf[col] = ""

    pdf["Roll No (PDF)"] = clean_ids(
        pdf["Roll No (PDF)"]
    )

    pdf["Exam Roll No (PDF)"] = clean_ids(
        pdf["Exam Roll No (PDF)"]
    )

    pdf["Name (PDF)"] = (
        pdf["Name (PDF)"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    # --------------------------------------------------------
    # C. Remove records without Roll Numbers
    # --------------------------------------------------------

    excel = excel[
        excel["Roll No (Excel)"] != ""
    ].copy()

    pdf = pdf[
        pdf["Roll No (PDF)"] != ""
    ].copy()

    if excel.empty:

        raise ValueError(
            "No valid Roll Numbers found in Excel."
        )

    if pdf.empty:

        raise ValueError(
            "No valid Roll Numbers extracted from PDF. "
            "Check the PDF parser and table headings."
        )

    # --------------------------------------------------------
    # D. Detect duplicate Roll Numbers
    # --------------------------------------------------------

    excel["Duplicate Roll No (Excel)"] = (
        excel["Roll No (Excel)"]
        .duplicated(keep=False)
    )

    pdf["Duplicate Roll No (PDF)"] = (
        pdf["Roll No (PDF)"]
        .duplicated(keep=False)
    )

    # --------------------------------------------------------
    # E. Match using Roll Number
    # --------------------------------------------------------

    merged = pd.merge(
        excel,
        pdf,
        left_on="Roll No (Excel)",
        right_on="Roll No (PDF)",
        how="outer",
        indicator=True,
        suffixes=("_Excel", "_PDF")
    )

    # --------------------------------------------------------
    # F. Verify Seat Number
    # --------------------------------------------------------

    def verify_seat(row):

        if row["_merge"] != "both":

            return "NOT AVAILABLE"

        excel_seat = str(
            row.get("Seat No (Excel)", "")
        ).strip()

        pdf_seat = str(
            row.get("Exam Roll No (PDF)", "")
        ).strip()

        if excel_seat == pdf_seat:

            return "MATCH"

        return "MISMATCH"

    merged["Seat No Verification"] = merged.apply(
        verify_seat,
        axis=1
    )

    # --------------------------------------------------------
    # G. Verify Student Name
    # --------------------------------------------------------

    def verify_name(row):

        if row["_merge"] != "both":

            return "NOT AVAILABLE"

        return compare_names(
            row.get("Name (Excel)", ""),
            row.get("Name (PDF)", "")
        )

    merged["Name Verification"] = merged.apply(
        verify_name,
        axis=1
    )

    # --------------------------------------------------------
    # H. Generate Final Verification Status
    # --------------------------------------------------------

    def evaluate(row):

        # Student exists in Excel but not PDF.
        if row["_merge"] == "left_only":

            return "MISSING IN PDF"

        # Student exists in PDF but not Excel.
        if row["_merge"] == "right_only":

            return "EXTRA IN PDF"

        # Duplicate Roll Numbers.
        excel_duplicate = bool(
            row.get("Duplicate Roll No (Excel)", False)
        )

        pdf_duplicate = bool(
            row.get("Duplicate Roll No (PDF)", False)
        )

        if excel_duplicate or pdf_duplicate:

            return "DUPLICATE ROLL NO"

        issues = []

        # Seat Number comparison.
        if row["Seat No Verification"] == "MISMATCH":

            issues.append("SEAT NO MISMATCH")

        # Student Name comparison.
        if row["Name Verification"] == "MISMATCH":

            issues.append("NAME MISMATCH")

        # All three fields match.
        if not issues:

            return "MATCHED"

        return " + ".join(issues)

    merged["Verification Status"] = merged.apply(
        evaluate,
        axis=1
    )

    # --------------------------------------------------------
    # I. Add Roll Number Verification Status
    # --------------------------------------------------------

    merged["Roll No Verification"] = merged.apply(
        lambda row: (
            "MATCH"
            if row["_merge"] == "both"
            else "NOT FOUND"
        ),
        axis=1
    )

    # --------------------------------------------------------
    # J. Prepare Final Report
    # --------------------------------------------------------

    report_columns = [
        "Roll No (Excel)",
        "Roll No (PDF)",
        "Roll No Verification",
        "Seat No (Excel)",
        "Exam Roll No (PDF)",
        "Seat No Verification",
        "Name (Excel)",
        "Name (PDF)",
        "Name Verification",
        "Verification Status",
        "Duplicate Roll No (Excel)",
        "Duplicate Roll No (PDF)",
        "Source PDF",
        "PDF Page"
    ]

    # Keep only columns that exist.
    report_columns = [
        col
        for col in report_columns
        if col in merged.columns
    ]

    final_report = merged[report_columns].copy()

    return final_report.reset_index(drop=True)
