
import streamlit as st
import pandas as pd
import sqlite3
import hashlib
import qrcode
from io import BytesIO
from datetime import date
from urllib.parse import quote

# DATABASE CONNECTION
def get_connection():
    return sqlite3.connect("freshtrace.db")

def create_database():
    conn = get_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id TEXT UNIQUE NOT NULL,
            product TEXT NOT NULL,
            production_date TEXT NOT NULL,
            shift TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS inspections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id TEXT NOT NULL,
            inspection_date TEXT NOT NULL,
            appearance TEXT NOT NULL,
            packaging TEXT NOT NULL,
            labelling TEXT NOT NULL,
            outcome TEXT NOT NULL,
            notes TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS ncrs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ncr_reference TEXT UNIQUE NOT NULL,
            batch_id TEXT NOT NULL,
            defect_category TEXT NOT NULL,
            description TEXT NOT NULL,
            severity TEXT NOT NULL,
            corrective_action TEXT,
            status TEXT NOT NULL,
            created_date TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS ncr_followups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ncr_reference TEXT NOT NULL,
            previous_status TEXT NOT NULL,
            new_status TEXT NOT NULL,
            followup_notes TEXT NOT NULL,
            update_date TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS ai_predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            appearance_defects INTEGER,
            packaging_defects INTEGER,
            labelling_defects INTEGER,
            previous_failures INTEGER,
            production_shift TEXT,
            prediction INTEGER,
            risk_probability REAL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()

create_database()

# PAGE SETTINGS
st.set_page_config(
    page_title="FreshTrace AI",
    page_icon="🥗",
    layout="wide"
)

st.title("🥗 FreshTrace AI")
st.subheader("Smart Quality Monitoring & Batch Traceability")
st.write("Fresh Quality Foods Australia | Ready-to-Eat Meals")

# LIVE QR BATCH PAGE
# Opening the app with ?batch=FQF-001 shows only this batch page.
qr_batch_id = st.query_params.get("batch")

if qr_batch_id:
    st.divider()
    st.header(f"🔎 Live Batch Page: {qr_batch_id}")

    conn = get_connection()
    live_batch = pd.read_sql_query(
        "SELECT * FROM batches WHERE batch_id = ?",
        conn,
        params=(qr_batch_id,)
    )
    live_inspections = pd.read_sql_query(
        "SELECT * FROM inspections WHERE batch_id = ? ORDER BY id DESC",
        conn,
        params=(qr_batch_id,)
    )
    live_ncrs = pd.read_sql_query(
        "SELECT * FROM ncrs WHERE batch_id = ? ORDER BY id DESC",
        conn,
        params=(qr_batch_id,)
    )
    live_followups = pd.read_sql_query(
        """
        SELECT f.* FROM ncr_followups f
        JOIN ncrs n ON f.ncr_reference = n.ncr_reference
        WHERE n.batch_id = ?
        ORDER BY f.id DESC
        """,
        conn,
        params=(qr_batch_id,)
    )
    latest_ai = pd.read_sql_query(
        "SELECT * FROM ai_predictions ORDER BY id DESC LIMIT 1",
        conn
    )
    conn.close()

    if live_batch.empty:
        st.error("Batch not found. Please check the Batch ID in the QR code.")
    else:
        batch_row = live_batch.iloc[0]
        col1, col2, col3 = st.columns(3)
        col1.metric("Product", batch_row["product"])
        col2.metric("Production Date", batch_row["production_date"])
        col3.metric("Shift", batch_row["shift"])

        latest_outcome = "No inspection yet"
        if not live_inspections.empty:
            latest_outcome = live_inspections.iloc[0]["outcome"]
        open_ncr_count = 0
        if not live_ncrs.empty:
            open_ncr_count = int((live_ncrs["status"] != "Closed").sum())
        latest_risk = "No AI prediction yet"
        if not latest_ai.empty:
            latest_risk = f"{latest_ai.iloc[0]['risk_probability']:.1f}%"

        col1, col2, col3 = st.columns(3)
        col1.metric("Latest Inspection", latest_outcome)
        col2.metric("Open NCRs", open_ncr_count)
        col3.metric("Latest AI Risk", latest_risk)
        st.caption(
            "AI risk is an experimental synthetic-data estimate only. "
            "It is not a food safety or batch release decision."
        )

        if not latest_ai.empty:
            ai_row = latest_ai.iloc[0]
            st.subheader("Why AI Risk Is This Level")
            reasons = []
            if ai_row["packaging_defects"] >= 3:
                reasons.append(f"Packaging defect indicators are high ({int(ai_row['packaging_defects'])}).")
            if ai_row["appearance_defects"] >= 3:
                reasons.append(f"Appearance defect indicators are high ({int(ai_row['appearance_defects'])}).")
            if ai_row["labelling_defects"] >= 3:
                reasons.append(f"Labelling defect indicators are high ({int(ai_row['labelling_defects'])}).")
            if ai_row["previous_failures"] >= 1:
                reasons.append(f"Previous inspection failures: {int(ai_row['previous_failures'])}.")
            if not reasons:
                reasons.append("No single defect indicator is high in the latest simulated input.")
            for reason in reasons:
                st.write(f"- {reason}")
            st.info("Human action: authorised quality reviewer checks the batch. AI does not release or reject food.")

        st.subheader("Inspection History")
        if live_inspections.empty:
            st.info("No inspections for this batch yet.")
        else:
            st.dataframe(live_inspections, width="stretch", hide_index=True)

        st.subheader("NCR Records")
        if live_ncrs.empty:
            st.info("No NCR records for this batch.")
        else:
            st.dataframe(live_ncrs, width="stretch", hide_index=True)

        st.subheader("NCR Follow-up History")
        if live_followups.empty:
            st.info("No NCR follow-up records for this batch.")
        else:
            st.dataframe(live_followups, width="stretch", hide_index=True)

    st.link_button("Open Full FreshTrace AI App", "/")
    st.stop()


# LOAD DATA
def load_data(table):
    conn = get_connection()
    data = pd.read_sql_query(
        f"SELECT * FROM {table} ORDER BY id DESC", conn
    )
    conn.close()
    return data

# DEMO LOGIN AND USER SAFETY
DEMO_USERS = {
    "quality": {"role": "Quality Officer", "password_hash": "f740687678ecb005d66c98409e4cd1609750460b8a41407eb147ed729c04ab25"},
    "viewer": {"role": "Viewer (read only)", "password_hash": "ea21ccc0cd775b912a9d3c8f40ca8b2b9c367f45fb44e72d187500b26e03174d"},
}

if "logged_in_user" not in st.session_state:
    st.header("FreshTrace AI Login")
    st.info("Demo login only. Do not use a real password. Live QR batch pages remain read-only.")
    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        login_button = st.form_submit_button("Login")
    if login_button:
        user = DEMO_USERS.get(username.strip().lower())
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        if user and password_hash == user["password_hash"]:
            st.session_state["logged_in_user"] = username.strip().lower()
            st.session_state["logged_in_role"] = user["role"]
            st.rerun()
        else:
            st.error("Wrong username or password.")
    st.stop()

st.sidebar.write(f"Logged in: {st.session_state['logged_in_user']}")
st.sidebar.write(f"Role: {st.session_state['logged_in_role']}")
if st.sidebar.button("Logout"):
    del st.session_state["logged_in_user"]
    del st.session_state["logged_in_role"]
    st.rerun()

is_viewer = st.session_state.get("logged_in_role") == "Viewer (read only)"
if is_viewer:
    st.warning("Viewer mode: you can view records and charts, but save and prediction buttons are disabled.")

batches = load_data("batches")
inspections = load_data("inspections")
ncrs = load_data("ncrs")

# DASHBOARD
st.divider()
st.header("📊 Quality Dashboard")

alerts = 0
if not inspections.empty:
    alerts += int(
        (inspections["outcome"] == "Review Required").sum()
    )

open_ncrs = 0
if not ncrs.empty:
    open_ncrs = int(
        (ncrs["status"] != "Closed").sum()
    )

col1, col2, col3, col4 = st.columns(4)
col1.metric("Registered Batches", len(batches))
col2.metric("Inspections", len(inspections))
col3.metric("Quality Alerts", alerts)
col4.metric("Open NCRs", open_ncrs)

chart_col1, chart_col2, chart_col3 = st.columns(3)
with chart_col1:
    st.subheader("Inspection Outcomes")
    if inspections.empty:
        st.info("No inspections yet.")
    else:
        outcome_counts = inspections["outcome"].value_counts().rename_axis("Outcome").reset_index(name="Count")
        st.bar_chart(outcome_counts.set_index("Outcome"))
with chart_col2:
    st.subheader("NCR Status")
    if ncrs.empty:
        st.info("No NCRs yet.")
    else:
        status_counts = ncrs["status"].value_counts().rename_axis("Status").reset_index(name="Count")
        st.bar_chart(status_counts.set_index("Status"))
with chart_col3:
    st.subheader("Defect Categories")
    if ncrs.empty:
        st.info("No defects recorded yet.")
    else:
        defect_counts = ncrs["defect_category"].value_counts().rename_axis("Category").reset_index(name="Count")
        st.bar_chart(defect_counts.set_index("Category"))

# BATCH REGISTRATION
st.divider()
st.header("📦 Register a New Food Batch")

with st.form("batch_form"):
    batch_id = st.text_input("Batch ID", placeholder="FQF-002")

    product = st.selectbox(
        "Product",
        ["Chicken Pasta", "Vegetable Rice",
         "Beef Lasagne", "Chicken Curry"]
    )

    production_date = st.date_input(
        "Production Date", value=date.today()
    )

    shift = st.selectbox(
        "Production Shift",
        ["Morning", "Afternoon", "Night"]
    )

    submitted = st.form_submit_button("Save Batch", disabled=is_viewer)

    if submitted:
        if not batch_id.strip():
            st.error("Enter a Batch ID.")
        else:
            try:
                conn = get_connection()
                conn.execute("""
                    INSERT INTO batches
                    (batch_id, product, production_date, shift)
                    VALUES (?, ?, ?, ?)
                """, (
                    batch_id.strip(), product,
                    str(production_date), shift
                ))
                conn.commit()
                conn.close()
                st.success("Batch saved permanently!")
                st.rerun()

            except sqlite3.IntegrityError:
                st.error("This Batch ID already exists.")

# REFRESH BATCHES
batches = load_data("batches")

st.divider()
st.header("📋 Registered Batch Records")

if not batches.empty:
    st.dataframe(
        batches[["batch_id", "product",
                 "production_date", "shift"]],
        width="stretch",
        hide_index=True
    )
else:
    st.info("Register a batch first.")

# QR CODE GENERATION
st.divider()
st.header("🔳 QR Code Traceability")

if not batches.empty:
    selected_batch = st.selectbox(
        "Select a batch for its QR code",
        batches["batch_id"].tolist()
    )

    batch = batches[
        batches["batch_id"] == selected_batch
    ].iloc[0]

    app_address = st.text_input(
        "App address for QR code",
        value="http://localhost:8501",
        help="For phone scanning on same Wi-Fi, use the Network URL shown in Command Prompt, for example http://192.168.1.10:8501"
    ).strip().rstrip("/")

    qr_information = f"{app_address}/?batch={quote(str(batch['batch_id']))}"
    st.caption(f"QR opens: {qr_information}")

    qr = qrcode.make(qr_information)
    buffer = BytesIO()
    qr.save(buffer, format="PNG")

    st.image(buffer.getvalue(), width=250)

    st.download_button(
        "Download Batch QR Code",
        data=buffer.getvalue(),
        file_name=f"{batch['batch_id']}_QR.png",
        mime="image/png"
    )

# QUALITY INSPECTION
st.divider()
st.header("🔍 Permanent Quality Inspection Records")

if not batches.empty:
    with st.form("inspection_form"):

        inspection_batch = st.selectbox(
            "Inspection Batch",
            batches["batch_id"].tolist()
        )

        inspection_date = st.date_input(
            "Inspection Date", value=date.today()
        )

        appearance = st.selectbox(
            "Appearance", ["Pass", "Fail"]
        )

        packaging = st.selectbox(
            "Packaging", ["Pass", "Fail"]
        )

        labelling = st.selectbox(
            "Labelling", ["Pass", "Fail"]
        )

        notes = st.text_area("Inspection Notes")

        save_inspection = st.form_submit_button(
            "Save Quality Inspection", disabled=is_viewer
        )

        if save_inspection:
            outcome = (
                "Pass"
                if all(x == "Pass" for x in
                       [appearance, packaging, labelling])
                else "Review Required"
            )

            conn = get_connection()
            conn.execute("""
                INSERT INTO inspections (
                    batch_id, inspection_date,
                    appearance, packaging, labelling,
                    outcome, notes
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                inspection_batch, str(inspection_date),
                appearance, packaging, labelling,
                outcome, notes
            ))
            conn.commit()
            conn.close()

            st.success("Inspection saved permanently!")
            st.info(f"Inspection outcome: {outcome}")
            st.rerun()

else:
    st.info("Register a batch before recording inspections.")

# INSPECTION HISTORY
st.divider()
st.header("📑 Quality Inspection History")

inspections = load_data("inspections")

if not inspections.empty:
    st.dataframe(
        inspections,
           width="stretch",    
          hide_index=True
    )
else:
    st.info("No inspection records yet.")




st.divider()
st.header("🚨 Non-Conformance Report (NCR) Management")

if not batches.empty:
    with st.form("ncr_form"):
        ncr_batch = st.selectbox(
            "Select Batch",
            batches["batch_id"].tolist()
        )

        defect_category = st.selectbox(
            "Defect Category",
            ["Packaging", "Labelling", "Appearance", "Other"]
        )

        description = st.text_area("Defect Description")

        severity = st.selectbox(
            "Severity",
            ["Low", "Medium", "High"]
        )

        corrective_action = st.text_area(
            "Proposed Corrective Action"
        )

        save_ncr = st.form_submit_button("Save NCR", disabled=is_viewer)

        if save_ncr:
            if not description.strip():
                st.error("Please enter a defect description.")
            else:
                conn = get_connection()
                next_number = conn.execute(
                    "SELECT COUNT(*) FROM ncrs"
                ).fetchone()[0] + 1

                ncr_reference = f"NCR-{next_number:03d}"

                try:
                    conn.execute("""
                        INSERT INTO ncrs (
                            ncr_reference, batch_id,
                            defect_category, description,
                            severity, corrective_action,
                            status, created_date
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        ncr_reference, ncr_batch,
                        defect_category, description,
                        severity, corrective_action,
                        "Open", str(date.today())
                    ))

                    conn.commit()
                    conn.close()

                    st.success(
                        f"{ncr_reference} saved successfully!"
                    )
                    st.rerun()

                except sqlite3.IntegrityError:
                    conn.close()
                    st.error("NCR reference already exists.")

else:
    st.info("Register a batch before creating an NCR.")

# CREATE NCR FOLLOW-UP TABLE
conn = get_connection()
conn.execute("""
    CREATE TABLE IF NOT EXISTS ncr_followups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ncr_reference TEXT NOT NULL,
        previous_status TEXT NOT NULL,
        new_status TEXT NOT NULL,
        followup_notes TEXT NOT NULL,
        update_date TEXT NOT NULL
    )
""")
conn.commit()
conn.close()

# NCR FOLLOW-UP MANAGEMENT
st.divider()
st.header("🔄 NCR Follow-up Management")

ncrs = load_data("ncrs")

if not ncrs.empty:

    selected_ncr = st.selectbox(
        "Select NCR",
        ncrs["ncr_reference"].tolist(),
        key="followup_ncr"
    )

    current_ncr = ncrs[
        ncrs["ncr_reference"] == selected_ncr
    ].iloc[0]

    new_status = st.selectbox(
        "Update NCR Status",
        ["Open", "Under Review", "Closed"],
        index=["Open", "Under Review", "Closed"].index(
            current_ncr["status"]
        ),
        key="followup_status"
    )

    followup_notes = st.text_area(
        "Follow-up Notes",
        placeholder="Enter investigation progress or action taken...",
        key="followup_notes"
    )

    if st.button("💾 Save NCR Follow-up", key="save_followup", disabled=is_viewer):

        if not followup_notes.strip():
            st.error("Please enter follow-up notes.")

        else:
            conn = get_connection()

            conn.execute("""
                INSERT INTO ncr_followups (
                    ncr_reference,
                    previous_status,
                    new_status,
                    followup_notes,
                    update_date
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                selected_ncr,
                current_ncr["status"],
                new_status,
                followup_notes,
                str(date.today())
            ))

            conn.execute("""
                UPDATE ncrs
                SET status = ?
                WHERE ncr_reference = ?
            """, (new_status, selected_ncr))

            conn.commit()
            conn.close()

            st.success("NCR follow-up saved successfully!")
            st.rerun()

else:
    st.info("Create an NCR before adding follow-up records.")

# NCR FOLLOW-UP HISTORY
st.divider()
st.header("📖 NCR Follow-up History")

conn = get_connection()
followups = pd.read_sql_query(
    "SELECT * FROM ncr_followups ORDER BY id DESC",
    conn
)
conn.close()

if not followups.empty:
    st.dataframe(
        followups,
        width="stretch",
        hide_index=True
    )
else:
    st.info("No follow-up records yet.")


# AI-POWERED QUALITY PREDICTION
st.divider()
st.header("🤖 AI-Powered Quality Prediction")

st.write(
    "Enter simulated quality indicators to estimate the likelihood "
    "of a potential quality non-conformance."
)

import joblib

try:
    model = joblib.load("freshtrace_model.pkl")

    with st.form("ai_prediction_form"):

        appearance_defects = st.number_input(
            "Appearance defect indicators",
            min_value=0, max_value=4, value=1
        )

        packaging_defects = st.number_input(
            "Packaging defect indicators",
            min_value=0, max_value=4, value=1
        )

        labelling_defects = st.number_input(
            "Labelling defect indicators",
            min_value=0, max_value=4, value=1
        )

        previous_failures = st.number_input(
            "Previous inspection failures",
            min_value=0, max_value=3, value=1
        )

        production_shift = st.selectbox(
            "Production Shift",
            ["Morning", "Afternoon", "Night"]
        )

        predict_button = st.form_submit_button(
            "🔍 Predict Potential Quality Risk", disabled=is_viewer
        )

    if predict_button:

        prediction_data = pd.DataFrame([{
            "appearance_defects": appearance_defects,
            "packaging_defects": packaging_defects,
            "labelling_defects": labelling_defects,
            "previous_failures": previous_failures,
            "shift_Afternoon": int(
                production_shift == "Afternoon"
            ),
            "shift_Morning": int(
                production_shift == "Morning"
            ),
            "shift_Night": int(
                production_shift == "Night"
            )
        }])

        prediction_data = prediction_data[
            model.feature_names_in_
        ]

        prediction = model.predict(prediction_data)[0]
        probabilities = model.predict_proba(prediction_data)[0]

        positive_index = list(model.classes_).index(1)
        risk_probability = probabilities[positive_index] * 100

        # SAVE AI PREDICTION HISTORY
        conn = get_connection()

        conn.execute("""
            CREATE TABLE IF NOT EXISTS ai_predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                appearance_defects INTEGER,
                packaging_defects INTEGER,
                labelling_defects INTEGER,
                previous_failures INTEGER,
                production_shift TEXT,
                prediction INTEGER,
                risk_probability REAL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            INSERT INTO ai_predictions (
                appearance_defects,
                packaging_defects,
                labelling_defects,
                previous_failures,
                production_shift,
                prediction,
                risk_probability
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            appearance_defects,
            packaging_defects,
            labelling_defects,
            previous_failures,
            production_shift,
            int(prediction),
            float(risk_probability)
        ))

        conn.commit()
        conn.close()
        st.subheader("Prediction Result")

        st.metric(
            "Estimated potential non-conformance probability",
            f"{risk_probability:.1f}%"
        )

        risk_level = "High" if risk_probability >= 70 else "Medium" if risk_probability >= 40 else "Low"
        st.metric("AI Risk Level", risk_level)
        st.subheader("Why AI Gave This Result")
        reasons = []
        if packaging_defects >= 3:
            reasons.append(f"Packaging defect indicators are high ({packaging_defects}). Check packaging seal process first.")
        elif packaging_defects >= 1:
            reasons.append(f"Packaging defect indicators are present ({packaging_defects}).")
        if appearance_defects >= 3:
            reasons.append(f"Appearance defect indicators are high ({appearance_defects}).")
        elif appearance_defects >= 1:
            reasons.append(f"Appearance defect indicators are present ({appearance_defects}).")
        if labelling_defects >= 3:
            reasons.append(f"Labelling defect indicators are high ({labelling_defects}).")
        elif labelling_defects >= 1:
            reasons.append(f"Labelling defect indicators are present ({labelling_defects}).")
        if previous_failures >= 1:
            reasons.append(f"Previous inspection failures increase risk ({previous_failures}).")
        reasons.append(f"Production shift entered: {production_shift}.")
        for reason in reasons:
            st.write(f"- {reason}")
        if risk_level == "High":
            st.warning("Human action: hold for authorised quality review, inspect packaging/labelling/appearance, and create or update NCR if defect is confirmed.")
        elif risk_level == "Medium":
            st.info("Human action: quality reviewer checks the batch and records inspection result before any decision.")
        else:
            st.success("Human action: continue normal quality checks. AI low risk is not a food safety approval.")

        if prediction == 1:
            st.warning(
                "Potential quality non-conformance pattern identified. "
                "Refer the record to an authorised quality reviewer."
            )
        else:
            st.success(
                "The model did not identify a potential "
                "non-conformance pattern in this simulated scenario. "
                "Normal quality checks must continue."
            )

        st.caption(
            "This is an experimental prediction using synthetic training "
            "data. It is not a food safety assessment or batch release decision."
        )

except FileNotFoundError:
    st.error(
        "Trained model file not found. Please train the model first."
    )
# AI ANALYTICS DASHBOARD
st.divider()
st.header("📊 AI Analytics Dashboard")

conn = get_connection()

analytics = pd.read_sql_query(
    "SELECT * FROM ai_predictions",
    conn
)

conn.close()

if not analytics.empty:
    total_predictions = len(analytics)
    average_risk = analytics["risk_probability"].mean()
    high_risk_count = (
        analytics["risk_probability"] >= 70
    ).sum()

    col1, col2, col3 = st.columns(3)

    col1.metric("Total AI Predictions", total_predictions)
    col2.metric("Average Predicted Risk", f"{average_risk:.1f}%")
    col3.metric("High-Risk Predictions", int(high_risk_count))

    st.subheader("Prediction Risk History")

    chart_data = analytics[["id", "risk_probability"]].copy()
    chart_data = chart_data.rename(
        columns={"id": "Prediction Number",
                 "risk_probability": "Risk Probability (%)"}
    )

    st.line_chart(
        chart_data.set_index("Prediction Number")
    )

    ai_col1, ai_col2 = st.columns(2)
    with ai_col1:
        st.subheader("AI Risk Levels")
        def risk_level_name(value):
            return "High" if value >= 70 else "Medium" if value >= 40 else "Low"
        analytics["risk_level"] = analytics["risk_probability"].apply(risk_level_name)
        risk_counts = analytics["risk_level"].value_counts().reindex(["Low", "Medium", "High"]).fillna(0).rename_axis("Risk Level").reset_index(name="Count")
        st.bar_chart(risk_counts.set_index("Risk Level"))
    with ai_col2:
        st.subheader("Total Defect Indicators")
        defect_totals = pd.DataFrame({
            "Defect Type": ["Appearance", "Packaging", "Labelling", "Previous Failures"],
            "Total": [analytics["appearance_defects"].sum(), analytics["packaging_defects"].sum(), analytics["labelling_defects"].sum(), analytics["previous_failures"].sum()]
        })
        st.bar_chart(defect_totals.set_index("Defect Type"))
else:
    st.info("Generate an AI prediction to view analytics.")

# AI PREDICTION HISTORY
st.divider()
st.header("📚 AI Prediction History")

conn = get_connection()

history = pd.read_sql_query(
    "SELECT * FROM ai_predictions ORDER BY id DESC",
    conn
)

conn.close()

if not history.empty:
    st.dataframe(history, width="stretch") 

else:
    st.info("No AI predictions have been saved yet.")

# MODEL COMPARISON
st.divider()
st.header("AI Model Comparison")
try:
    comparison = pd.read_csv("model_comparison_results.csv")
    st.dataframe(comparison, width="stretch", hide_index=True)
    st.caption("Synthetic data only: 800 training records and 200 held-out test records. These results reproduce simulated patterns and are not real factory accuracy or a food safety decision.")
except FileNotFoundError:
    st.info("Run compare_models.py to create model_comparison_results.csv.")

# RESEARCH DATA EXPORT
st.divider()
st.header("📥 Research Data Export")

conn = get_connection()

batches_export = pd.read_sql_query("SELECT * FROM batches", conn)
inspections_export = pd.read_sql_query("SELECT * FROM inspections", conn)
ncr_export = pd.read_sql_query("SELECT * FROM ncrs", conn)
predictions_export = pd.read_sql_query("SELECT * FROM ai_predictions", conn)

conn.close()

from io import BytesIO

excel_buffer = BytesIO()

with pd.ExcelWriter(excel_buffer, engine="openpyxl") as writer:
    batches_export.to_excel(writer, sheet_name="Batches", index=False)
    inspections_export.to_excel(writer, sheet_name="Inspections", index=False)
    ncr_export.to_excel(writer, sheet_name="NCRs", index=False)
    predictions_export.to_excel(writer, sheet_name="AI Predictions", index=False)

st.download_button(
    label="📊 Download Research Data (Excel)",
    data=excel_buffer.getvalue(),
    file_name="FreshTrace_AI_Research_Data.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)

# FOOTER
st.divider()
st.caption(
    "FreshTrace AI | Academic prototype using synthetic demonstration data. "
    "All quality and food safety decisions require authorised human review."
)






