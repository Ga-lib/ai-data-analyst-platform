# Deployment guide (Render + Backblaze B2)

Total cost: $0. Time: about 30 minutes.

The API runs as a Docker web service, the React app as a static site, and uploaded files live in an
S3-compatible bucket (Backblaze B2 needs no credit card; Cloudflare R2 also works).

> Free Render services go to sleep after about 15 minutes without traffic. The first request after a
> sleep takes up to a minute. That is normal on the free plan.

## 1. Create the file bucket (Backblaze B2)

1. Sign up at backblaze.com and open **B2 Cloud Storage**.
2. **Buckets > Create a Bucket.** Name it, set **Private**.
3. On the bucket page, note the **Endpoint** (for example `s3.us-west-004.backblazeb2.com`).
   The region is the middle part: `us-west-004`.
4. **Application Keys > Add a New Application Key.** Limit it to your bucket, **Read and Write**.
   Copy the **keyID** and **applicationKey** right away. The key is shown only once.

You will use them as:

| Setting | Value |
|---|---|
| `S3_ENDPOINT_URL` | `https://s3.us-west-004.backblazeb2.com` (your endpoint, with `https://`) |
| `S3_REGION` | `us-west-004` (your region) |
| `S3_BUCKET` | your bucket name |
| `S3_ACCESS_KEY_ID` | the keyID |
| `S3_SECRET_ACCESS_KEY` | the applicationKey |

For Cloudflare R2 use `https://<account-id>.r2.cloudflarestorage.com` and region `auto`.

## 2. Deploy on Render

1. Push this repo to GitHub (already done).
2. In Render: **New > Blueprint**, choose this repository. Render reads `render.yaml` and proposes two services.
3. Fill in the values it asks for on the API service:

| Setting | Where to get it |
|---|---|
| `GROQ_API_KEY` | console.groq.com |
| `FIREBASE_PROJECT_ID` | your Firebase project id |
| `FIREBASE_CREDENTIALS_JSON` | open your `firebase-credentials.json`, copy **all** of its text, paste it here |
| `S3_*` | step 1 |
| `CORS_ORIGINS` | leave blank for now (step 3) |

4. Click **Apply**. Wait for both services to build.

## 3. Connect the two services

1. Open the API service. Copy its URL, for example `https://ai-data-analyst-api.onrender.com`.
   Check `https://.../health` shows `{"status":"ok"}`.
2. Open the web service > **Environment**. Set
   `VITE_API_URL` = `https://ai-data-analyst-api.onrender.com/api/v1`, then **Manual Deploy** the web service
   (this value is baked in at build time).
3. Copy the web service URL, for example `https://ai-data-analyst-web.onrender.com`.
4. On the API service set `CORS_ORIGINS` = that web URL (no trailing slash). It redeploys.

Open the web URL, create an account, upload a file and run an analysis.

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Login says "Cannot reach the server" | `VITE_API_URL` wrong, or the API is still waking up |
| Browser console shows a CORS error | `CORS_ORIGINS` does not exactly match the web URL |
| Upload fails with an S3 error | wrong endpoint, region, bucket or key; check the API logs in Render |
| API crashes on start | `FIREBASE_CREDENTIALS_JSON` is incomplete; paste the entire file |
