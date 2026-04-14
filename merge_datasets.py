import argparse
import json
from pathlib import Path

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", nargs="+", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    rows = []
    seen = set()
    for path in args.inputs:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                obj = json.loads(line)
                qid = obj.get("id")
                if qid in seen:
                    continue
                seen.add(qid)
                rows.append(obj)

    rows.sort(key=lambda x: (x.get("year", 9999), str(x.get("id", ""))))
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"Merged {len(rows)} questions into {out}")

if __name__ == "__main__":
    main()