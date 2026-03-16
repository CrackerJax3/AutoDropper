# MerchMind

Automated print-on-demand pipeline: scans trending topics → generates designs → uploads to Printful → posts to Etsy with SEO-optimized copy.

## Stack

- **Backend**: Python FastAPI + SQLAlchemy (SQLite) + APScheduler
- **Frontend**: React + Vite + Tailwind CSS
- **AI**: Anthropic Claude (scoring + SEO), Ideogram / DALL-E 3 (design generation)
- **Integrations**: Reddit API, Google Trends, X/Twitter, Printful API v2, Etsy Open API v3

## Setup

### 1. Clone & configure

```bash
git clone <repo>
cd merchmind
cp .env.example .env
# Fill in all API keys in .env
```

### 2. Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**

### 4. Etsy OAuth (one-time)

1. Start the backend
2. Visit `http://localhost:8000/api/etsy/auth`
3. Copy the `auth_url` from the response and open it in your browser
4. Authorize your Etsy app
5. Tokens are automatically saved to your `.env` file

## Docker

```bash
docker-compose up --build
```

Frontend → http://localhost:5173
Backend API → http://localhost:8000

## Environment Variables

| Variable | Description |
|---|---|
| `ANTHROPIC_API_KEY` | Claude API key for scoring & SEO |
| `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET` | Reddit app credentials |
| `TWITTER_BEARER_TOKEN` | X/Twitter API bearer token |
| `IDEOGRAM_API_KEY` | Ideogram image generation |
| `OPENAI_API_KEY` | OpenAI DALL-E 3 (fallback) |
| `PRINTFUL_API_KEY` / `PRINTFUL_STORE_ID` | Printful store credentials |
| `ETSY_API_KEY` / `ETSY_API_SECRET` | Etsy developer app credentials |
| `ETSY_ACCESS_TOKEN` / `ETSY_REFRESH_TOKEN` | OAuth tokens (auto-populated after auth) |
| `ETSY_SHOP_ID` | Your Etsy shop ID |
| `ETSY_SHIPPING_PROFILE_ID` | Etsy shipping profile ID |
| `ETSY_RETURN_POLICY_ID` | Etsy return policy ID |
| `AUTO_APPROVE_THRESHOLD` | Score threshold for auto-approval (default: 7.5) |
| `PIPELINE_INTERVAL_MINUTES` | Scheduler interval (default: 60) |

## Pipeline Modes

| Mode | Behavior |
|---|---|
| **Auto** | Scan → Score → Auto-approve ≥7.5 → Generate designs → Upload to Printful → Post to Etsy |
| **Manual** | Scan → Score → Pause for human review → (approve/skip via dashboard) → Continue |
| **Scheduled** | Same as Auto but runs automatically on the configured interval |

## API Endpoints

```
GET  /api/dashboard/stats
GET  /api/ideas?status=new
POST /api/ideas/{id}/approve
POST /api/ideas/{id}/skip
GET  /api/designs
GET  /api/listings
GET  /api/activity-log
POST /api/pipeline/run       { mode: "auto"|"manual"|"scheduled" }
GET  /api/pipeline/status
GET  /api/settings
POST /api/settings
GET  /api/etsy/auth          → OAuth start
GET  /api/etsy/callback      → OAuth callback
WS   /ws/activity            → Real-time activity log stream
```
