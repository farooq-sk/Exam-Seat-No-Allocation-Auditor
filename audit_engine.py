import pandas as pd

def clean_ids(series):
    return series.fillna("").astype(str).str.strip().str.replace(r"\\.0$", "", regex=True)

def map_excel_columns(df):
    mapping = {}
    for col in df.columns:
        label = str(col).strip().upper()
        if "SEAT" in label or "EXAM NO" in label: mapping[col] = "Seat No"
        elif "ROLL" in label or "PRN" in label: mapping[col] = "Roll No (Excel)"
        elif "NAME" in label or "STUDENT" in label: mapping[col] = "Name (Excel)"
    df = df.rename(columns=mapping).copy()
    if "Seat No" not in df.columns:
        raise ValueError("Could not identify the Seat Number column in Excel.")
    for col in ["Roll No (Excel)", "Name (Excel)"]:
        if col not in df.columns: df[col] = ""
    df["Seat No"] = clean_ids(df["Seat No"])
    df["Roll No (Excel)"] = clean_ids(df["Roll No (Excel)"])
    df["Name (Excel)"] = df["Name (Excel)"].fillna("").astype(str).str.strip()
    return df

def combine_pdf_data(frames):
    frames = [f for f in frames if f is not None and not f.empty]
    if not frames:
        return pd.DataFrame(columns=["Seat No","Roll No (PDF)","Name (PDF)","Source PDF"])
    df = pd.concat(frames, ignore_index=True)
    df["Seat No"] = clean_ids(df["Seat No"])
    df["Roll No (PDF)"] = clean_ids(df["Roll No (PDF)"])
    return df

def run_audit(excel_df, pdf_df):
    excel_df = map_excel_columns(excel_df)
    if pdf_df.empty: raise ValueError("No PDF student records were extracted.")
    merged = pd.merge(excel_df, pdf_df, on="Seat No", how="outer", indicator=True)
    def status(row):
        if row["_merge"] == "left_only": return "EXTRA IN EXCEL"
        if row["_merge"] == "right_only": return "MISSING IN EXCEL"
        er, pr = str(row.get("Roll No (Excel)","")).strip(), str(row.get("Roll No (PDF)","")).strip()
        en, pn = str(row.get("Name (Excel)","")).strip(), str(row.get("Name (PDF)","")).strip()
        if er and pr and er != pr: return "ROLL NO MISMATCH"
        if en.casefold() != pn.casefold(): return "SPELLING DIFFERENCE"
        return "MATCHED PERFECTLY"
    merged["Verification Status"] = merged.apply(status, axis=1)
    return merged.drop(columns=["_merge"])
