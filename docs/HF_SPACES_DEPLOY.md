# Deploying the SDCA Tree Live Validation Demo to Hugging Face Spaces

Hugging Face Spaces provides **16 GB RAM on free CPU Basic**, which comfortably runs `pymupdf`, `sentence-transformers`, and `faiss-cpu` without OOM crashes.

## 1. Create the Private Validation Log Dataset
1. Go to Hugging Face → **New Dataset** → Name: `sdca-validation-logs` → Visibility: **Private**.
2. Create an Access Token (Settings → Access Tokens → **Write** role).

## 2. Create the Streamlit Space
1. Go to Hugging Face → **New Space** → Name: `sdca-tree-demo` → SDK: **Streamlit** → Hardware: **CPU basic (free)**.
2. In Space **Settings → Variables and secrets**, add two Secrets:
   - `HF_DATASET_REPO` = `<your-hf-username>/sdca-validation-logs`
   - `HF_TOKEN` = `<your_hf_write_token>`
   *(Optional: also set `VALIDATION_WEBHOOK_URL` if you want rows mirrored to a Google Sheet.)*

## 3. Push the Repository to the Space
Add your Space's Git URL as a remote and push `main` (the repo already includes root `app.py` and `requirements.txt`):

```bash
git remote add hf <your-hf-space-git-url>
git push hf main
```

## 4. Analyze Recorded Validation Data Anytime
Download your `sdca-validation-logs` dataset locally and run:

```bash
python scripts/analyze_validation.py --input path/to/sdca-validation-logs --out VALIDATION_SUMMARY.md
```
