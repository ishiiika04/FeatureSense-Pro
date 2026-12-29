# FeatureSense project guide

## Project in simple words
FeatureSense analyses user activity data to understand which product features are used, how often they are used, and how feature usage relates to engagement and retention.

It does not build a shopping app or track real people. It analyses a provided dataset. The included sample data is synthetic.

## Main workflow
1. Read activity data from the included sample CSV or a user-uploaded CSV.
2. Validate required columns and clean invalid rows.
3. Calculate feature adoption and usage metrics.
4. Compare engagement patterns between features.
5. If a consistent `retained_30d` label is provided, compare retention labels by feature.
6. Display the analysis in charts, KPI cards and tables.
7. Export cleaned filtered data and feature summaries.

## Technology used
- Python: main application and data logic
- Pandas: loading, cleaning, grouping and aggregations
- NumPy: numerical operations and missing-value handling
- Streamlit: interactive web interface
- Plotly: interactive charts
- MySQL: schema example provided, but not connected in the default prototype
- Power BI: optional next step if the project scope is expanded; this version's interactive dashboard is inside Streamlit

## Honest limitations
- Sample data is synthetic.
- Feature usage is not proof that a feature is valuable.
- Correlation/association does not prove causation.
- The optional retention column must be prepared using a consistent definition.
- This version does not automatically recommend removing features and does not use machine learning.

## Viva explanation
“FeatureSense is a product analytics system. It takes user activity records, cleans the data, calculates feature-wise adoption and usage, and compares these patterns with engagement and optional retention information. It presents the results in an interactive dashboard so a product team can identify features that may need further investigation.”

## Next enhancements
- Connect a MySQL database and read/write data through a configured connection
- Define a cohort-based retention metric using first-seen dates and return activity
- Add downloadable PDF report
- Add an insight rules panel with clear evidence for each observation
- Add user authentication only if the project requirements need it

---
## Upgrade notes (FeatureSense Pro)
- New: login / registration with roles, 9-page navigation, dark SaaS theme, interactive Plotly charts.
- New: Data Centre (upload, validation, switch/reset), global filters, Compare Features, Insights Centre,
  first-seen cohort retention, Excel and PDF reports.
- Viva line: "Every KPI, chart and insight is computed from the currently selected dataset and filters; insights are
  rule-based and describe what the data shows rather than inventing reasons."
- Ideas for later: MySQL connection, signup-date cohorts, saving uploaded datasets per user, AI-written explanations.
