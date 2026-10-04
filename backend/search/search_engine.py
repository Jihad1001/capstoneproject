def search_information(query: str):
    return {
        "query": query,
        "results": [
            {
                "title": f"Information about {query}",
                "source": "Sohoj Jibon Search Engine"
            }
        ]
    }