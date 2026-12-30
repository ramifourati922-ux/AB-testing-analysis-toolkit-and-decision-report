# Deploying the app

The app only needs the repository. It ships with two demos: the CC0 marketing data and the simulated checkout test. The
two datasets without a licence are never included, and the app hides them when their files are missing.

## Option A: Streamlit Community Cloud (free)
1. Push the repository to GitHub (public).
2. On [share.streamlit.io](https://share.streamlit.io), sign in with GitHub and choose **Create app**.
3. Repository: yours. Branch: `main`. Main file path: `app/streamlit_app.py`.
4. **Advanced settings:** Python 3.11. No secret is needed.
5. Deploy. The dependencies come from `app/requirements.txt`.

## Option B: Hugging Face Spaces (Docker)
Hugging Face no longer has a built-in Streamlit option: Streamlit apps use a Docker Space. Its
[documentation](https://huggingface.co/docs/hub/en/spaces-overview) says that creating a Space with compute (Gradio or
Docker) needs a paid plan, even on the basic CPU. Check your account before starting.

1. On [huggingface.co/new-space](https://huggingface.co/new-space), create a Space with the **Docker** SDK (blank).
2. Clone the Space next to this project, then copy the files (PowerShell, from this project):
   ```powershell
   $space = "..\my-space"
   Copy-Item Dockerfile, .dockerignore, abkit, app, configs, .streamlit -Destination $space -Recurse
   New-Item -ItemType Directory -Force "$space\data"
   Copy-Item data\demo -Destination "$space\data" -Recurse
   Copy-Item deploy\huggingface\README.md -Destination $space -Force
   ```
3. The `.parquet` files need Git LFS or Xet: run `git lfs install`, then `git lfs track "*.parquet"` in the Space folder.
4. Commit and push the Space. The build takes a few minutes.

## Test the image locally
```powershell
docker build -t abkit .
docker run --rm -p 127.0.0.1:7860:7860 abkit
```
Then open http://127.0.0.1:7860.

## Privacy
Uploaded files stay in the memory of the session, and the app does not save them. They still travel to the hosting
provider, so do not upload personal data to a public deployment.
