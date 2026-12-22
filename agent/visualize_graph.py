
from agent.graph import build_invoice_graph

graph = build_invoice_graph()

png_data = graph.get_graph().draw_mermaid_png()

with open("invoice_workflow.png", "wb") as file:
    file.write(png_data)

print("Workflow diagram saved as invoice_workflow.png")
