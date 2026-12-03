
import pandas as pd


def clean_ids(series):
    return (
        series.fillna("")
        .astype(str)
        .str.strip()
        .str.replace(r"\.0$", "", regex=True)
    )


def map_excel_columns(df):
    mapping = {}

    for col in df.columns:
        label = str(col).strip().upper()

        # Seat number or examination number
        if (
            "SEAT" in label
            or "EXAM ROLL" in label
            or "EXAMINATION ROLL" in label
            or "EXAM NO" in label
            or "EXAMINATION NO" in label
        ):
            mapping[col] = "Seat No"

        elif "ROLL" in label or "PRN" in label:
            mapping[col] = "Roll No (Excel)"

        elif "NAME" in label or "STUDENT" in label:
            mapping[col] = "Name (Excel)"

    df = df.rename(columns=mapping).copy()

    # Use Seat No if available; otherwise use Roll No / PRN
    if "Seat No" not in df.columns:
        if "Roll No (Excel)" in df.columns:
            df["Seat No"] = df["Roll No (Excel)"]
        else:
            raise ValueError(
                "Excel must contain either Seat No, Exam Roll No, Roll No or PRN."
            )

    for col in ["Roll No (Excel)", "Name (Excel)"]:
        if col not in df.columns:
            df[col] = ""

    df["Seat No"] = clean_ids(df["Seat No"])
    df["Roll No (Excel)"] = clean_ids(df["Roll No (Excel)"])
    df["Name (Excel)"] = (
        df["Name (Excel)"].fillna("").astype(str).str.strip()
    )

    return df


def combine_pdf_data(frames):
    frames = [
        f for f in frames
        if f is not None and not f.empty
    ]

    if not frames:
        return pd.DataFrame(
            columns=[
                "Seat No",
                "Roll No (PDF)",
                "Name (PDF)",
                "Source PDF"
            ]
        )

    df = pd.concat(frames, ignore_index=True)

    for col in ["Seat No", "Roll No (PDF)"]:
        if col not in df.columns:
            df[col] = ""

        df[col] = clean_ids(df[col])

    return df


def run_audit(excel_df, pdf_df):
    excel_df = map_excel_columns(excel_df)

    if pdf_df.empty:
        raise ValueError("No PDF student records were extracted.")

    # Determine which identifier is available in Excel.
    excel_has_seat = (
        "Seat No" in excel_df.columns
        and excel_df["Seat No"].ne("").any()
    )

    if excel_has_seat:
        match_column = "Seat No"
        pdf_match_column = "Seat No"
    else:
        match_column = "Seat No"
        pdf_match_column = "Roll No (PDF)"

    # Use the selected identifier as the common matching key.
    pdf_df = pdf_df.copy()

    pdf_df["Match Key"] = clean_ids(
        pdf_df[pdf_match_column]
    )

    excel_df["Match Key"] = clean_ids(
        excel_df[match_column]
    )

    pdf_df = pdf_df[pdf_df["Match Key"] != ""]
    excel_df = excel_df[excel_df["Match Key"] != ""]

    merged = pd.merge(
        excel_df,
        pdf_df,
        on="Match Key",
        how="outer",
        indicator=True
    )

    def evaluate(row):
        if row["_merge"] == "left_only":
            return "EXTRA IN EXCEL"

        if row["_merge"] == "right_only":
            return "MISSING IN EXCEL"

        excel_name = str(row.get("Name (Excel)", "")).strip()
        pdf_name = str(row.get("Name (PDF)", "")).strip()

        excel_roll = str(row.get("Roll No (Excel)", "")).strip()
        pdf_roll = str(row.get("Roll No (PDF)", "")).strip()

        if excel_roll and pdf_roll and excel_roll != pdf_roll:
            return "ROLL NO MISMATCH"

        if excel_name.casefold() != pdf_name.casefold():
            return "SPELLING DIFFERENCE"

        return "MATCHED PERFECTLY"

    merged["Verification Status"] = merged.apply(
        evaluate, axis=1
    )

    return merged.drop(columns=["_merge", "Match Key"])
