#!/bin/bash
set -e
echo "🛠  Setting up RAG Knowledge Assistant (local dev)"

# Copy env
if [ ! -f .env ]; then
  cp .env.example .env
  echo "✅ Created .env — fill in your API keys!"
fi

# Backend venv
cd backend
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
python -c "import nltk; nltk.download('stopwords', quiet=True); nltk.download('punkt', quiet=True)"
echo "✅ Backend dependencies installed"

# Frontend
cd ../frontend
npm install
echo "✅ Frontend dependencies installed"

cd ..
echo ""
echo "🚀 Start with Docker:  docker-compose up --build"
echo "🚀 Or locally:"
echo "   Terminal 1: cd backend && source venv/bin/activate && alembic upgrade head && uvicorn app.main:app --reload"
echo "   Terminal 2: cd backend && source venv/bin/activate && celery -A app.services.ingestion.tasks worker --loglevel=info"
echo "   Terminal 3: cd frontend && npm run dev"
