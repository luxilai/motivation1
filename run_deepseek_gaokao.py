import argparse
import csv
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from openai import OpenAI
from tqdm import tqdm

try:
    import sympy as sp
    from sympy.parsing.sympy_parser import parse_expr
except Exception:
    sp = None
    parse_expr = None


EN_SYSTEM = """You are a careful mathematics solver for Chinese Gaokao math objective questions.
You must think entirely in English.
At the end, provide a concise final answer in this exact format:

FINAL_ANSWER: <answer>

For multiple-choice questions, output only one capital letter among A, B, C, D.
For fill-in-the-blank questions, output only the final mathematical answer with no explanation in FINAL_ANSWER.
"""

BO_SYSTEM = """You are a careful mathematics solver for Chinese Gaokao math objective questions.
You must think entirely in Tibetan.
At the end, provide a concise final answer in this exact format:

FINAL_ANSWER: <answer>

For multiple-choice questions, output only one capital letter among A, B, C, D.
For fill-in-the-blank questions, output only the final mathematical answer with no explanation in FINAL_ANSWER.
"""

USER_TEMPLATE = """Question ID: {id}
Year: {year}
Paper: {paper}
Question type: {question_type}

Question:
{question}

{options_block}
Solve the question carefully and obey the final answer format exactly.
"""


def load_questions(path: str) -> List[Dict[str, Any]]:
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def build_user_prompt(q: Dict[str, Any]) -> str:
    options = q.get("options")
    if options:
        options_lines = ["Options:"]
        for key in ["A", "B", "C", "D"]:
            if key in options:
                options_lines.append(f"{key}. {options[key]}")
        options_block = "\n".join(options_lines)
    else:
        options_block = ""
    return USER_TEMPLATE.format(
        id=q.get("id", ""),
        year=q.get("year", ""),
        paper=q.get("paper", ""),
        question_type=q.get("question_type", ""),
        question=q["question"],
        options_block=options_block,
    ).strip()


def normalize_text(s: Optional[str]) -> str:
    if s is None:
        return ""
    s = str(s).strip()
    s = s.replace("（", "(").replace("）", ")")
    s = s.replace("，", ",").replace("：", ":")
    s = s.replace("\\", "\")
    s = s.replace(" ", "")
    s = s.replace("−", "-").replace("–", "-").replace("—", "-")
    return s


def extract_final_answer(text: str, question_type: str) -> str:
    if not text:
        return ""
    m = re.search(r"FINAL_ANSWER\s*:\s*(.+)", text, flags=re.I)
    if m:
        ans = m.group(1).strip().splitlines()[0].strip()
    else:
        ans = text.strip().splitlines()[-1].strip()

    if question_type == "mcq":
        m2 = re.search(r"\b([ABCD])\b", ans.upper())
        return m2.group(1) if m2 else ans.strip()
    return ans.strip()


def try_symbolic_equal(a: str, b: str) -> bool:
    if sp is None or parse_expr is None:
        return False
    try:
        aa = normalize_text(a)
        bb = normalize_text(b)
        local_dict = {"e": sp.E, "pi": sp.pi}
        expr_a = parse_expr(aa, local_dict=local_dict, evaluate=True)
        expr_b = parse_expr(bb, local_dict=local_dict, evaluate=True)
        return sp.simplify(expr_a - expr_b) == 0
    except Exception:
        return False


def judge_correct(pred: str, gold: str, question_type: str) -> bool:
    pred_n = normalize_text(pred)
    gold_n = normalize_text(gold)
    if question_type == "mcq":
        return pred_n.upper() == gold_n.upper()
    if pred_n == gold_n:
        return True
    return try_symbolic_equal(pred_n, gold_n)


def call_deepseek(client: OpenAI, model: str, system_prompt: str, user_prompt: str, max_tokens: int) -> Dict[str, str]:
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        max_tokens=max_tokens,
        temperature=0.0,
    )
    msg = response.choices[0].message
    reasoning = getattr(msg, "reasoning_content", None) or ""
    content = msg.content or ""
    return {"reasoning": reasoning, "content": content}


def ensure_outdir(path: str) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def run_language(client: OpenAI, questions: List[Dict[str, Any]], model: str, system_prompt: str, lang_name: str, out_path: Path, max_tokens: int):
    results = []
    correct = 0

    with open(out_path, "w", encoding="utf-8") as f_out:
        for q in tqdm(questions, desc=f"Running {lang_name}"):
            user_prompt = build_user_prompt(q)
            resp = call_deepseek(client, model, system_prompt, user_prompt, max_tokens=max_tokens)

            final_answer = extract_final_answer(resp["content"], q["question_type"])
            is_correct = judge_correct(final_answer, q["answer"], q["question_type"])
            correct += int(is_correct)

            print("=" * 100)
            print(f"[{lang_name}] Question {q.get('id')}")
            print("-" * 100)
            print("QUESTION:")
            print(q["question"])
            if q.get("options"):
                print("OPTIONS:", q["options"])
            print("-" * 100)
            print("REASONING:")
            print(resp["reasoning"])
            print("-" * 100)
            print("FINAL CONTENT:")
            print(resp["content"])
            print("-" * 100)
            print(f"PREDICTED: {final_answer}")
            print(f"GOLD: {q['answer']}")
            print(f"CORRECT: {is_correct}")

            record = {
                "id": q.get("id"),
                "year": q.get("year"),
                "paper": q.get("paper"),
                "question_type": q.get("question_type"),
                "question": q["question"],
                "options": q.get("options"),
                "gold_answer": q["answer"],
                "reasoning": resp["reasoning"],
                "final_content": resp["content"],
                "predicted_answer": final_answer,
                "correct": is_correct,
                "thinking_language": lang_name,
            }
            f_out.write(json.dumps(record, ensure_ascii=False) + "\n")
            results.append(record)

    acc = correct / max(len(questions), 1)
    return results, acc


def write_comparison_csv(en_results: List[Dict[str, Any]], bo_results: List[Dict[str, Any]], out_csv: Path):
    bo_by_id = {r["id"]: r for r in bo_results}
    with open(out_csv, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "id", "year", "paper", "question_type",
            "english_pred", "english_correct",
            "tibetan_pred", "tibetan_correct",
        ])
        for r in en_results:
            b = bo_by_id.get(r["id"], {})
            writer.writerow([
                r.get("id"), r.get("year"), r.get("paper"), r.get("question_type"),
                r.get("predicted_answer"), r.get("correct"),
                b.get("predicted_answer"), b.get("correct"),
            ])


def main():
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", required=True, help="Normalized JSONL dataset path")
    parser.add_argument("--model", default="deepseek-reasoner", help="DeepSeek model, e.g. deepseek-reasoner")
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--output-dir", default="outputs")
    args = parser.parse_args()

    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise RuntimeError("DEEPSEEK_API_KEY is not set.")

    client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")
    questions = load_questions(args.dataset)
    outdir = ensure_outdir(args.output_dir)

    en_out = outdir / "english_results.jsonl"
    bo_out = outdir / "tibetan_results.jsonl"
    csv_out = outdir / "comparison.csv"
    summary_out = outdir / "accuracy_summary.json"

    en_results, en_acc = run_language(
        client=client,
        questions=questions,
        model=args.model,
        system_prompt=EN_SYSTEM,
        lang_name="English",
        out_path=en_out,
        max_tokens=args.max_tokens,
    )

    bo_results, bo_acc = run_language(
        client=client,
        questions=questions,
        model=args.model,
        system_prompt=BO_SYSTEM,
        lang_name="Tibetan",
        out_path=bo_out,
        max_tokens=args.max_tokens,
    )

    write_comparison_csv(en_results, bo_results, csv_out)

    summary = {
        "dataset": args.dataset,
        "model": args.model,
        "num_questions": len(questions),
        "english_accuracy": en_acc,
        "tibetan_accuracy": bo_acc,
        "english_correct_count": sum(int(x["correct"]) for x in en_results),
        "tibetan_correct_count": sum(int(x["correct"]) for x in bo_results),
    }
    with open(summary_out, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print("=" * 100)
    print("SUMMARY")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Saved to {outdir}")

if __name__ == "__main__":
    main()