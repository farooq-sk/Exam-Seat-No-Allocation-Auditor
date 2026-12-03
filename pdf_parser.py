import pandas as pd
import pdfplumber

def parse_seating_pdf(pdf_file):
    records = []
    pdf_file.seek(0)
    with pdfplumber.open(pdf_file) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables() or []:
                if not table or len(table) < 2:
                    continue
                header_idx = seat_idx = roll_idx = name_idx = None
                for ri, row in enumerate(table):
                    if not row:
                        continue
                    cells = [str(c or "").upper().replace("\\n", " ").strip() for c in row]
                    joined = " ".join(cells)
                    if any(k in joined for k in ["SEAT", "EXAM"]) and any(
                        k in joined for k in ["ROLL", "NAME", "STUDENT", "PRN"]
                    ):
                        header_idx = ri
                        for ci, cell in enumerate(cells):
                            if "SEAT" in cell or "EXAM" in cell: seat_idx = ci
                            elif "ROLL" in cell or "PRN" in cell: roll_idx = ci
                            elif "NAME" in cell or "STUDENT" in cell: name_idx = ci
                        break
                if header_idx is None:
                    continue
                for row in table[header_idx+1:]:
                    if not row: continue
                    cells = [str(c or "").strip().replace("\\n", " ") for c in row]
                    def cell(idx):
                        return cells[idx].strip() if idx is not None and idx < len(cells) else ""
                    seat, roll, name = cell(seat_idx), cell(roll_idx), cell(name_idx)
                    seat = seat if seat.isdigit() else ""
                    roll = roll if roll.isdigit() else ""
                    if not seat or not roll:
                        digits = [c for c in cells if c.isdigit() and len(c) <= 10]
                        if len(digits) >= 2:
                            roll, seat = roll or digits[0], seat or digits[-1]
                    if not name:
                        excluded = ["SR","STUDENT","EXAM","SEAT","ROLL","PRN","PAGE","ID"]
                        name = " ".join(c for c in cells if c and len(c)>2 and not c.isdigit()
                                        and not any(x in c.upper() for x in excluded))
                    if seat and roll:
                        records.append({"Seat No":seat,"Roll No (PDF)":roll,
                                        "Name (PDF)":name,"Source PDF":getattr(pdf_file,"name","PDF")})
    df = pd.DataFrame(records)
    if not df.empty:
        df = df.drop_duplicates(subset=["Seat No","Roll No (PDF)","Name (PDF)"])
    return df
