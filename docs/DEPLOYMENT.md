# Deployment Instructions

## Prerequisites

- Python 3.11 to 3.13
- Git
- A Groq API key for the primary AI workflow, or a Hugging Face token for the optional secondary provider

No database or separate frontend build tool is required.

## 1. Obtain the source

```powershell
git clone https://github.com/oneeka510-cmd/document-intelligence-procurement.git
cd document-intelligence-procurement
```

## 2. Create the Python environment

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## 3. Configure inference

Copy `.env.example` to `.env` and replace the placeholder with a private provider credential.

```dotenv
GROQ_API_KEY=gsk_your_private_key
GROQ_MODEL_ID=openai/gpt-oss-20b
GROQ_NARRATIVE_MODEL_ID=qwen/qwen3.8-27b
ALLOW_DETERMINISTIC_FALLBACK=true
```

Hugging Face can be configured instead with `HF_TOKEN` and `HF_MODEL_ID`. Never commit the completed `.env` file.

## 4. Start the application

```powershell
.\.venv\Scripts\uvicorn.exe main:app --host 127.0.0.1 --port 8000
```

Open:

- Web application: `http://127.0.0.1:8000`
- API documentation: `http://127.0.0.1:8000/docs`
- Health endpoint: `http://127.0.0.1:8000/health`

## 5. Demonstrate the workflows

1. Select **Load fictional samples**.
2. Run **Project Intelligence** and review the management insights, technical comparison, commercial comparison, and BOQ reconciliation.
3. Download the techno-commercial evaluation report.
4. Select **PO & Invoice Check**.
5. Run the control check and review the mismatch findings.
6. Download the PO and invoice control report.

## Production-style process command

For a network-accessible evaluation environment, bind to the deployment host and supply the port through the platform configuration:

```powershell
.\.venv\Scripts\uvicorn.exe main:app --host 0.0.0.0 --port 8000
```

Use a managed secret store for API credentials and place the service behind HTTPS and access control before handling real procurement documents.

## Operational checks

- `GET /health` should return `"status": "ok"`.
- The provider label in the header should show the configured inference provider.
- Both sample workflows should finish with structured results and an enabled report download.

## Troubleshooting

| Symptom | Resolution |
|---|---|
| Provider rate-limit warning | Wait for the provider window to reset, use another configured provider, or demonstrate the visible fallback |
| Scanned PDF has no text | Use a text-based PDF; OCR is not included in this prototype |
| Upload rejected | Confirm that the file type is supported and each file is below 15 MB |
| Missing model credential | Confirm `.env` exists and restart the server |
