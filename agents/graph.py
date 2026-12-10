"""Optional LangGraph adapter for the teaching workflow."""
try:
    from langgraph.graph import END, START, StateGraph
except ImportError:
    StateGraph = None
    END, START = "__end__", "__start__"

__all__ = ["END", "START", "StateGraph"]
