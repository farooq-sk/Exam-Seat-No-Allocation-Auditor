import io
import pandas as pd
import streamlit as st
from course_manager import load_config, save_config, get_active_courses, find_course, detect_years, add_course, set_course_active
from pdf_parser import parse_seating_pdf
from audit_engine import combine_pdf_data, run_audit

st.set_page_config(page_title="Seat Allocation Auditor", page_icon="🎓", layout="wide")
st.title("🎓 Seat Allocation Verification Dashboard")
st.caption("Modular course-based Excel and PDF seat-allocation verification.")

config = load_config()

with st.sidebar:
    st.header("📚 Course Management")
    with st.expander("➕ Add new course"):
        with st.form("add_course", clear_on_submit=True):
            name = st.text_input("Course name")
            code = st.text_input("Course short code")
            duration = st.number_input("Course duration (years)", 1, 8, 3)
            aliases = st.text_input("Filename aliases (comma-separated)", help="Optional extra words/codes used in PDF or sheet names.")
            submit = st.form_submit_button("Add course")
            if submit:
                try:
                    config = add_course(config, name, code, duration, aliases)
                    save_config(config)
                    st.success(f"Added {name} ({code}).")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    with st.expander("⚙️ Enable / disable courses"):
        for course in config.get("courses", []):
            a, b = st.columns([3, 1])
            a.write(f"**{course['code']}** — {course['name']}")
            if course.get("active", True):
                if b.button("Disable", key="off_"+course["code"]):
                    set_course_active(config, course["code"], False)
                    save_config(config)
                    st.rerun()
            else:
                if b.button("Enable", key="on_"+course["code"]):
                    set_course_active(config, course["code"], True)
                    save_config(config)
                    st.rerun()

    st.divider()
    st.header("📁 Upload Data")
    excel_file = st.file_uploader("1. Upload Excel workbook", type=["xlsx","xls"])
    pdf_files = st.file_uploader("2. Upload PDF roster(s)", type=["pdf"], accept_multiple_files=True)

if excel_file:
    try:
        excel_file.seek(0)
        workbook = pd.ExcelFile(excel_file)
        sheet = st.selectbox("Select Excel sheet / tab:", workbook.sheet_names)
        course = find_course(sheet, config)
        years = detect_years(sheet, config)
        if course:
            st.info(f"Detected course: **{course['name']} ({course['code']})**")
        else:
            st.warning("Course code not detected. You can still select the PDF files manually.")
        if years:
            st.caption("Detected year(s): " + ", ".join(years))

        if pdf_files:
            suggested = []
            if course:
                for pdf in pdf_files:
                    pdf_course = find_course(pdf.name, config)
                    if pdf_course and pdf_course["code"] == course["code"]:
                        suggested.append(pdf.name)

            selected_names = st.multiselect(
                "Select all PDF roster files for this Excel sheet:",
                [p.name for p in pdf_files],
                default=suggested,
                help="If this Excel sheet contains FY, SY and TY students, select all three corresponding PDF rosters."
            )

            if st.button("🚀 Run Verification Audit", type="primary", disabled=not selected_names):
                excel_file.seek(0)
                excel_df = pd.read_excel(excel_file, sheet_name=sheet)
                chosen = [p for p in pdf_files if p.name in selected_names]
                frames, errors = [], []
                progress = st.progress(0)
                for i, pdf in enumerate(chosen, 1):
                    try:
                        pdf.seek(0)
                        frame = parse_seating_pdf(pdf)
                        if not frame.empty: frames.append(frame)
                        else: errors.append(f"{pdf.name}: no table rows extracted")
                    except Exception as exc:
                        errors.append(f"{pdf.name}: {exc}")
                    progress.progress(i/len(chosen))
                for error in errors: st.warning(error)

                pdf_df = combine_pdf_data(frames)
                if pdf_df.empty:
                    st.error("No student records were extracted. Check that the PDFs contain selectable text and tables.")
                    st.stop()

                result = run_audit(excel_df, pdf_df)
                st.success(f"Audit completed for **{sheet}** using **{len(chosen)} PDF file(s)**.")
                status = result["Verification Status"]
                c1,c2,c3,c4 = st.columns(4)
                c1.metric("Matched Perfectly", int((status=="MATCHED PERFECTLY").sum()))
                c2.metric("Spelling Differences", int((status=="SPELLING DIFFERENCE").sum()))
                c3.metric("Roll No Mismatches", int((status=="ROLL NO MISMATCH").sum()))
                c4.metric("Extra / Missing", int(status.isin(["EXTRA IN EXCEL","MISSING IN EXCEL"]).sum()))
                st.subheader("📋 Audit Results")
                st.dataframe(result, use_container_width=True, hide_index=True)

                output = io.BytesIO()
                with pd.ExcelWriter(output, engine="openpyxl") as writer:
                    result.to_excel(writer, index=False, sheet_name="Audit_Report")
                    result["Verification Status"].value_counts().rename_axis("Status").reset_index(name="Count").to_excel(writer, index=False, sheet_name="Summary")
                safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in sheet)
                st.download_button("📥 Download Audit Report (.xlsx)", output.getvalue(),
                    file_name=f"Seat_Audit_{safe}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        else:
            st.info("Upload PDF roster(s) using the sidebar.")
    except Exception as exc:
        st.error(f"Unable to process the workbook: {exc}")
else:
    st.info("👈 Upload your Excel workbook and PDF rosters in the sidebar.")

st.divider()
st.caption("PDF extraction currently supports text-based PDFs with table headings. Scanned PDFs require OCR. Course changes are stored in config/courses.json; on Streamlit Cloud, runtime file edits may be lost after restart/redeployment. Commit configuration changes to GitHub or connect persistent storage for permanent administration.")
