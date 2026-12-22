"""Retail sales analysis. Put superstore.csv (or .xlsx) here, then: python retail_analysis.py"""
import glob, sqlite3
import pandas as pd

files = glob.glob("*.csv") + glob.glob("*.xls*")
assert files, "Put the Superstore data file in this folder first."
f = files[0]
df = pd.read_csv(f, encoding="latin-1") if f.endswith(".csv") else pd.read_excel(f)
df.columns = [c.strip().lower().replace(" ", "_").replace("-", "_") for c in df.columns]

# Clean: drop rows that are not real order lines, and fix dates
before = len(df)
df = df.dropna(subset=["order_id", "sales", "profit"]).drop_duplicates()
df["order_date"] = pd.to_datetime(df["order_date"], format="mixed")
print(f"Removed {before - len(df)} rows; {len(df)} order lines remain")

con = sqlite3.connect(":memory:")
df.assign(order_date=df["order_date"].dt.strftime("%Y-%m-%d")).to_sql("orders", con, index=False)

queries = {
    "Year-over-year growth (CTE + window function)": """
        WITH y AS (SELECT substr(order_date,1,4) AS year, SUM(sales) AS revenue,
                          SUM(profit) AS profit FROM orders GROUP BY year)
        SELECT year, ROUND(revenue) AS revenue, ROUND(100*profit/revenue,1) AS margin_pct,
               ROUND(100*(revenue/LAG(revenue) OVER (ORDER BY year)-1),1) AS yoy_pct FROM y""",
    "Margin by discount level": """
        SELECT CASE WHEN discount=0 THEN '0%' WHEN discount<=0.2 THEN 'up to 20%'
                    WHEN discount<=0.4 THEN '21-40%' ELSE 'above 40%' END AS discount_band,
               ROUND(SUM(sales)) AS revenue, ROUND(100*SUM(profit)/SUM(sales),1) AS margin_pct
        FROM orders GROUP BY discount_band""",
    "Margin by category and sub-category (join)": """
        WITH c AS (SELECT category, SUM(profit)/SUM(sales) AS m FROM orders GROUP BY category)
        SELECT o.category, o.sub_category, ROUND(SUM(o.profit)) AS profit,
               ROUND(100*c.m,1) AS category_margin_pct
        FROM orders o JOIN c ON o.category=c.category
        GROUP BY o.category, o.sub_category ORDER BY profit""",
}
for title, q in queries.items():
    print(f"\n{title}\n{pd.read_sql(q, con).to_string(index=False)}")
