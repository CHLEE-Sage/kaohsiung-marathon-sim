#!/bin/bash
# Quick start script for the Marathon Simulation App

echo "🏃 高雄國際馬拉松模擬器 — Kaohsiung International Marathon Simulator"
echo "=================================================================="

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is required. Please install it first."
    exit 1
fi

# Check .env
if [ ! -f .env ]; then
    cp .env.example .env
    echo "⚠️  Created .env file. Please add your ANTHROPIC_API_KEY:"
    echo "    Edit .env and set: ANTHROPIC_API_KEY=sk-ant-..."
    echo ""
fi

# Install dependencies
echo "📦 Installing dependencies..."
pip install -r requirements.txt -q

# Start server
echo "🚀 Starting backend server..."
echo "   Frontend: http://localhost:8000"
echo "   API docs: http://localhost:8000/docs"
echo ""
cd backend && python main.py
