# FreshTrace AI

Author: Prachee Acharya

FreshTrace AI is a personal prototype for small ready-to-eat food manufacturers. It combines live QR batch traceability, digital quality inspections, NCR follow-up, dashboard charts, explainable AI quality-risk prediction, model comparison, Excel export and role-based demo login.

## Important limits
- Personal prototype research using synthetic data only.
- Not peer-reviewed and not real factory validation.
- AI output is decision support for authorised human review only.
- AI does not release or reject food and is not a food safety decision.
- Demo login is for demonstration only. Production use needs secure authentication, HTTPS, audit logs and backups.

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Model comparison
```bash
python compare_models.py
```
Synthetic split: 800 training records, 200 held-out test records.
Decision Tree accuracy 94.0%, Random Forest 94.5%, rule-based alert 88.5% with 100.0% recall.
