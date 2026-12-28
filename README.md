# BRANCH · Experiment 01

**What work repeats when the user changes one requirement?** The first objective asks for the five products with the highest total profit and the region with the most revenue. The second switches only the product metric to total revenue. Each strategy receives a fresh run for each objective. This experiment measures the baseline before we implement selective reuse.

After running the experiment, open `runs/offline/report.html` in your browser and inspect the traces in `runs/offline/results.json`. Both files are generated locally.

## Run locally

In PowerShell, from the BRANCH folder, run `.\run.ps1`. The launcher looks for the bundled Python first and falls back to python or py. On any platform with Python 3.10+ the offline runner uses only the standard library.

```sh
python experiment.py --repeats 7
python -m unittest -v
```

Each run replaces its own report and JSON. Validation or SQL failure gives a nonzero exit. The first run creates a deterministic 1,000-order CSV if absent. Monetary values are integer cents for the whole order, including quantity. Profit equals revenue minus cost. Ties go to the alphabetically first label. Results are synthetic.

## Follow one request

1. Start in [plans.py](plans.py). Read `GOALS` and `fixed`. Each task names its operation and upstream IDs. The first plan has six tasks.
2. Read `validate`. It checks the graph and the meaning of each output. A ranking carries its grouping dimension, metric and limit. A valid DAG ranking regions by profit fails because both objectives ask for regional revenue.
3. In [experiment.py](experiment.py), `schedule` uses either one task at a time or two worker threads per dependency level. A level must finish before the next starts. Workers receive previous results by ID. No model can execute arbitrary code or choose a file.
4. In [sales.py](sales.py), `execute` calls the allowed Python tools. A separate SQLite query computes the expected answer directly from the CSV. The report tool joins the product and region results into a structured answer. No language model grades the numbers.
5. Return to `experiment`. It compares the answers, aggregates timings and records a trace from the first trial. [report.py](report.py) generates a local HTML page. Expand a strategy to see the tool dependencies.

## Read the comparison correctly

- **Sequential vs parallel** isolates scheduling on the same plan. Threads can add overhead for small Python calculations. There are no artificial delays.
- **Rules** uses a local plan with a combined totals-and-rank operation. This is a control for the model planner. It does the same math in fewer tool calls. Counting calls alone can be misleading.
- **LLM replay** replaces Rules when you provide a recording. The planner can choose separate or combined operations. Python workers execute the recorded proposal. The two objectives are explicit and the allowed task language is small. Free-form objective interpretation, live replanning during a run and generic workflow support are future work.
- **Repeated** means the operation, parameters and recursively matched parent computations were identical for the same input dataset. This is an analysis of executed work. It never skips a call. A production cache would also need data and tool versions, side-effect rules and validity checks.
- Timing measures tool execution including CSV reading and scheduler setup. Planning, validation, SQL grading and HTML rendering are excluded. Seven repetitions reuse each plan, so they measure runtime variation only. Model calls, tokens and generation time belong to the original recording and are separate from replay.

## Optional model planner

Open [planner.ipynb](planner.ipynb) in Colab with a GPU. The notebook uses [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) to emit one JSON task graph per objective. Only prompts and tool definitions are needed. Download model-plans.json, disconnect the GPU and put the file next to experiment.py.

```powershell
.\run.ps1 --plans model-plans.json
```

Open `runs/model/report.html`. If a graph fails, compare its raw reply with the validation error. Invalid output is evidence of a planning failure. There is no silent fallback to Rules. The project uses an offline mock recording in tests. The notebook requires separate live GPU validation.

## Try this exercise

Before changing anything, predict what should happen if the user asks for the top **three** products instead of five while keeping the metric constant. Which intermediate tables could be reused? Check how the answer changes if grouping and ranking are combined into one tool. A tool boundary is also a boundary on what the harness can observe and reuse.
