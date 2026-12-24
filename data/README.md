# Data

`seeds/ed_cases.csv` comes from [Synthea](https://github.com/synthetichealth/synthea) (Apache 2.0):

```bash
java -jar synthea-with-dependencies.jar -s 2026 -cs 2026 -r 20260930 -e 20260930 -p 12000 \
  --exporter.csv.export=true --exporter.csv.included_files=patients.csv,encounters.csv \
  --exporter.fhir.export=false --exporter.hospital.fhir.export=false \
  --exporter.practitioner.fhir.export=false Massachusetts
python -m src.edflow.extract output/csv
```

Jar used: `master-branch-latest`, downloaded 23 December 2026, SHA-256
`02c8d449dc1c0880ce9982f483952b50b544413d3dc0352da50dc1821839ec31`.

`seeds/reason_map.csv` holds this project's own assumptions: the complaint group, chance of each
CTAS level and base chance of admission for each Synthea reason. They are not clinical data.
