# DeepSeek bilingual thinking experiment on Chinese Gaokao Math (2018–2025)

This package runs the **same set of math questions** twice with DeepSeek in **thinking mode**:

1. **English thinking**
2. **Tibetan thinking**

It prints and saves the full `reasoning_content` for every question, extracts the final answer, and compares the final accuracy.

## Important note on the dataset source

I verified that:

- **GAOKAO-Bench** publicly covers **2010–2022**.  
- **GAOKAO-Bench-Updates** publicly documents **2023** and **2024** objective-question prompt files.  
- I did **not** find an official matching public file for **2025** in those two repositories, so this package leaves **2025 as a local supplement file** you can add yourself.

Sources:
- GAOKAO-Bench: https://github.com/OpenLMLab/GAOKAO-Bench
- GAOKAO-Bench-Updates: https://github.com/OpenLMLab/GAOKAO-Bench-Updates
- DeepSeek Thinking Mode docs: https://api-docs.deepseek.com/guides/thinking_mode

## What this package contains

- `run_deepseek_gaokao.py`  
  Main experiment runner.
- `dataset_template_2018_2025_gaokao_math.jsonl`  
  Normalized JSONL schema template.
- `merge_datasets.py`  
  Utility to merge multiple normalized JSONL files into one.
- `normalize_dataset_skeleton.py`
- `requirements.txt`
- `.env.example`

## Normalized dataset format

Each line must be a JSON object:

```json
{"id":"2018-n1-q1","year":2018,"paper":"全国I卷","question_type":"mcq","question":"题面……","options":{"A":"...","B":"...","C":"...","D":"..."},"answer":"B"}
{"id":"2018-n1-q13","year":2018,"paper":"全国I卷","question_type":"fib","question":"题面……","answer":"2/3"}
```

Required fields:
- `id`
- `year`
- `question_type`: `mcq` or `fib`
- `question`
- `answer`

Optional fields:
- `paper`
- `options`
- `source`

## Why I do not ship the full 2018–2025 questions inside this package

The original Gaokao questions are exam content. This package gives you the **code, schema, scoring, and experiment workflow**, while you supply the normalized question file.

## Setup

```bash
pip install -r requirements.txt
```

Set your key:

Windows PowerShell:
```powershell
$env:DEEPSEEK_API_KEY="your_key_here"
```

macOS/Linux:
```bash
export DEEPSEEK_API_KEY="your_key_here"
```

## Run

```bash
python run_deepseek_gaokao.py --dataset your_gaokao_math_2018_2025.jsonl --model deepseek-reasoner
```

Outputs are written to `outputs/`:
- `english_results.jsonl`
- `tibetan_results.jsonl`
- `comparison.csv`
- `accuracy_summary.json`

## Prompting behavior

The code uses DeepSeek thinking mode and asks the model to:
- reason **entirely in English**, or
- reason **entirely in Tibetan**,
then give a **final concise answer** in a machine-readable format.

Because DeepSeek's public API supports thinking mode, but does **not expose a dedicated reasoning-language switch**, the reasoning language is controlled by **prompt instructions**.

## Scoring

- MCQ: compares extracted option letter (`A/B/C/D`)
- Fill-in: first tries symbolic equivalence with `sympy`, then normalized string match

## Suggested workflow for your motivation experiment

1. Prepare a normalized JSONL file for **2018–2024** from GAOKAO-Bench + GAOKAO-Bench-Updates.
2. Add a **2025 local supplement JSONL** in the same schema.
3. Merge them:
   ```bash
   python merge_datasets.py --inputs file1.jsonl file2.jsonl file3.jsonl --output gaokao_math_2018_2025.jsonl
   ```
4. Run the experiment.