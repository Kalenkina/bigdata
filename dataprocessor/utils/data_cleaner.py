"""
████████████████████████████████████████████████████████████████████████
  СТУДЕНТКЕ АРНАЛҒАН ТАПСЫРМА — осы файлдың барлық TODO бөлімдерін толтыр
████████████████████████████████████████████████████████████████████████

Бұл модуль ТЗ 2.2 талаптарын іске асырады:
  ✅  get_shape()        — жол/баған саны
  ✅  get_null_info()    — бос мәндер статистикасы
  ✅  get_numeric_stats()— min / max / mean
  ✅  get_top_values()   — ең жиі кездесетін мәндер
  ➕  clean_data()       — деректерді тазалау (Қосымша)

Барлық функция pandas DataFrame қабылдайды және dict қайтарады.
"""

import pandas as pd
from typing import Any
import val

def load_data(file_path):
    if file_path.endswith('.csv'):
        return pd.read_csv(file_path)
    elif file_path.endswith('.xlsx'):
        return pd.read_excel(file_path)
    elif file_path.endswith('.txt'):
        return pd.read_csv(file_path, sep='\t')
    elif file_path.endwith('.json'):
        return pd.read_json(file_path)
    else:
        raise ValueError("Unsupported file type")


def get_shape(df: pd.DataFrame) -> dict:
    return {
        "rows": df.shape[0],
        "columns": df.shape[1]
    }


def get_null_info(df: pd.DataFrame) -> dict:
    null_series = df.isnull().sum()
    null_dict = {k: int(v) for k, v in null_series.to_dict().items()}

    total_nulls = int(null_series.sum())

    row_count = len(df)
    null_percent = ((null_series / row_count) * 100).round(2).to_dict()

    return {
        "null_counts": null_dict,
        "total_nulls": total_nulls,
        "null_percent": null_percent
    }


def get_numeric_stats(df: pd.DataFrame) -> dict:
    numeric_df = df.select_dtypes(include='number')

    stats = {}

    for col in numeric_df.columns:
        stats[col] = {
            "min": float(round(numeric_df[col].min(), 2)),
            "max": float(round(numeric_df[col].max(), 2)),
            "mean": float(round(numeric_df[col].mean(), 2)),
        }

    return {
        "stats": stats,
        "numeric_columns": list(numeric_df.columns)
    }


def get_top_values(df: pd.DataFrame, top_n: int = 5) -> dict:
    result = {}

    for col in df.columns:
        counts = df[col].value_counts().head(top_n)

        result[col] = [
            {"value": str(idx), "count": int(val)}
            for idx, val in counts.items()
        ]

    return {
        "top_values": result
    }


def clean_data(df: pd.DataFrame) -> pd.DataFrame:
    cleaned_df = df.copy()

    cleaned_df = cleaned_df.drop_duplicates()

    for col in cleaned_df.select_dtypes(include='object'):
        cleaned_df[col] = cleaned_df[col].str.strip()

    for col in cleaned_df.select_dtypes(include='number'):
        cleaned_df[col] = cleaned_df[col].fillna(cleaned_df[col].mean())

    return cleaned_df
