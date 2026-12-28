# AI Coding Agent

[![Tests](https://github.com/Hrituparno/AI_Coding_Generator/actions/workflows/tests.yml/badge.svg)](https://github.com/Hrituparno/AI_Coding_Generator/actions/workflows/tests.yml)

Four CrewAI agents that turn a short task description into reviewed code. You give a language and a problem; they plan it, write it, look for bugs and explain the result.

```
planner -> developer -> debugger -> reviewer
```

| Agent | Produces |
|---|---|
| Planner | Steps, inputs and outputs, and edge cases |
| Developer | The code, based on the plan |
| Debugger | Bugs found and suggested fixes |
| Reviewer | A summary, remaining issues and a usage example |

The agents run in order, and each one reads the earlier results it needs. Streamlit shows each agent's work in its own tab, and past tasks can be saved to MongoDB.

## Run it

```bash
pip install -r requirements.txt
cp .env.example .env    # add GOOGLE_API_KEY
streamlit run AI_Coding_Generator.py
```

| Variable | Needed? | Use |
|---|---|---|
| `GOOGLE_API_KEY` | Yes | Gemini, from [Google AI Studio](https://aistudio.google.com/apikey) |
| `GEMINI_MODEL` | No | Change the model without editing code |
| `MONGODB_URI` | No | Saves tasks and shows the last five |

Run the tests with `pip install pytest && python -m pytest`. They use stand-in answers, so no key is needed.

`AI_Coding_Generator.ipynb` is the original Google Colab version.

## Limits

- The code is reviewed by a language model but never executed, so test it before using it.
- Fixes suggested by the debugger are listed in the bug report, not applied to the code.
