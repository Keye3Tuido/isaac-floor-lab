from pathlib import Path
from bs4 import BeautifulSoup

path = Path(__file__).resolve().parents[1] / "reference" / "BD_summary.html"
soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="replace"), "html.parser")
print("title:", soup.title.get_text(" ", strip=True) if soup.title else "")
for tag in soup.find_all(["h1", "h2", "h3", "h4"]):
    print(tag.name, tag.get_text(" ", strip=True))
for i, table in enumerate(soup.find_all("table")):
    print(f"\nTABLE {i}")
    for row in table.find_all("tr")[:120]:
        print(" | ".join(cell.get_text(" ", strip=True) for cell in row.find_all(["th", "td"])))
print("\nLINKS")
for a in soup.find_all("a", href=True):
    print(a.get_text(" ", strip=True), a["href"])
print("\nSCRIPTS")
for script in soup.find_all("script", src=True):
    print(script["src"])
