## StudioRK3dps-Community-App-API-Workflow-Adaptation

Welcome to StudioRK3dps Community App & API Workflow Adaptation Streamlit app for turning text prompts into images and then converting those images into 3D models.

[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://studiork3dps-community-app-api-workflow-adaptation-gv4mojnbp2p.streamlit.app/)

Attributions to API tech providers and frameworks!

## Check out my socials!

[![TikTok](https://img.shields.io/badge/TikTok-@studiork3dps-000000?style=for-the-badge&logo=tiktok&logoColor=white)](https://www.tiktok.com/@studiork3dps)
[![Instagram](https://img.shields.io/badge/Instagram-@rk3dps-E4405F?style=for-the-badge&logo=instagram&logoColor=white)](https://www.instagram.com/rk3dps/)
[![YouTube](https://img.shields.io/badge/YOUTUBE-%40STUDIORK3DPS--YT-FF0000?style=for-the-badge&logo=youtube&logoColor=white)](https://www.youtube.com/@StudioRK3DPS-yt)

## Features

- Image generation with OpenAI, ComfyUI, or Pollinations
- 3D model generation with ComfyUI Stable Fast 3D
- Interactive GLB viewer in the browser
- AI chat assistant powered by Cohere for idea generation and workflow guidance
- Cohere-powered 3D image prompt ideas
- PWA metadata and service worker support
- App allows Api keys to be entered on frontend side bar on the left after clicking left arrow for session based usage

## Run locally

Install dependencies:

```bash
pip install -r requirements.txt
```

**Important:** Never commit API keys to version control. Set environment variables in a local `.env` file (ensure `.env` is in `.gitignore`) Or Streamlit Cloud secrets. **Do not commit the `.env` file.**

Example `.env` file:

```bash
OPENAI_API_KEY=your_openai_key
OPENAI_IMAGE_MODEL=gpt-image-1
COMFY_API_KEY=your_comfy_key
COHERE_API_KEY=your_cohere_key
```

Start the app:

```bash
streamlit run streamlit_app.py
```

## Troubleshooting Image Generation and 3D Generation

- If you see an OpenAI error like `billing_hard_limit_reached`, the active key/project has no remaining billing capacity.
- If image generation reports that the configured model is unavailable, set `OPENAI_IMAGE_MODEL` to a model supported by your OpenAI project (for example `gpt-image-1`, `dall-e-3`, or `dall-e-2`) in your `.env` or Streamlit secrets.
- Rotate to a personal paid funded key and update `OPENAI_API_KEY` in your local `.env` (or Streamlit secrets or frontend).
- The app re-reads `.env` during key lookup, so key rotation is picked up on the next request.
- ComfyUI image and 3D generation need `COMFY_API_KEY` (or `COMFY_UI_API`) and credits in the same Comfy workspace. Create the key at https://platform.comfy.org. An old Stability API key will not work. 

## Streamlit Cloud

Use `streamlit_app.py` as the app entry point and add API keys in Streamlit secrets or environment variables. The repo is structured so it can be connected directly to Streamlit Cloud.

Add `COMFY_API_KEY` in the app secrets for ComfyUI image and 3D generation. `COMFY_UI_API` is accepted as a fallback if that is the name already used elsewhere.

The live Community Cloud app for this repository is:

https://studiork3dps-community-app-api-workflow-adaptation-gv4mojnbp2p.streamlit.app/

Community Cloud puts idle apps to sleep after about 12 hours. If you see **Zzzz — This app has gone to sleep due to inactivity**, click **Yes, get this app back up!** and wait for it to boot. Missing API keys show warnings; they should not crash startup.

Python version is chosen in the Streamlit Cloud app settings, not from `runtime.txt`. This app currently runs on Python 3.14 there.

