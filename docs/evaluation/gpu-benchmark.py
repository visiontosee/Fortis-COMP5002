import os, glob, time, sys
from llama_cpp import Llama

# find the 4B model Fortis downloaded
models_dir = os.path.join(os.environ["APPDATA"], "Fortis", "models")
found = [p for p in glob.glob(os.path.join(models_dir, "**", "*.gguf"), recursive=True)
         if "4b" in os.path.basename(p).lower()]
print("Model:", found[0])

# n_gpu_layers=-1 means put every layer on the GPU
layers = int(sys.argv[1]) if len(sys.argv) > 1 else -1
print("GPU layers requested:", layers)
llm = Llama(model_path=found[0], n_gpu_layers=layers, n_ctx=2048, verbose=False)

def ask():
    return llm.create_chat_completion(
        messages=[{"role": "user", "content": "Explain in about 150 words what a firewall does and why the rule 'permit ip any any' is risky."}],
        max_tokens=256, temperature=0)

ask()  # warm-up run, not timed (GPU start-up cost)
for i in range(3):
    start = time.time()
    out = ask()
    secs = time.time() - start
    n = out["usage"]["completion_tokens"]
    print(f"Run {i+1}: {n} tokens in {secs:.1f} s = {n/secs:.1f} tokens/s")