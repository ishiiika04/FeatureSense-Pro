"""Reports: export results for sharing."""
import streamlit as st

from featuresense import metrics as M
from featuresense import reports, ui
from featuresense.insights import generate_insights


def render(ctx: M.Ctx, user: dict) -> None:
    ui.page_header("Reports", "Export the current selection for sharing.", ctx.describe())
    if ctx.empty:
        return ui.empty_state()
    insights = generate_insights(ctx)
    stamp = f"{ctx.filters.start:%Y%m%d}_{ctx.filters.end:%Y%m%d}"

    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="fs-card"><b>📄 CSV exports</b><br><span style="color:#9096A6">'
                    'Filtered clean data and the feature summary.</span></div>', unsafe_allow_html=True)
        st.download_button("⬇️ Filtered data (CSV)", reports.clean_export(ctx.df).to_csv(index=False).encode("utf-8"),
                           file_name=f"featuresense_data_{stamp}.csv", mime="text/csv", key="dl_csv_data")
        st.download_button("⬇️ Feature summary (CSV)",
                           M.feature_summary(ctx.df).round(3).to_csv(index=False).encode("utf-8"),
                           file_name=f"featuresense_feature_summary_{stamp}.csv", mime="text/csv", key="dl_csv_fs")
    with c2:
        st.markdown('<div class="fs-card"><b>📊 Excel workbook</b><br><span style="color:#9096A6">'
                    'Summary, features, trends, insights and data in separate sheets.</span></div>',
                    unsafe_allow_html=True)
        if st.button("Build Excel summary", key="mk_xlsx"):
            with st.spinner("Building workbook…"):
                st.session_state["_xlsx"] = reports.build_excel(ctx, insights, user["full_name"])
                st.session_state["_xlsx_stamp"] = stamp
        if "_xlsx" in st.session_state:
            st.download_button("⬇️ Download Excel (.xlsx)", st.session_state["_xlsx"],
                               file_name=f"featuresense_summary_{st.session_state['_xlsx_stamp']}.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="dl_xlsx")
            st.caption("Built from the filters at the time you clicked. Rebuild after changing filters.")

    st.markdown("### 📑 PDF report")
    title = st.text_input("Report title", "FeatureSense Product Analytics Report", key="pdf_title")
    labels = {"kpis": "Key metrics", "adoption": "Feature adoption chart", "activity": "Monthly active users chart",
              "table": "Feature summary table", "insights": "Key observations"}
    chosen = st.multiselect("Sections to include", list(labels), default=list(labels),
                            format_func=lambda k: labels[k], key="pdf_sections")
    if st.button("Build PDF report", type="primary", key="mk_pdf"):
        with st.spinner("Building PDF…"):
            st.session_state["_pdf"] = reports.build_pdf(ctx, insights, title, user["full_name"], set(chosen))
            st.session_state["_pdf_stamp"] = stamp
    if "_pdf" in st.session_state:
        st.download_button("⬇️ Download PDF", st.session_state["_pdf"],
                           file_name=f"featuresense_report_{st.session_state['_pdf_stamp']}.pdf",
                           mime="application/pdf", key="dl_pdf")
        st.caption("Built from the filters at the time you clicked. Rebuild after changing filters.")
