# Power BI status

**Not built.** Power BI Desktop is not installed on the development computer. The Streamlit viewer and offline HTML report cover the same pages.

To build it, import `rows.csv` from an export, set the `day` column to Date, and add these measures. They follow the SQL definitions but have **not been run**.

```dax
CTR  = DIVIDE(SUM('rows'[clicks]), SUM('rows'[impressions]))
CVR  = DIVIDE(SUM('rows'[conversions]), SUM('rows'[clicks]))
CPC  = DIVIDE(SUM('rows'[spend_inr]), SUM('rows'[clicks]))
CPA  = DIVIDE(SUM('rows'[spend_inr]), SUM('rows'[conversions]))
ROAS = DIVIDE(SUM('rows'[revenue_inr]), SUM('rows'[spend_inr]))
```

Then compare the totals with `summary.csv` before trusting the pages.
