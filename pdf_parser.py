import re
import pandas as pd
import pdfplumber


def clean_value(value):
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def _normalise_header(value):
    return re.sub(r"[^A-Z0-9]", "", clean_value(value).upper())


def parse_seating_pdf(pdf_file):
    """
    Parse the college's Exam Roll Number List PDF format.

    Expected columns:
      Sr. No. | Student ID | Roll No. | Name of Student | Exam Roll No.

    Student ID is extracted only for reference, never used for matching.
    """
    records = []
    pdf_file.seek(0)

    with pdfplumber.open(pdf_file) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            tables = page.extract_tables() or []

            for table in tables:
                if not table:
                    continue

                header_index = None
                column_map = {}

                for row_index, row in enumerate(table):
                    headers = [_normalise_header(cell) for cell in row]
                    joined = " ".join(headers)

                    has_roll = any(
                        h in ("ROLLNO", "ROLLNUMBER") for h in headers
                    )
                    has_exam_roll = any(
                        h in ("EXAMROLLNO", "EXAMROLLNUMBER") for h in headers
                    )
                    has_name = any(
                        h in ("NAMEOFSTUDENT", "STUDENTNAME") for h in headers
                    )

                    if has_roll and has_exam_roll and has_name:
                        header_index = row_index

                        for col_index, header in enumerate(headers):
                            if header in ("STUDENTID", "STUDENTIDNO"):
                                column_map["Student ID"] = col_index
                            elif header in ("ROLLNO", "ROLLNUMBER"):
                                column_map["Roll No (PDF)"] = col_index
                            elif header in ("EXAMROLLNO", "EXAMROLLNUMBER"):
                                column_map["Exam Roll No (PDF)"] = col_index
                            elif header in ("NAMEOFSTUDENT", "STUDENTNAME"):
                                column_map["Name (PDF)"] = col_index
                            elif header in ("SRNO", "SR"):
                                column_map["Sr. No."] = col_index
                        break

                if header_index is None:
                    continue

                for row in table[header_index + 1:]:
                    if not row:
                        continue

                    def get(field):
                        idx = column_map.get(field)
                        if idx is None or idx >= len(row):
                            return ""
                        return clean_value(row[idx])

                    record = {
                        "Sr. No.": get("Sr. No."),
                        "Student ID": get("Student ID"),
                        "Roll No (PDF)": get("Roll No (PDF)"),
                        "Name (PDF)": get("Name (PDF)"),
                        "Exam Roll No (PDF)": get("Exam Roll No (PDF)"),
                        "Source PDF": getattr(pdf_file, "name", "Uploaded PDF"),
                        "PDF Page": page_number
                    }

                    # Skip repeated headers, blank rows and non-student rows.
                    if (
                        record["Roll No (PDF)"]
                        and record["Exam Roll No (PDF)"]
                        and record["Name (PDF)"]
                    ):
                        if _normalise_header(record["Roll No (PDF)"]) != "ROLLNO":
                            records.append(record)

    columns = [
        "Sr. No.", "Student ID", "Roll No (PDF)", "Name (PDF)",
        "Exam Roll No (PDF)", "Source PDF", "PDF Page"
    ]
    result = pd.DataFrame(records, columns=columns)

    if not result.empty:
        result["Roll No (PDF)"] = (
            result["Roll No (PDF)"].astype(str).str.strip()
        )
        result["Exam Roll No (PDF)"] = (
            result["Exam Roll No (PDF)"].astype(str).str.strip()
        )

    return result
