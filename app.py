import io
import pandas as pd
import streamlit as st

from course_manager import (
    load_config, save_config, get_active_courses, find_course,
    detect_years, add_course, set_course_active
)
from pdf_parser import parse_seating_pdf
from audit_engine import combine_pdf_data, run_audit

st.set_page_config(
    page_title="Seat Allocation Auditor",
    page_icon="🎓",
    layout="wide"
)

st.title("🎓 Seat Allocation Verification Dashboard")
st.caption(
    "Verify student Roll No., Seat No. and Name between Excel and PDF rosters."
)

try:
    config = load_config()
except Exception as exc:
    st.error(f"Could not load course configuration: {exc}")
    st.stop()

with st.sidebar:
    st.header("📚 Course Management")

    with st.expander("➕ Add new course"):
        with st.form("add_course_form", clear_on_submit=True):
            course_name = st.text_input("Course name")
            course_code = st.text_input("Course short code")
            duration = st.number_input(
                "Course duration (years)", min_value=1, max_value=8, value=3
            )
            aliases = st.text_input(
                "Filename aliases (comma-separated)",
                help="Optional aliases used in Excel sheet names and PDF filenames."
            )
            submitted = st.form_submit_button("Add course")

            if submitted:
                try:
                    config = add_course(
                        config, course_name, course_code, duration, aliases
                    )
                    save_config(config)
                    st.success(f"Added {course_name} ({course_code}).")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    with st.expander("⚙️ Enable / disable courses"):
        for course in config.get("courses", []):
            left, right = st.columns([3, 1])
            left.write(f"**{course['code']}** — {course['name']}")

            if course.get("active", True):
                if right.button("Disable", key=f"disable_{course['code']}"):
                    set_course_active(config, course["code"], False)
                    save_config(config)
                    st.rerun()
            else:
                if right.button("Enable", key=f"enable_{course['code']}"):
                    set_course_active(config, course["code"], True)
                    save_config(config)
                    st.rerun()

    st.divider()
    st.header("📁 Upload Data")
    excel_file = st.file_uploader(
        "1. Upload Excel workbook", type=["xlsx", "xls"]
    )
    pdf_files = st.file_uploader(
        "2. Upload PDF roster(s)", type=["pdf"], accept_multiple_files=True
    )

if excel_file:
    try:
        excel_file.seek(0)
        workbook = pd.ExcelFile(excel_file)
        selected_sheet = st.selectbox(
            "Select Excel sheet / tab:", workbook.sheet_names
        )

        detected_course = find_course(selected_sheet, config)
        detected_years = detect_years(selected_sheet, config)

        if detected_course:
            st.info(
                f"Detected course: **{detected_course['name']} "
                f"({detected_course['code']})**"
            )
        else:
            st.warning(
                "Course code not detected. You can select the PDF roster manually."
            )

        if detected_years:
            st.caption("Detected year(s): " + ", ".join(detected_years))

        if pdf_files:
            suggested = []
            if detected_course:
                for pdf in pdf_files:
                    pdf_course = find_course(pdf.name, config)
                    if pdf_course and pdf_course["code"] == detected_course["code"]:
                        suggested.append(pdf.name)

            selected_pdf_names = st.multiselect(
                "Select all PDF roster files for this Excel sheet:",
                options=[pdf.name for pdf in pdf_files],
                default=suggested,
                help="Select all PDFs that contain students for this Excel sheet."
            )

            if st.button(
                "🚀 Run Verification Audit",
                type="primary",
                disabled=not selected_pdf_names
            ):
                excel_file.seek(0)
                excel_df = pd.read_excel(
                    excel_file, sheet_name=selected_sheet
                )

                selected_files = [
                    pdf for pdf in pdf_files
                    if pdf.name in selected_pdf_names
                ]

                parsed_frames = []
                parse_errors = []
                progress = st.progress(0)

                for index, pdf in enumerate(selected_files, start=1):
                    try:
                        pdf.seek(0)
                        parsed = parse_seating_pdf(pdf)

                        if not parsed.empty:
                            parsed_frames.append(parsed)
                        else:
                            parse_errors.append(
                                f"{pdf.name}: no matching roster table extracted."
                            )
                    except Exception as exc:
                        parse_errors.append(f"{pdf.name}: {exc}")

                    progress.progress(index / len(selected_files))

                for error in parse_errors:
                    st.warning(error)

                pdf_df = combine_pdf_data(parsed_frames)

                if pdf_df.empty:
                    st.error(
                        "No student records could be extracted. "
                        "Check that the PDF is text-based and its table headings "
                        "match the supported college roster format."
                    )
                    st.stop()

                result = run_audit(excel_df, pdf_df)

                st.success(
                    f"Audit completed for **{selected_sheet}** using "
                    f"**{len(selected_files)} PDF file(s)**."
                )

                status = result["Verification Status"]
                total = len(result)
                matched = int((status == "MATCHED").sum())
                missing = int((status == "MISSING IN PDF").sum())
                extra = int((status == "EXTRA IN PDF").sum())
                duplicate = int((status == "DUPLICATE ROLL NO").sum())
                mismatch = total - matched - missing - extra - duplicate

                c1, c2, c3, c4, c5 = st.columns(5)
                c1.metric("Matched", matched)
                c2.metric("Mismatches", mismatch)
                c3.metric("Missing in PDF", missing)
                c4.metric("Extra in PDF", extra)
                c5.metric("Duplicate Roll No.", duplicate)

                st.subheader("📋 Audit Results")
                st.dataframe(result, use_container_width=True, hide_index=True)

                output = io.BytesIO()
                with pd.ExcelWriter(output, engine="openpyxl") as writer:
                    result.to_excel(
                        writer, index=False, sheet_name="Audit_Report"
                    )

                    summary = (
                        result["Verification Status"]
                        .value_counts()
                        .rename_axis("Verification Status")
                        .reset_index(name="Count")
                    )
                    summary.to_excel(
                        writer, index=False, sheet_name="Summary"
                    )

                safe_name = "".join(
                    char if char.isalnum() or char in "-_" else "_"
                    for char in selected_sheet
                )

                st.download_button(
                    "📥 Download Audit Report (.xlsx)",
                    data=output.getvalue(),
                    file_name=f"Seat_Audit_{safe_name}.xlsx",
                    mime=(
                        "application/vnd.openxmlformats-officedocument."
                        "spreadsheetml.sheet"
                    )
                )

    except Exception as exc:
        st.error(f"Unable to process the workbook: {exc}")

else:
    st.info("👈 Upload your Excel workbook and PDF rosters in the sidebar.")

st.divider()
st.caption(
    "Matching rule: Roll No. is the primary identifier. Seat No. and Student "
    "Name are verified after matching. PRN Number and Student ID are ignored."
)
