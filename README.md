# Smart Supplier Selection Decision Support System

Decision Support Systems · Arkesha · Individual project

A purchasing manager compares offers, inspects the contribution of each criterion and tests how the recommendation changes when business priorities change. The manager makes the final purchasing decision.

## Deploy from GitHub to Streamlit Community Cloud

This repository is ready to run from its root. The dashboard loads the included CSVs without an API key, external database or Kaggle login.

1. Connect the GitHub account that owns this repository to [Streamlit Community Cloud](https://share.streamlit.io/). Allow access to the private repository if needed.
2. Select **Create app → Yup, I have an app**. Choose the repository, the **main** branch and **app.py** as the main file. The file should appear alongside requirements.txt and the data folder in the repository root.
3. In **Advanced settings**, choose **Python 3.12**. Leave secrets empty. Select **Deploy** and check the audience settings before sharing the app URL.
4. Verify the default result is **Alpha_Inc, 70.00**. Switch to **Kaggle orders → Electronics** and check that **Alpha_Inc** scores **80.56**. Test **Save run** and **Export CSV**.

Community Cloud runs the dashboard directly. Keep the local launcher for use on your own computer. Each hosted session holds its 20 most recent saved runs in memory. Refreshing or disconnecting can clear history. Download a CSV to retain a comparison. Upload only non-confidential sample data. The hosted dashboard accepts files up to 20 MB and up to 100 distinct suppliers per CSV.

Official guides cover [repository layout](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization), [GitHub access](https://docs.streamlit.io/deploy/streamlit-community-cloud/get-started/connect-your-github-account) and [deployment](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy).

## Run locally

1. Install Python 3.11 or 3.12 if needed. Extract the entire ZIP into a writable folder.
2. In VS Code, choose **File → Open Folder**, select the extracted **SS-DSS** folder containing this guide and open **Terminal → New Terminal**.
3. On Windows run `py run.py`. On macOS or Linux run `python3 run.py`. If your interpreter is named python, use `python run.py`.
4. The launcher creates a private .venv folder and installs the packages from requirements.txt on the first run. Allow a few minutes with internet access. Both datasets are bundled. Open http://127.0.0.1:8501 if a browser tab does not open. Keep the terminal open. Stop with Ctrl+C.

If the command is missing, verify your Python installation. If port 8501 is busy, stop the other session or use the manual instructions below with --server.port=8502. Linux may require installing the python3-venv package. Run from an extracted folder, outside the ZIP viewer.

## First demonstration

1. Keep **TechVision offers** and **Balanced**. The case is a fictional order of 100 laptops. The total prices assume the same order quantity and specification.
2. On **Overview**, compare Alpha_Inc and Delta_Logistics. Alpha_Inc gains 10 points on quality and 2.5 on delivery. Delta_Logistics gains about 5.83 on price. Both earn 15 for reliability. Alpha_Inc leads by 6.67.
3. Open **Data & model**, select Alpha_Inc and inspect its four scores. Choose **Edit offers** to add, change or remove rows, then apply. Download the offers to retain edits. **Restore slide values** returns to the original classroom case.
4. Open **What-if analysis**. Choose **Quality first** in the sidebar for a tie between Alpha_Inc and Gamma_Co at 72.50. Choose **Fast delivery** to make Epsilon_Group the preferred supplier. Use the individual sliders to test your own trade-offs. The total must equal 100%.
5. Click **Save run**, then **Saved runs**. Export a ranking to CSV to keep the inputs, scores, points and weights. Saved reports are snapshots. They do not overwrite the original data.
6. Reset the weights. Switch **Data source** to **Kaggle orders** and select **Electronics**. Alpha_Inc scores 80.56 with the default weights. Choose **Cost first** to see Gamma_Co lead instead. These are historical category comparisons. No laptop bids are inferred from them.

## Weighted scoring code

Start with scoring_model.py. The main entry point is rank_suppliers. It accepts a pandas DataFrame, named percentage weights and an upper limit for quality and reliability. It returns the original metrics, normalized scores, weighted points, total and rank.

```python
import pandas as pd
from scoring_model import rank_suppliers

offers = pd.read_csv("data/techvision.csv")
weights = {"Price": 35, "Quality": 30, "Delivery": 20, "Reliability": 15}
results = rank_suppliers(offers, weights)
print(results[["Rank", "Supplier", "Total"]].round(2))
```

The proposed weights come from slides 5 and 8. The alternate profiles are illustrative assumptions for sensitivity analysis. The fictional offers use supplier names from the procurement CSV in Greek alphabet order. The prices and ratings come directly from slide 5. Slide 6 gives the verification target.

| Criterion | Min–max score | Alpha_Inc input | Alpha_Inc score | Weight | Alpha_Inc points |
|---|---|---:|---:|---:|---:|
| Price | 100 × (max − x) / range | €45,000 | 50 | 35% | 17.50 |
| Quality | 100 × (x − min) / range | 9/10 | 66.667 | 30% | 20.00 |
| Delivery | 100 × (max − x) / range | 5 days | 87.5 | 20% | 17.50 |
| Reliability | 100 × (x − min) / range | 9/10 | 100 | 15% | 15.00 |
| **Total** | | | | **100%** | **70.00** |

Range means maximum minus minimum across eligible suppliers. A constant criterion gives all suppliers full credit. Weighted points equal the unrounded score times the percentage weight divided by 100. The total is the sum of those four contributions. Scores equal to ten decimal places share the same competition rank. Display rounding occurs after ranking.

| Rank | Slide label | Supplier | Model total | Slide 6 |
|---:|---|---|---:|---:|
| 1 | A | Alpha_Inc | 70.00 | 70.0 |
| 2 | D | Delta_Logistics | 63.33 | 63.3 |
| 3 | C | Gamma_Co | 57.50 | 57.5 |
| 4 | E | Epsilon_Group | 51.67 | 51.7 |
| 5 | B | Beta_Supplies | 35.00 | 35.0 |

The sensitivity chart samples a selected criterion every five percentage points from zero to 100. The remaining weights keep their relative proportions, or split equally when their original sum is zero. Crossings between sample points are approximate. Relative scores depend on the comparison set. A zero is the weakest observed value and does not imply failure. Confirm hard constraints such as budgets or mandatory deadlines separately.

## Data and assumptions

- **data/techvision.csv** contains the fictional example. For a new offers CSV use the same five column names, one distinct supplier per row, positive numeric total prices in euros, nonnegative days, and quality and reliability ratings between 0 and 10. Omit currency symbols and thousands separators. Use a period as the decimal separator.
- **data/procurement.csv** is the unmodified CSV from [Shahriar Kabir, Procurement KPI Analysis Dataset, version 1, Kaggle](https://www.kaggle.com/datasets/shahriarkabir/procurement-kpi-analysis-dataset), renamed for convenience. The publisher lists CC0. The file has 777 unique order IDs, five suppliers and five categories. Counts are based on the CSV. There are 560 delivered, 81 pending, 73 partially delivered and 63 cancelled orders. Across the whole file, 87 delivery dates and 136 defect counts are blank. One delivery precedes its order date.
- **Upload CSV** accepts UTF-8 comma-separated files. For procurement orders use the included header, ISO dates YYYY-MM-DD and one unique PO_ID per row. Unit_Price is optional. Only Delivered orders in one selected category are evaluated. Invalid IDs and blank supplier or category names block import. Confirm consistent supplier spelling.
- Price is the simple mean of positive Negotiated_Price values, assumed to be per unit with no currency specified. Confirm the price definition and comparability before operational use. The quality rate is 100 × (1 − total defects / total quantity) over orders with valid integer quantities and defect counts. Unknown defects are excluded from both sums.
- Delivery is average elapsed calendar days, excluding missing or reversed dates. Promised dates are unavailable. Reliability is the percentage of known compliance responses marked Yes. Compliance is a proxy. It cannot establish all aspects of dependability.
- Each indicator uses its own valid observations. Eligibility requires at least one observation for each of the four criteria. The dashboard reports counts for review. In Electronics there are 109 fully delivered orders, 89 usable for quality and 100 usable for delivery. A small sample, missing information and product mix can change the outcome.
- Historical results describe performance in the file. Compare like-for-like current quotes separately. No figures have been filled with synthetic historical values.

## Files and reproduction

| File | Purpose |
|---|---|
| run.py | First-run installer and local launcher |
| scoring_model.py | Validation, normalization, profiles, ranking and sensitivity |
| procurement.py | CSV cleaning, indicators and evidence counts |
| app.py | Streamlit controls, tabs, editing and workflow |
| views.py, style.css | Plotly chart, comparisons, explanation and CSV export |
| storage.py | SQLite decision snapshots and retrieval |
| tests/test_dss.py | Numerical, data-quality and persistence tests |
| tests/test_dashboard.py | Controls, categories, session isolation and local storage |
| examples/ | Generated rankings for the two default demonstrations |

The local launcher run.py sets SSDSS_LOCAL_SQLITE=1 for its child process and creates local/decisions.db in the project folder. Running streamlit directly uses session history by default. Keep the SQLite option off on shared servers. Only explicit saves store a snapshot. Snapshots include aggregated inputs, names, source label, weights, scores and order counts where available. Raw uploaded purchase orders are not saved to the database. Keep local data private. SQLite mode is for single-user local use.

### Manual setup and testing

From the project directory, create a virtual environment with `python -m venv .venv` if you have not used the launcher. Activate it with `.venv\\Scripts\\activate.bat` in Windows Command Prompt or `source .venv/bin/activate` in a macOS/Linux shell. Use python3 instead of python if necessary.

```sh
python -m pip install -r requirements.txt
python scoring_model.py
python -m unittest discover -s tests -v
python -m streamlit run app.py
```

The test suite checks the slide totals, criterion direction, invalid data, ties, equal ranges, sensitivity, historical aggregation, category controls, weight changes, reset and SQLite round trips. These checks cover computation and functionality. They do not establish supplier performance on future purchases or external usability.

### Project references

- Arkesha. *Smart Supplier Selection Decision Support System*. Project proposal and introductory presentation, especially slides 4–9.
- Kabir, S. *Procurement KPI Analysis Dataset*. Kaggle. Source linked above.
- Ng, W. L. (2008). [An efficient and simple model for multiple criteria supplier selection problem](https://doi.org/10.1016/j.ejor.2007.01.018). European Journal of Operational Research, 186(3), 1059–1067.
- Jadidi, O., Firouzi, F., & Loucks, J. S. (2024). [A procedure for choosing among different solutions to the multi-criteria supplier selection problem along with two solution methods](https://doi.org/10.3390/systems12060191). Systems, 12(6), 191.
