"""
Unit tests for the load module.
"""

import unittest
from pathlib import Path
import pandas as pd
from load import load_chatlogs


class TestLoadChatlogs(unittest.TestCase):
    """Test cases for loading chatlogs Excel file."""
    
    def test_file_exists(self):
        """Test that the chatlogs.xlsx file exists."""
        file_path = Path(__file__).parent / "data" / "raw" / "chatlogs.xlsx"
        self.assertTrue(file_path.exists(), f"File not found: {file_path}")
    
    def test_load_chatlogs_returns_dataframe(self):
        """Test that load_chatlogs returns a pandas DataFrame."""
        df = load_chatlogs()
        self.assertIsInstance(df, pd.DataFrame, "Returned object should be a DataFrame")
    
    def test_load_chatlogs_not_empty(self):
        """Test that the loaded DataFrame is not empty."""
        df = load_chatlogs()
        self.assertGreater(len(df), 0, "DataFrame should not be empty")
    
    def test_load_chatlogs_has_columns(self):
        """Test that the loaded DataFrame has columns."""
        df = load_chatlogs()
        self.assertGreater(len(df.columns), 0, "DataFrame should have at least one column")
    
    def test_load_chatlogs_no_errors(self):
        """Test that load_chatlogs executes without errors."""
        try:
            df = load_chatlogs()
            self.assertIsNotNone(df)
        except Exception as e:
            self.fail(f"load_chatlogs() raised an exception: {str(e)}")
    
    def test_invalid_file_path_raises_error(self):
        """Test that invalid file path raises FileNotFoundError."""
        with self.assertRaises(FileNotFoundError):
            load_chatlogs("nonexistent_file.xlsx")


if __name__ == "__main__":
    unittest.main()
