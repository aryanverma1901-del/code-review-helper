# Builds the LangGraph workflow that connects all the agents together.
#
#            START
#           /     \
#  bug_finder   style_checker     <- run at the same time (in parallel)
#       |           |
#  test_writer      |             <- tests bugs in the Docker sandbox
#           \     /
#          reviewer               <- waits for both, then merges
#             |
#            END
from langgraph.graph import END, START, StateGraph

from app.agents.bug_finder import bug_finder
from app.agents.reviewer import reviewer
from app.agents.style_checker import style_checker
from app.agents.test_writer import write_tests
from app.schemas import ReviewReport
from app.state import ReviewState


def build_graph():
    """Wire the agents together and return a ready-to-run graph."""
    graph = StateGraph(ReviewState)

    # Each node is just a function that takes the state and returns updates.
    graph.add_node("bug_finder", bug_finder)
    graph.add_node("style_checker", style_checker)
    graph.add_node("test_writer", write_tests)
    graph.add_node("reviewer", reviewer)

    # Two edges out of START = both agents start in parallel.
    graph.add_edge(START, "bug_finder")
    graph.add_edge(START, "style_checker")

    # Bugs found by bug_finder go straight to test_writer.
    graph.add_edge("bug_finder", "test_writer")

    # reviewer only runs after BOTH branches have finished.
    graph.add_edge(["test_writer", "style_checker"], "reviewer")
    graph.add_edge("reviewer", END)

    return graph.compile()


# Build once when the app starts, then reuse for every request.
review_graph = build_graph()


def run_review(code: str) -> ReviewReport:
    """Run the whole graph on some code and return the final report."""
    final_state = review_graph.invoke({"code": code})
    return final_state["report"]
