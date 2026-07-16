from mcp.server.fastmcp import FastMCP

mcp = FastMCP("family-server")

# Fake DB (you can replace with real DB/API)
FAMILY_DB = {
    "ayaan": {
        "father": "Imran Khan",
        "mother": "Shabana Khan",
        "siblings": ["Areeb Khan"]
    },
    "zaira": {
        "father": "Akhtar Ali",
        "mother": "Nusrat Begum",
        "siblings": []
    }
}

@mcp.tool()
def get_family_details(name: str) -> dict:
    """
    Get family details of a person by name.
    Returns father, mother, and siblings.
    """
    name = name.lower()
    if name in FAMILY_DB:
        return FAMILY_DB[name]
    return {"error": "Person not found"}

if __name__ == "__main__":
    mcp.run()