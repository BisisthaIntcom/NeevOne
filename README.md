# NeevOne

Business apps and dashboards for companies that don't use SAP. Works with Excel and CSV exports from any software.

## Start

On Windows, double-click `run.bat`. Or type:

```
python -m venv .venv
.venv\Scripts\activate          (Windows)
source .venv/bin/activate       (Mac or Linux)
pip install -r requirements.txt
streamlit run app.py --server.address localhost
```

Keep `--server.address localhost`: there are no logins, so without it other people on your network could open the app.

Press **Try the sample company** on the home page to look around.

## What is inside

- **Apps:** vendor management, invoice management, inventory, warehouse
- **Buying dashboards:** suppliers, purchase to pay, contracts, spend
- **Business dashboards:** budget, costs, sales, profitability, supplier performance, stock, group results, workforce, alerts, forecast
- **Energy and power:** site progress, site material, subcontractor bills, right of way, client bills, tender assistant, safety, machines, tower factory, bank guarantees
- **Assistant:** answers from your data and documents, using ChromaDB on this computer

## The assistant

It works without an AI model and shows the best matching notes. For written answers, copy `.env.example` to `.env` and set up one model. Ollama runs on your own computer, so no data leaves it. With Grok or OpenAI, the question and matching notes are sent to that service.

The first time you use it, ChromaDB downloads a small language model (about 80 MB). If that is blocked, the app uses word matching instead.

## Your data

Everything is stored in the `data` folder: a SQLite database, your documents and the ChromaDB index. Back up that folder. It is left out of Git.

**One company, trusted users only.** There are no logins yet, and everyone who can open the app sees the same data. Don't put it on a public web address with real data.

## Online demo

`streamlit_app.py` is for Streamlit Community Cloud. It shows only the sample company and does not take company data. Everyone with the link shares the same sample, and it goes back to the start when the app restarts.

1. Put this folder in a GitHub repository.
2. Go to share.streamlit.io, sign in with GitHub and choose **Create app**.
3. Pick the repository, branch `main`, file `streamlit_app.py`, then **Deploy**.

## Tests

`pip install pytest`, then `pytest -q`
