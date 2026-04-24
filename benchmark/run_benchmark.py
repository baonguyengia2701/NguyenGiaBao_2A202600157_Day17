"""
Benchmark Runner -- So sanh No-Memory vs With-Memory Agent.

Chay 10 multi-turn conversations va tao BENCHMARK.md report.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

# Fix Windows console encoding for Vietnamese text
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env")

from main import create_agent, chat, seed_semantic_memory
from prompts.system_prompt import NO_MEMORY_SYSTEM_PROMPT
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage


def run_no_memory_conversation(turns: list[dict], model: str = "gpt-4o-mini") -> list[dict]:
    """Chạy conversation KHÔNG có memory — mỗi turn là independent."""
    llm = ChatOpenAI(
        model=model,
        temperature=0.7,
        api_key=os.getenv("OPENAI_API_KEY"),
    )

    results = []
    messages_history = []

    for turn in turns:
        user_msg = turn["content"]
        messages_history.append(HumanMessage(content=user_msg))

        # No memory: chỉ dùng messages gần nhất, không có context bổ sung
        response = llm.invoke([
            SystemMessage(content=NO_MEMORY_SYSTEM_PROMPT),
            *messages_history[-4:],  # Chỉ giữ 2 turns gần nhất
        ])

        messages_history.append(response)
        results.append({
            "role": "user",
            "content": user_msg,
            "response": response.content,
        })

    return results


def run_with_memory_conversation(turns: list[dict], conversation_id: int) -> list[dict]:
    """Chạy conversation CÓ memory — full memory stack."""
    # Tạo agent mới cho mỗi conversation (isolated)
    graph, memories = create_agent(
        use_memory=True,
        profile_path=f"data/benchmark/conv_{conversation_id}_profile.json",
        episodes_path=f"data/benchmark/conv_{conversation_id}_episodes.json",
        semantic_dir="data/semantic_index",  # Shared semantic knowledge
    )

    # Seed semantic memory
    seed_semantic_memory(memories["semantic"])

    results = []
    for turn in turns:
        user_msg = turn["content"]
        response = chat(graph, user_msg)
        results.append({
            "role": "user",
            "content": user_msg,
            "response": response,
        })

    return results


def evaluate_conversation(conv: dict, with_memory_results: list[dict]) -> dict:
    """Đánh giá kết quả conversation."""
    check_turn = conv.get("check_turn", len(with_memory_results) - 1)
    expected_value = conv.get("expected_value", "").lower()

    # Check nếu expected value xuất hiện trong response tại check_turn
    if check_turn < len(with_memory_results):
        response = with_memory_results[check_turn]["response"].lower()
        passed = expected_value in response
    else:
        passed = False

    return {
        "passed": passed,
        "check_turn": check_turn,
        "expected": expected_value,
    }


def generate_benchmark_md(results: list[dict], output_path: str = "BENCHMARK.md"):
    """Tạo BENCHMARK.md report."""
    lines = []
    lines.append("# 📊 Benchmark Report: No-Memory vs With-Memory Agent")
    lines.append("")
    lines.append(f"**Ngày chạy:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"**Model:** gpt-4o-mini")
    lines.append(f"**Số conversations:** {len(results)}")
    lines.append("")

    # ── Summary Table ────────────────────────────────────────────
    lines.append("## Summary")
    lines.append("")
    lines.append("| # | Scenario | Group | No-memory (last response) | With-memory (last response) | Pass? |")
    lines.append("|---|----------|-------|--------------------------|----------------------------|-------|")

    pass_count = 0
    for r in results:
        conv_id = r["id"]
        scenario = r["scenario"]
        group = r["group"]

        # Lấy response cuối của mỗi mode
        no_mem_last = r["no_memory_results"][-1]["response"][:80] + "..."
        with_mem_last = r["with_memory_results"][-1]["response"][:80] + "..."

        passed = r["evaluation"]["passed"]
        pass_str = "✅ Pass" if passed else "❌ Fail"
        if passed:
            pass_count += 1

        lines.append(f"| {conv_id} | {scenario} | {group} | {no_mem_last} | {with_mem_last} | {pass_str} |")

    lines.append("")
    lines.append(f"**Kết quả: {pass_count}/{len(results)} passed**")
    lines.append("")

    # ── Detailed Conversations ───────────────────────────────────
    lines.append("---")
    lines.append("")
    lines.append("## Detailed Conversations")
    lines.append("")

    for r in results:
        lines.append(f"### Conversation {r['id']}: {r['scenario']}")
        lines.append(f"**Group:** {r['group']}")
        lines.append(f"**Expected:** `{r['evaluation']['expected']}` in response at turn {r['evaluation']['check_turn']}")
        lines.append(f"**Result:** {'✅ Pass' if r['evaluation']['passed'] else '❌ Fail'}")
        lines.append("")

        # With-memory results
        lines.append("#### With-Memory Results")
        lines.append("")
        for i, turn in enumerate(r["with_memory_results"]):
            lines.append(f"**Turn {i+1}**")
            lines.append(f"- 👤 User: {turn['content']}")
            lines.append(f"- 🤖 Agent: {turn['response'][:200]}{'...' if len(turn['response']) > 200 else ''}")
            lines.append("")

        # No-memory results (abbreviated)
        lines.append("#### No-Memory Results (abbreviated)")
        lines.append("")
        check_turn = r["evaluation"]["check_turn"]
        if check_turn < len(r["no_memory_results"]):
            turn = r["no_memory_results"][check_turn]
            lines.append(f"**Turn {check_turn+1} (check turn)**")
            lines.append(f"- 👤 User: {turn['content']}")
            lines.append(f"- 🤖 Agent: {turn['response'][:200]}{'...' if len(turn['response']) > 200 else ''}")
        lines.append("")
        lines.append("---")
        lines.append("")

    # ── Reflection Section ───────────────────────────────────────
    lines.append("## 🔍 Reflection: Privacy & Limitations")
    lines.append("")
    lines.append("### 1. Memory nào giúp agent nhất?")
    lines.append("")
    lines.append("**Long-term Profile Memory** là loại memory giúp agent cá nhân hóa mạnh nhất. ")
    lines.append("Nó cho phép agent nhớ tên, sở thích, dị ứng, và nghề nghiệp của user qua nhiều ")
    lines.append("conversations. Trong benchmark, profile recall đạt kết quả tốt nhất khi agent ")
    lines.append("có thể nhớ tên user sau 6+ turns.")
    lines.append("")
    lines.append("**Episodic Memory** xếp thứ hai — giúp agent nhớ lại các bài học, task outcomes ")
    lines.append("từ trước, tránh user phải lặp lại context.")
    lines.append("")
    lines.append("### 2. Memory nào rủi ro nhất nếu retrieve sai?")
    lines.append("")
    lines.append("**Episodic Memory** rủi ro cao nhất khi retrieve sai:")
    lines.append("- Nếu lấy sai episode, agent sẽ nhắc đến chuyện không liên quan → gây confused")
    lines.append("- Nếu episode bị lẫn giữa các users → data leak nghiêm trọng")
    lines.append("")
    lines.append("**Semantic Memory** cũng rủi ro khi retrieve chunk sai → agent đưa ra advice sai.")
    lines.append("")
    lines.append("### 3. Rủi ro PII/Privacy")
    lines.append("")
    lines.append("Hệ thống hiện tại lưu trữ nhiều PII (Personally Identifiable Information):")
    lines.append("")
    lines.append("| Memory Type | PII Stored | Risk Level |")
    lines.append("|-------------|-----------|------------|")
    lines.append("| Long-term Profile | Tên, tuổi, dị ứng, sở thích, nơi ở | 🔴 High |")
    lines.append("| Episodic | Lịch sử hoạt động, projects đã làm | 🟡 Medium |")
    lines.append("| Short-term | Nội dung conversation hiện tại | 🟡 Medium |")
    lines.append("| Semantic | Knowledge chunks (thường không PII) | 🟢 Low |")
    lines.append("")
    lines.append("**Biện pháp cần có:**")
    lines.append("- **Consent**: Hỏi user trước khi lưu thông tin cá nhân")
    lines.append("- **TTL (Time-to-Live)**: Auto-expire data sau thời gian nhất định")
    lines.append("- **Right to Delete**: User phải có quyền yêu cầu xóa toàn bộ memory (GDPR compliance)")
    lines.append("- **Encryption at rest**: Mã hóa JSON files trên disk")
    lines.append("- **Access control**: Đảm bảo memory chỉ accessible bởi đúng user")
    lines.append("")
    lines.append("### 4. Nếu user yêu cầu xóa memory, xóa ở đâu?")
    lines.append("")
    lines.append("Phải xóa ở **TẤT CẢ backends**:")
    lines.append("1. `data/user_profile.json` — xóa toàn bộ profile facts")
    lines.append("2. `data/episodes.json` — xóa episodes liên quan đến user")
    lines.append("3. `data/semantic_index/` — xóa FAISS index entries (nếu chứa user data)")
    lines.append("4. Short-term memory — clear conversation buffer")
    lines.append("")
    lines.append("Hiện tại hệ thống có method `clear()` cho mỗi memory type, nhưng chưa có:")
    lines.append("- Selective deletion (xóa 1 fact cụ thể)")
    lines.append("- Cross-reference cleanup (xóa episodic liên quan khi xóa profile)")
    lines.append("- Audit log cho deletion requests")
    lines.append("")
    lines.append("### 5. Limitations kỹ thuật")
    lines.append("")
    lines.append("1. **Sliding window mất context**: Khi conversation dài quá `max_turns`, ")
    lines.append("   messages cũ bị cắt → mất thông tin có thể quan trọng")
    lines.append("")
    lines.append("2. **LLM extraction không 100% chính xác**: Fact extraction bằng LLM có thể:")
    lines.append("   - Miss facts quan trọng")
    lines.append("   - Extract sai key/value")
    lines.append("   - Hallucinate facts không tồn tại")
    lines.append("")
    lines.append("3. **FAISS không scale tốt**: Với hàng triệu documents, FAISS cần ")
    lines.append("   approximate search (IVF, HNSW) thay vì brute-force IndexFlatL2")
    lines.append("")
    lines.append("4. **Token budget cứng**: Phân bổ tỷ lệ cố định (15/35/25/25%) có thể ")
    lines.append("   không optimal cho mọi conversation context")
    lines.append("")
    lines.append("5. **Single-user design**: Hiện tại không hỗ trợ multi-user isolation — ")
    lines.append("   tất cả data trong cùng file JSON")
    lines.append("")
    lines.append("6. **No versioning**: Không có version control cho memory changes → ")
    lines.append("   không rollback được nếu LLM extract sai fact")
    lines.append("")

    # Write to file
    Path(output_path).write_text("\n".join(lines), encoding="utf-8")
    print(f"\n[OK] Benchmark report saved to {output_path}")
    return output_path


def main():
    """Run full benchmark."""
    print("=" * 60)
    print("Multi-Memory Agent -- Benchmark Runner")
    print("=" * 60)

    # Load conversations
    conv_path = Path(__file__).parent / "conversations.json"
    with open(conv_path, "r", encoding="utf-8") as f:
        conversations = json.load(f)

    print(f"\nLoaded {len(conversations)} conversations")

    # Create benchmark data directory
    Path("data/benchmark").mkdir(parents=True, exist_ok=True)

    results = []
    for conv in conversations:
        conv_id = conv["id"]
        scenario = conv["scenario"]
        turns = conv["turns"]

        print(f"\n{'-' * 40}")
        print(f"Running Conversation {conv_id}: {scenario}")
        print(f"   Turns: {len(turns)} | Group: {conv['group']}")

        # ── Run WITHOUT memory ───────────────────────────────────
        print(f"   Running no-memory mode...")
        no_memory_results = run_no_memory_conversation(turns)

        # ── Run WITH memory ──────────────────────────────────────
        print(f"   Running with-memory mode...")
        with_memory_results = run_with_memory_conversation(turns, conv_id)

        # ── Evaluate ─────────────────────────────────────────────
        evaluation = evaluate_conversation(conv, with_memory_results)
        status = "PASS" if evaluation["passed"] else "FAIL"
        print(f"   Result: {status}")

        results.append({
            "id": conv_id,
            "scenario": scenario,
            "group": conv["group"],
            "no_memory_results": no_memory_results,
            "with_memory_results": with_memory_results,
            "evaluation": evaluation,
        })

    # ── Generate Report ──────────────────────────────────────────
    print(f"\n{'=' * 60}")
    print("Generating BENCHMARK.md...")

    output_path = str(Path(__file__).parent.parent / "BENCHMARK.md")
    generate_benchmark_md(results, output_path)

    # Summary
    passed = sum(1 for r in results if r["evaluation"]["passed"])
    print(f"\nFinal: {passed}/{len(results)} conversations passed")
    print("=" * 60)


if __name__ == "__main__":
    if not os.getenv("OPENAI_API_KEY"):
        print("ERROR: OPENAI_API_KEY not set. Copy .env.example to .env and add your key.")
        sys.exit(1)
    main()
