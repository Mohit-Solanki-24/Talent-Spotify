# Deploy DoxMind AI on Render

The root render.yaml creates one Free web service. Streamlit listens on Render's
public port. FastAPI runs on loopback inside the same instance. The default
local development commands and Sentence Transformers setup still work.

1. Put the project contents on GitHub with render.yaml at the repository root.
   Include requirements-render.txt, scripts/render_start.py, backend/store.py
   and frontend/app.py along with the rest of the source. Never commit .env.
2. Open https://dashboard.render.com and select New > Blueprint.
   Connect the Talent-Spotify repository and select the branch containing render.yaml.
3. Enter GROQ_API_KEY from https://console.groq.com/keys and set DOXMIND_PASSWORD
   to a separate strong password for the demo. Keep both values in Render only.
4. Confirm the Free plan, deploy, then open the generated onrender.com URL.
   Sign in with the demo password. Upload sample_docs/Office_FAQ.txt, process it
   and ask "What are the office hours?" Check the Working Hours citation.
   The expected hours are 9:30 AM to 6:30 PM, Monday to Friday.

## Runtime notes

- The Render build uses Chroma's ONNX all-MiniLM-L6-v2 instead of installing
  PyTorch. It downloads and checks the model at build time. The runtime may
  download it again if the model cache is unavailable. Groq still generates answers.
- Free services can sleep after 15 minutes of inactivity. The index in
  /tmp/doxmind-chroma disappears on sleep, restart or redeploy. Keep originals.
  For persistent storage, attach a disk on a suitable paid plan and point
  CHROMA_DIR at its mount path.
- Use small sample files first. If the logs show out-of-memory errors, reduce
  document size or choose a larger instance. The free plan has limited memory.
- Everyone with the demo password shares the same documents and can delete them.
  Use only non-sensitive demo content. Selected passages go to Groq.
- Render checks /_stcore/health. FastAPI /docs is internal. If startup fails,
  check both environment variables and the build logs for model download errors.

[Render Blueprints](https://render.com/docs/blueprint-spec) | [Free service limits](https://render.com/docs/free)
