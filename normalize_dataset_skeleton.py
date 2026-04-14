"""
Skeleton converter.

Because public repository structures may change, this file gives you a minimal
place to normalize your extracted 2018–2025 Gaokao math objective questions
into the JSONL format required by run_deepseek_gaokao.py.
"""

import json
from pathlib import Path

def write_rows(rows, out_path):
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

if __name__ == "__main__":
    rows = [
        {
            "id": "example-1",
            "year": 2024,
            "paper": "全国I卷",
            "question_type": "mcq",
            "question": "题面……",
            "options": {"A": "A选项", "B": "B选项", "C": "C选项", "D": "D选项"},
            "answer": "A",
            "source": "your parsed source"
        }
    ]
    write_rows(rows, "normalized_example.jsonl")
    print("Wrote normalized_example.jsonl")