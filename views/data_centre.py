"""Data Centre: upload, preview, validate and switch datasets."""
import pandas as pd
import streamlit as st

from featuresense import data as D
from featuresense import ui


def _reset_filters() -> None:
    for k in [k for k in st.session_state if str(k).startswith("f_")]:
        del st.session_state[k]


def render(ctx_info: dict) -> None:
    """ctx_info: dict(source, source_name, full, quality)."""
    ui.page_header("Data Centre", "Upload, preview and validate the dataset behind every chart.",
                   [f"Active: {ctx_info['source_name']}"])
    full, q = ctx_info["full"], ctx_info["quality"]
    has_upload = "uploaded" in st.session_state

    # ---- active dataset summary
    ui.kpi_row([
        ui.kpi_card("Rows (clean)", ui.fmt_num(len(full))),
        ui.kpi_card("Columns", ui.fmt_num(len([c for c in full.columns if c not in ("usage_level",)]))),
        ui.kpi_card("Unique users", ui.fmt_num(full["user_id"].nunique())),
        ui.kpi_card("Features", ui.fmt_num(full["feature_name"].nunique())),
        ui.kpi_card("Date span", f"{(full['event_date'].max() - full['event_date'].min()).days + 1} days"),
    ])
    st.write("")

    tab_up, tab_src, tab_q = st.tabs(["⬆️ Upload CSV", "🔀 Switch / reset dataset", "🩺 Data quality"])

    with tab_up:
        st.markdown("Drag and drop a CSV with **user_id, feature_name, event_date** (optional: session_id, event_type, "
                    "usage_count, retained_30d).")
        st.download_button("Download CSV template", D.template_csv(), file_name="featuresense_template.csv",
                           mime="text/csv")
        up = st.file_uploader("Drop your CSV here", type=None, key="uploader",
                              help=f"Max {D.MAX_UPLOAD_MB} MB. Only .csv files are supported.")
        if up is not None:
            try:
                raw = D.read_upload(up.name, up.getvalue())
                prof = D.raw_profile(raw)
                df_new, q_new = D.normalise(raw)
                if df_new.empty:
                    raise D.DataError("No valid rows remain after cleaning. Check that event_date holds real dates and "
                                      "user_id / feature_name are filled in.")
            except D.DataError as exc:
                st.error(f"❌ {exc}")
            except Exception as exc:  # noqa: BLE001
                st.error(f"❌ Could not process the file: {exc}")
            else:
                st.success(f"Detected **{prof['users']:,} users** and **{prof['features']:,} features** in "
                           f"{prof['rows']:,} rows × {prof['columns']} columns.")
                ui.kpi_row([
                    ui.kpi_card("Rows", ui.fmt_num(prof["rows"])),
                    ui.kpi_card("Unique users", ui.fmt_num(prof["users"])),
                    ui.kpi_card("Missing cells", ui.fmt_num(prof["missing_cells"])),
                    ui.kpi_card("Duplicate rows", ui.fmt_num(prof["duplicate_rows"])),
                    ui.kpi_card("Invalid dates", ui.fmt_num(q_new["invalid_dates"])),
                ])
                if q_new["dropped_rows"] or q_new["duplicates_removed"]:
                    st.warning(f"Cleaning will remove {q_new['duplicates_removed']:,} duplicate and "
                               f"{q_new['dropped_rows']:,} invalid rows.")
                if not q_new["has_retention_label"]:
                    st.info("No usable `retained_30d` column — retention-by-feature views will be unavailable.")
                st.markdown("**Preview (first 20 rows)**")
                ui.show_table(raw.head(20))
                if st.button("✅ Use this dataset for analysis", type="primary", key="use_upload"):
                    st.session_state["uploaded"] = dict(df=df_new, quality=q_new, name=up.name)
                    st.session_state["active_source"] = "uploaded"
                    _reset_filters()
                    st.rerun()

    with tab_src:
        options = ["Sample data"] + ([f"Uploaded: {st.session_state['uploaded']['name']}"] if has_upload else [])
        cur = 1 if (st.session_state.get("active_source") == "uploaded" and has_upload) else 0
        choice = st.radio("Dataset used by the dashboard", options, index=cur, key=f"src_radio_{len(options)}")
        want = "uploaded" if choice.startswith("Uploaded") else "sample"
        if want != st.session_state.get("active_source", "sample"):
            st.session_state["active_source"] = want
            _reset_filters()
            st.rerun()
        if not has_upload:
            st.caption("Upload a CSV in the first tab to enable switching.")
        st.divider()
        st.markdown("**Reset** restores the original sample dataset, removes the uploaded one and clears all filters.")
        if st.button("↩️ Reset to original dataset", key="reset_ds"):
            st.session_state.pop("uploaded", None)
            st.session_state["active_source"] = "sample"
            _reset_filters()
            st.rerun()

    with tab_q:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Input rows", f"{q['input_rows']:,}")
        c2.metric("Valid rows", f"{q['clean_rows']:,}")
        c3.metric("Invalid rows dropped", f"{q['dropped_rows']:,}")
        c4.metric("Duplicates removed", f"{q['duplicates_removed']:,}")
        miss = pd.DataFrame({"column": list(q["missing_by_col"]), "missing_values": list(q["missing_by_col"].values())})
        miss["missing_%"] = (miss["missing_values"] / max(q["input_rows"], 1) * 100).round(2)
        st.markdown("**Missing values in the original file**")
        ui.show_table(miss)
        st.markdown("**Cleaned data preview**")
        ui.show_table(full.head(100))
