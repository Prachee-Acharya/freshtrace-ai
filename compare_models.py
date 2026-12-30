import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix

# Load synthetic dataset
data = pd.read_csv("freshtrace_ai_dataset.csv")
X = data.drop(columns=["potential_non_conformance"])
y = data["potential_non_conformance"]

# Same split for every model: 800 train, 200 test
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=200, random_state=42, stratify=y
)

models = {
    "Decision Tree": DecisionTreeClassifier(random_state=42),
    "Random Forest": RandomForestClassifier(n_estimators=200, random_state=42),
}

results = []

for name, model in models.items():
    model.fit(X_train, y_train)
    predictions = model.predict(X_test)
    results.append({
        "Model": name,
        "Accuracy": accuracy_score(y_test, predictions),
        "Precision": precision_score(y_test, predictions, zero_division=0),
        "Recall": recall_score(y_test, predictions, zero_division=0),
        "F1-score": f1_score(y_test, predictions, zero_division=0),
        "Confusion Matrix": str(confusion_matrix(y_test, predictions).tolist()),
    })

# Simple rule-based baseline: alert if total defect indicators are 7 or more
rule_score = (
    X_test["appearance_defects"]
    + X_test["packaging_defects"]
    + X_test["labelling_defects"]
    + X_test["previous_failures"]
)
rule_predictions = (rule_score >= 7).astype(int)
results.append({
    "Model": "Rule-based alert (total >= 7)",
    "Accuracy": accuracy_score(y_test, rule_predictions),
    "Precision": precision_score(y_test, rule_predictions, zero_division=0),
    "Recall": recall_score(y_test, rule_predictions, zero_division=0),
    "F1-score": f1_score(y_test, rule_predictions, zero_division=0),
    "Confusion Matrix": str(confusion_matrix(y_test, rule_predictions).tolist()),
})

results_df = pd.DataFrame(results)
for column in ["Accuracy", "Precision", "Recall", "F1-score"]:
    results_df[column] = (results_df[column] * 100).round(1)

print("FreshTrace AI Model Comparison")
print("Synthetic data only: 800 training records, 200 held-out test records")
print(results_df.to_string(index=False))
print("\nImportant: These results show reproduction of simulated patterns only.")
print("They are not real factory accuracy and not a food safety decision.")

results_df.to_csv("model_comparison_results.csv", index=False)
print("\nSaved: model_comparison_results.csv")
