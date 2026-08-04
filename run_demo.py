"""
Quick CLI demo: run the pipeline against one invoice and print the full
run trace. This is the same `run_pipeline()` call the dashboard UI will
use next session - the console output here is just a stand-in for the
live run view until that's built.

Usage:
    python run_demo.py invoices/inv_happy_path.pdf
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.pipeline import run_pipeline, print_run_summary

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python run_demo.py <path_to_invoice.pdf>")
        sys.exit(1)

    record = run_pipeline(sys.argv[1])
    print_run_summary(record)
