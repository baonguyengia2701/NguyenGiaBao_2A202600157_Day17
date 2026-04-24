"""
Multi-Memory Agent — Main Entry Point.

Chạy agent với interactive chat loop hoặc programmatic API.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Fix Windows console encoding
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from dotenv import load_dotenv

# Load environment variables
PROJECT_ROOT = Path(__file__).parent
load_dotenv(PROJECT_ROOT / ".env")

from langchain_openai import ChatOpenAI

from memory.short_term import ShortTermMemory
from memory.long_term_profile import LongTermProfileMemory
from memory.episodic import EpisodicMemory
from memory.semantic import SemanticMemory
from graph.nodes import init_nodes
from graph.router import build_graph, get_graph_description


def create_agent(
    use_memory: bool = True,
    profile_path: str = "data/user_profile.json",
    episodes_path: str = "data/episodes.json",
    semantic_dir: str = "data/semantic_index",
    model: str = "gpt-4o-mini",
):
    """
    Khởi tạo Multi-Memory Agent.
    
    Args:
        use_memory: True = agent có full memory, False = no memory (cho benchmark)
        profile_path: Path to profile JSON
        episodes_path: Path to episodes JSON
        semantic_dir: Path to semantic index directory
        model: LLM model name
    """
    # Initialize LLM
    llm = ChatOpenAI(
        model=model,
        temperature=0.7,
        api_key=os.getenv("OPENAI_API_KEY"),
    )

    # Initialize memory backends
    short_term = ShortTermMemory(max_turns=10)
    profile = LongTermProfileMemory(path=profile_path)
    episodic = EpisodicMemory(path=episodes_path)
    semantic = SemanticMemory(index_dir=semantic_dir)

    if not use_memory:
        # No memory mode: clear all memory
        short_term.clear()
        profile.clear()
        episodic.clear()

    # Initialize graph nodes with memory instances
    init_nodes(short_term, profile, episodic, semantic, llm)

    # Build LangGraph
    graph = build_graph()

    return graph, {
        "short_term": short_term,
        "profile": profile,
        "episodic": episodic,
        "semantic": semantic,
    }


def chat(graph, user_input: str, memory_budget: int = 3000) -> str:
    """
    Gửi message tới agent và nhận response.
    
    Args:
        graph: Compiled LangGraph
        user_input: User message
        memory_budget: Token budget cho memory injection
        
    Returns:
        Agent response string
    """
    result = graph.invoke({
        "user_input": user_input,
        "messages": [],
        "user_profile": {},
        "episodes": [],
        "semantic_hits": [],
        "recent_messages": [],
        "memory_budget": memory_budget,
        "augmented_prompt": "",
        "response": "",
    })
    return result.get("response", "")


def seed_semantic_memory(semantic: SemanticMemory):
    """Load sample documents vào semantic memory để demo."""
    docs_dir = Path("data/semantic_docs")
    if not docs_dir.exists():
        docs_dir.mkdir(parents=True, exist_ok=True)
        # Create sample documents
        sample_docs = [
            "Docker networking: Khi containers cần giao tiếp với nhau, sử dụng docker network hoặc docker-compose. Containers trong cùng network có thể gọi nhau bằng service name thay vì localhost.",
            "Python virtual environments: Sử dụng venv hoặc conda để tạo môi trường ảo. Command: python -m venv .venv, sau đó activate bằng .venv/Scripts/activate (Windows) hoặc source .venv/bin/activate (Linux/Mac).",
            "Git branching strategy: Sử dụng main/master cho production, develop cho development. Feature branches tạo từ develop, merge back qua pull request. Hotfix branches tạo từ main.",
            "REST API best practices: Sử dụng HTTP methods đúng (GET, POST, PUT, DELETE). Response codes: 200 OK, 201 Created, 400 Bad Request, 404 Not Found, 500 Internal Server Error. Luôn version API (/api/v1/).",
            "Database indexing: Index giúp tăng tốc query nhưng làm chậm write operations. Đánh index cho columns thường dùng trong WHERE, JOIN, ORDER BY. Không đánh index cho columns có low cardinality.",
            "Caching strategies: Cache-aside pattern phổ biến nhất. Redis là in-memory cache phổ biến. TTL (Time-to-Live) để tự động expire cache. Cache invalidation là bài toán khó nhất trong computer science.",
            "Monitoring và logging: Sử dụng structured logging (JSON format). Centralized logging với ELK stack hoặc Grafana Loki. Metrics với Prometheus + Grafana. Alert rules cho critical thresholds.",
            "Security best practices: Không hardcode secrets, dùng environment variables hoặc vault. HTTPS everywhere. Input validation. SQL injection prevention. CORS configuration. Rate limiting.",
        ]
        for i, doc in enumerate(sample_docs):
            (docs_dir / f"doc_{i+1}.txt").write_text(doc, encoding="utf-8")

    # Load documents vào semantic memory nếu chưa có
    if len(semantic) == 0:
        print("[seed] Loading semantic documents...")
        docs = []
        for txt_file in sorted(docs_dir.glob("*.txt")):
            docs.append(txt_file.read_text(encoding="utf-8"))
        if docs:
            semantic.add_documents(docs)
            print(f"[seed] Loaded {len(docs)} documents into semantic memory")


def interactive_chat():
    """Chạy interactive chat loop."""
    print("=" * 60)
    print("Multi-Memory Agent -- Interactive Chat")
    print("=" * 60)
    print(get_graph_description())
    print("-" * 60)
    print("Commands: /quit, /clear, /profile, /episodes, /help")
    print("-" * 60)

    graph, memories = create_agent(use_memory=True)

    # Seed semantic memory với sample docs
    seed_semantic_memory(memories["semantic"])

    while True:
        try:
            user_input = input("\n👤 You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n\nGoodbye!")
            break

        if not user_input:
            continue

        # Commands
        if user_input.lower() == "/quit":
            print("Goodbye!")
            break
        elif user_input.lower() == "/clear":
            for mem in memories.values():
                mem.clear()
            print("[CLEARED] All memory cleared.")
            continue
        elif user_input.lower() == "/profile":
            print(f"[PROFILE]\n{memories['profile'].retrieve_text()}")
            continue
        elif user_input.lower() == "/episodes":
            print(f"[EPISODES]\n{memories['episodic'].retrieve_text()}")
            continue
        elif user_input.lower() == "/help":
            print("Commands: /quit, /clear, /profile, /episodes, /help")
            continue

        # Chat
        response = chat(graph, user_input)
        print(f"\n[Agent]: {response}")


if __name__ == "__main__":
    if not os.getenv("OPENAI_API_KEY"):
        print("ERROR: OPENAI_API_KEY not set in .env file")
        print("   Copy .env.example to .env and add your API key")
        sys.exit(1)

    interactive_chat()
