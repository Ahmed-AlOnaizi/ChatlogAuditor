"""
Sample script for reading and analyzing Excel spreadsheet data.
"""

import pandas as pd
import numpy as np
from pathlib import Path


def load_excel_file(file_path, sheet_name=0):
    """
    Load an Excel file into a pandas DataFrame.
    
    Parameters:
    -----------
    file_path : str or Path
        Path to the Excel file
    sheet_name : int or str, default 0
        Sheet index or name to read
        
    Returns:
    --------
    pd.DataFrame
        Loaded data
    """
    try:
        df = pd.read_excel(file_path, sheet_name=sheet_name)
        print(f"✓ Successfully loaded {file_path}")
        return df
    except FileNotFoundError:
        print(f"✗ File not found: {file_path}")
        return None


def explore_data(df):
    """Display basic information about the dataset."""
    print("\n" + "="*60)
    print("DATA EXPLORATION")
    print("="*60)
    
    print(f"\nDataset shape: {df.shape[0]} rows × {df.shape[1]} columns")
    print(f"\nColumn names and types:")
    print(df.dtypes)
    
    print(f"\nFirst few rows:")
    print(df.head())
    
    print(f"\nBasic statistics:")
    print(df.describe())
    
    print(f"\nMissing values:")
    print(df.isnull().sum())


def analyze_data(df):
    """Perform basic data analysis."""
    print("\n" + "="*60)
    print("DATA ANALYSIS")
    print("="*60)
    
    # Numeric columns analysis
    numeric_cols = df.select_dtypes(include=[np.number]).columns
    if len(numeric_cols) > 0:
        print(f"\nNumeric columns: {list(numeric_cols)}")
        print(f"\nCorrelation matrix:")
        print(df[numeric_cols].corr())
    
    # Categorical columns analysis
    categorical_cols = df.select_dtypes(include=['object', 'category']).columns
    if len(categorical_cols) > 0:
        print(f"\nCategorical columns: {list(categorical_cols)}")
        for col in categorical_cols[:3]:  # Show first 3 categorical columns
            print(f"\n{col} - Value counts:")
            print(df[col].value_counts())


def save_analysis_summary(df, output_path='data_summary.txt'):
    """Save analysis summary to a text file."""
    with open(output_path, 'w') as f:
        f.write("DATA ANALYSIS SUMMARY\n")
        f.write("=" * 60 + "\n\n")
        f.write(f"Dataset shape: {df.shape[0]} rows × {df.shape[1]} columns\n\n")
        f.write("Column Information:\n")
        f.write(str(df.dtypes) + "\n\n")
        f.write("Statistical Summary:\n")
        f.write(str(df.describe()) + "\n\n")
        f.write("Missing Values:\n")
        f.write(str(df.isnull().sum()) + "\n")
    
    print(f"\n✓ Summary saved to {output_path}")


if __name__ == "__main__":
    # Configuration
    EXCEL_FILE = "data/raw/sample_data.xlsx"  # Update with your file path
    
    # Load data
    df = load_excel_file(EXCEL_FILE)
    
    if df is not None:
        # Explore and analyze
        explore_data(df)
        analyze_data(df)
        
        # Optional: Save summary
        # save_analysis_summary(df, output_path='analysis_summary.txt')
        
        print("\n" + "="*60)
        print("Analysis complete!")
        print("="*60)
