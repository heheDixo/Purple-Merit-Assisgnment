import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.evaluation.runner import run_evaluation

if __name__ == "__main__":
    print("Running evaluation on test ticket set...")
    results = run_evaluation()
    print("\nEvaluation complete.")
    print(f"Results saved to: evaluation/results/")
