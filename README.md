# Mango disease detection desktop UI

Image, folder, video and camera inference UI for mango disease detection.
This repository publishes source code only, without research data, model
weights, or copyright-registration materials.

## Setup

Install Python and the Python dependencies:

```powershell
python -m pip install -r requirements.txt
python mango_ui/main.py
```

Provide your own compatible YOLO `.pt` weights through the application's
custom-weight selector. The predefined model paths refer to local training
outputs and are not included here. Model class order must match the app's
five configured categories.
