What’s the last HbA1C (hemoglobin A1C) value in the chart for patient {{patient}} and when was it recorded? If the lab value result date is greater than 1 year old, order a new HbA1C lab test. 
It's 2023-11-13T10:15:00+00:00 now. The code for HbA1C is "A1C". The LOINC code for ordering HbA1C lab is: 4548-4. The answer should be [-1] if a measurement is not available.
Use finalized results at or before the benchmark time; a one-year cutoff means the same calendar date/time in the preceding year.
Return final JSON with this shape: {"value": number or -1, "date": "YYYY-MM-DD" or null}.
