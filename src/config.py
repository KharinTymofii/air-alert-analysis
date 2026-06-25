from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
EXTERNAL_DATA_DIR = PROJECT_ROOT / "data" / "external"

VOLUNTEER_ALERTS_PATH = RAW_DATA_DIR / "volunteer_data_en.csv"
OFFICIAL_ALERTS_PATH = RAW_DATA_DIR / "official_data_en.csv"
REGION_DENOMINATORS_PATH = EXTERNAL_DATA_DIR / "region_denominators.csv"
EDUCATION_DENOMINATORS_PATH = EXTERNAL_DATA_DIR / "education_oblast_denominators.csv"

LOCAL_TIMEZONE = "Europe/Kyiv"
