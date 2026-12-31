"""Detection engine tests on synthetic project file sets."""
from pathlib import Path

from app.analyzers.base import AnalysisContext, FileNode
from app.analyzers.detection import run_detection


def _ctx(files: list[tuple[str, str]]) -> AnalysisContext:
    nodes = [FileNode(path=p, content=c, ext=Path(p).suffix.lower()) for p, c in files]
    return AnalysisContext(project=None, files=nodes)


def test_ml_detection():
    ctx = _ctx([
        ("requirements.txt", "scikit-learn==1.3\npandas\nnumpy\n"),
        ("train.py", "from sklearn.ensemble import RandomForestClassifier\nfrom sklearn.model_selection import train_test_split\nX_train, X_test = train_test_split(X)\nmodel.fit(X_train, y_train)\n"),
        ("src/data.py", "import pandas as pd\ndf = pd.read_csv('data.csv')\n"),
    ])
    run_detection(ctx)
    assert ctx.detected["detected_category"] == "ml"
    assert "Python" in ctx.detected["languages"]
    assert "scikit-learn" in ctx.detected["frameworks"]


def test_backend_detection():
    ctx = _ctx([
        ("requirements.txt", "fastapi\nuvicorn\nsqlalchemy\npsycopg2-binary\n"),
        ("main.py", "from fastapi import FastAPI\napp = FastAPI()\n\n@app.get('/items')\ndef list_items():\n    return []\n"),
    ])
    run_detection(ctx)
    assert ctx.detected["detected_category"] == "backend"
    from app.analyzers.backend_api import extract_endpoints

    assert any(e.path == "/items" for e in extract_endpoints(ctx))


def test_frontend_detection():
    ctx = _ctx([
        ("package.json", '{"dependencies": {"react": "^18", "react-dom": "^18"}, "devDependencies": {"vite": "^5"}}'),
        ("src/App.tsx", "import { useState } from 'react'\nexport default function App(){ const [x, setX] = useState(0); return <div/> }\n"),
    ])
    run_detection(ctx)
    assert ctx.detected["detected_category"] == "frontend"
    assert "TypeScript" in ctx.detected["languages"]


def test_genai_rag_detection():
    ctx = _ctx([
        ("requirements.txt", "langchain\nopenai\nchromadb\n"),
        ("app/rag.py", "from langchain.chains import RetrievalQA\nqa = RetrievalQA(vectorstore=store)\n"),
    ])
    run_detection(ctx)
    assert ctx.detected["detected_category"] == "genai"
