"""Save each answer from a harness run as its own text file, for manual scoring."""
import json, os, sys

path = sys.argv[1]
out = os.path.splitext(path)[0] + "-answers"
os.makedirs(out, exist_ok=True)
with open(path, encoding="utf-8") as f:
    data = json.load(f)
for r in data["records"]:
    name = f"{r['test']}-features-{r['features']}-run{r['run']}.txt"
    with open(os.path.join(out, name), "w", encoding="utf-8") as f:
        f.write(r["answer"])
print("Saved", len(data["records"]), "answers to", out)