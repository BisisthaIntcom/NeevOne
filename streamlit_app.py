"""Online demo. Streamlit Community Cloud runs this file. It shows the sample company only and takes no uploads of company data."""
import os
import runpy
from pathlib import Path

os.environ["NEEVONE_DEMO"] = "1"
runpy.run_path(str(Path(__file__).with_name("app.py")), run_name="__main__")
