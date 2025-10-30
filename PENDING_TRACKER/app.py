import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime
import io
import streamlit as st

# ---------------- GOOGLE SHEETS SETTINGS ----------------
SERVICE_ACCOUNT_FILE = "sheetconnector-468508-feaad538b096.json"
SPREADSHEET_ID = "1rfrwhe5pEuf7yWs2mCRRCw-pQUDLW-VXjYrzzqW3_FU"
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]

ADMIN_PASSWORD = "ASHph7#"

# ---------------- FUNCTIONS ----------------
def connect_to_gsheet():
    creds = Credentials.from_service_account_file(SERVICE_ACCOUNT_FILE, scopes=SCOPES)
    return gspread.authorize(creds).open_by_key(SPREADSHEET_ID)

def upload_dataframe_to_tab(df, sheet_name):
    try:
        gc = connect_to_gsheet()
        try:
            ws = gc.worksheet(sheet_name)
        except gspread.WorksheetNotFound:
            ws = gc.add_worksheet(title=sheet_name, rows="1000", cols="20")
        ws.clear()
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ws.update("A1", [["Last Updated:", timestamp]])
        ws.update("A3", [df.columns.tolist()] + df.values.tolist())
        return True
    except Exception as e:
        st.error(f"❌ Failed to upload to Google Sheets: {e}")
        return False

def read_file(uploaded_file):
    if uploaded_file.name.endswith((".xlsx", ".xls")):
        return pd.read_excel(uploaded_file)
    elif uploaded_file.name.endswith(".csv"):
        return pd.read_csv(uploaded_file)
    elif uploaded_file.name.endswith(".tsv"):
        return pd.read_csv(uploaded_file, sep="\t")
    else:
        raise ValueError("Unsupported file format.")

# ---------------- STREAMLIT APP ----------------
st.set_page_config(page_title="GL Pending Analyzer", layout="centered")
st.title("📊 GL Pending Analyzer")
st.markdown("---")

# ---------------- FILE UPLOAD ----------------
gl_file = st.file_uploader("📤 Upload GL Pending File", type=["xlsx","xls","csv","tsv"])

if gl_file:
    # ---------------- Report Type Selection ----------------
    report_choice = st.radio("📌 Select Report to Generate:", ["Consolidated", "Customer-Level"])

    if st.button("▶️ Run GL Pending Report"):
        try:
            df = read_file(gl_file)
            required_cols = ["Branch Name", "New Account", "Principal OS", "Total OS", "Customer Name", "Customer ID"]
            missing_cols = [c for c in required_cols if c not in df.columns]
            if missing_cols:
                st.error(f"❌ Missing columns: {missing_cols}")
            else:
                # ---------------- Consolidated Report ----------------
                if report_choice == "Consolidated":
                    consolidated = df.groupby("Branch Name").agg({
                        "New Account": "count",
                        "Principal OS": "sum",
                        "Total OS": "sum"
                    }).reset_index()
                    st.subheader("📊 GL Pending Consolidated Report")
                    st.dataframe(consolidated, use_container_width=True)
                    st.session_state["merged_df"] = consolidated

                    # Excel download
                    output_con = io.BytesIO()
                    consolidated.to_excel(output_con, index=False, sheet_name="GL&PL_CONSOLIDATED")
                    st.download_button(
                        "⬇️ Download GL Pending Consolidated",
                        data=output_con.getvalue(),
                        file_name="gl_pending_consolidated.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    )

                # ---------------- Customer-Level Report ----------------
                elif report_choice == "Customer-Level":
                    customer_report = df[required_cols].copy()
                    st.subheader("📄 GL Pending Customer Report")
                    st.dataframe(customer_report, use_container_width=True)
                    st.session_state["customer_df"] = customer_report

                    # Excel download
                    output_cust = io.BytesIO()
                    customer_report.to_excel(output_cust, index=False, sheet_name="GL&PL_ALL")
                    st.download_button(
                        "⬇️ Download GL Pending Customer Report",
                        data=output_cust.getvalue(),
                        file_name="gl_pending_customer.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    )

        except Exception as e:
            st.error(f"❌ Error processing GL Pending Report: {e}")

# ---------------- GOOGLE SHEET UPLOAD ----------------
if "merged_df" in st.session_state or "customer_df" in st.session_state:
    with st.expander("🔐 Admin Upload to Google Sheet"):
        password_input = st.text_input("Enter Admin Password", type="password")
        if st.button("🔗 Upload to Google Sheet"):
            if password_input == ADMIN_PASSWORD:
                with st.spinner("🔄 Uploading report to Google Sheet..."):
                    # Upload Consolidated
                    if "merged_df" in st.session_state:
                        if upload_dataframe_to_tab(st.session_state["merged_df"], "GL&PL_CONSOLIDATED"):
                            st.success("✅ Consolidated report uploaded to Google Sheet tab: GL&PL_CONSOLIDATED")
                        else:
                            st.error("⚠️ Consolidated report upload failed.")

                    # Upload Customer-Level
                    if "customer_df" in st.session_state:
                        if upload_dataframe_to_tab(st.session_state["customer_df"], "GL&PL_ALL"):
                            st.success("✅ Customer-level report uploaded to Google Sheet tab: GL&PL_ALL")
                        else:
                            st.error("⚠️ Customer report upload failed.")
            else:
                st.error("❌ Incorrect password. Access denied.")
else:
    st.info("📎 Please upload and run a GL Pending report before connecting to Google Sheets.")
