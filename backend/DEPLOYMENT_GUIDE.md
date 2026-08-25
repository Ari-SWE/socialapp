# 🚀 SocialRadar Backend Deployment Guide

You can host your SocialRadar backend online for **100% FREE** so your mobile app works anywhere in the world 24/7 without needing your PC turned on!

---

## Option 1: Render.com (Recommended — 100% Free & Easiest)

1. Create a free account at [render.com](https://render.com).
2. Push your `backend` folder to a GitHub repository.
3. On Render Dashboard:
   - Click **New +** -> **Web Service**.
   - Connect your GitHub repository.
   - Set **Runtime** to `Python 3`.
   - Set **Build Command**: `pip install -r requirements.txt`
   - Set **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Choose the **Free** instance type.
   - Click **Create Web Service**.
4. Once deployed, Render will give you a public URL like:
   `https://socialradar-backend.onrender.com`
5. Open your SocialRadar app on your phone -> tap **Settings (gear icon)** -> tap **Backend Server** -> paste your Render URL and tap **Save & Apply**!

---

## Option 2: Railway.app (Instant 1-Click)

1. Sign up at [railway.app](https://railway.app).
2. Click **New Project** -> **Deploy from GitHub repo**.
3. Select your repository.
4. Railway will automatically detect the `Procfile` and deploy your FastAPI server.
5. In your project settings, click **Generate Domain** to get a public URL (e.g. `https://socialradar.up.railway.app`).

---

## Option 3: Local Testing via USB Cable (ADB Reverse)

If you are developing locally with your phone connected to your PC via USB:
1. Run on your PC:
   ```bash
   adb reverse tcp:8000 tcp:8000
   ```
2. Start the backend:
   ```bash
   python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
3. In the mobile app Settings, select **USB Cable (127.0.0.1:8000)**.
