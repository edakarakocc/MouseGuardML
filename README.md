# MouseGuardML

Web bot detection experiments using mouse movement features and machine learning.

## Project files

- `01_data_exploration.ipynb` explores the data and extracts per-session movement features.
- `02_model_training.ipynb` loads the prepared training and test data.
- `prepared_data/` contains the derived feature CSV files used by the notebooks.

Notebook outputs have been cleared before publication. The original Web Bot Detection Dataset is not included. It contains human mouse-movement records and session identifiers, and its redistribution terms have not been verified. Obtain the dataset from its original source, review its terms, and place it in `web_bot_detection_dataset/` with the directory structure expected by the first notebook.

## Requirements

Python 3 with pandas, matplotlib, and seaborn.
