from rag.retriever import search_knowledge_base


query = "Can I get a refund for my product?"


results = search_knowledge_base(query)


for result in results:

    print("\n-------------------------")

    print("Score:", result["score"])

    print("Source:", result["source"])

    print("Content:")
    print(result["text"])