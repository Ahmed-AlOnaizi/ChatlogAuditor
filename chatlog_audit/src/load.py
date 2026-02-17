"""
Module for loading and validating Excel data files.
"""

import pandas as pd
from pathlib import Path


def load_chatlogs(file_path: str = None) -> pd.DataFrame:
    """
    Load the chatlogs Excel file.
    
    Parameters:
    -----------
    file_path : str, optional
        Path to the Excel file. If None, uses default path to chatlogs.xlsx
        
    Returns:
    --------
    pd.DataFrame
        Loaded chatlog data
        
    Raises:
    -------
    FileNotFoundError
        If the file does not exist
    """
    if file_path is None:
        file_path = Path(__file__).parent / "data" / "raw" / "chatlogs.xlsx"
    else:
        file_path = Path(file_path)
    
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    try:
        df = pd.read_excel(file_path)
        print(f"✓ Successfully loaded {file_path}")
        print(f"  Shape: {df.shape[0]} rows × {df.shape[1]} columns")
        return df
    except Exception as e:
        raise Exception(f"Error reading Excel file: {str(e)}")


if __name__ == "__main__":
    df = load_chatlogs()
    print("\nDataset preview:")
    print(df.head())
    print("\nColumn names:")
    print(df.columns.tolist())
    print("\nData types:")
    print(df.dtypes)
