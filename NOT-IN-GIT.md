# Files not in this repository

Some files of the working folder are not published here.

**Household survey microdata.** `microsim/households.csv` and `microsim/persons.csv` hold record-level data from national household surveys (UNPS, EHCVM and others). Their licences do not allow redistribution. Without these files the microsimulation draws synthetic households from the poverty rate and Gini of the dataset, and its results are illustrative. To use a survey, request it from the statistics office or the World Bank Microdata Library and build the two files as described in `microsim/README.md` (where present).

**Raw GTAP data.** The GTAP-SAM of all regions (`gsam.*`, `GSAM.csv`) is licensed by GTAP and is not included. The country SAMs and datasets derived from it are included, so the apps run. Rebuilding the SAMs needs your own GTAP 11b licence.

**Generated output.** Model work folders, results, backups, GAMS listings (`.lst`), save files (`.g00`), logs, `defaults.gdx` and the GAMS reference results used by the validation tests are recreated when you calibrate and run the model.
