# Runnable paired study kit

Generate an absent operator-only directory outside the checkout. Run these commands from the repository root with the release Python environment active:

```text
python -m scripts.pov_study generate /local/gothi-study --participants 8 --seed 42
python -m scripts.pov_study analyze /local/gothi-study/results.csv
```

`assignments.csv` contains counterbalanced task periods and anonymous IDs. `results.csv` is the timing and result capture sheet with all outcome cells blank. The participant packet directory holds raw inputs, scope metadata and an empty RTL spreadsheet worksheet for each exercise. The facilitator directory has the supplementary correction files, frozen gold JSON and final corrected datasets. Distribute the assigned exercise only, and disclose only its two supplementary source rows after issue detection. Keep the gold and corrected datasets with the facilitator. Reuse the generated schedule and blank template when extending the sample.

- [Arabic participant instructions](PARTICIPANT_AR.md)
- [Facilitator instructions and rubric](FACILITATOR.md)
- [Capture format](CAPTURE_SCHEMA.md)
