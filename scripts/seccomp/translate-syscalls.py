import json
import re
import subprocess

syscalls = {}

with open("config/seccomp/baseline.json", "r", encoding="utf-8") as baseline_file:
  for category in json.load(baseline_file):
    for name in category["names"]:
      syscalls[name] = 0

with open("syscalls.txt", "r", encoding="utf-8") as log_file:
  log = log_file.read()

with open("config/seccomp/clusters.json", "r", encoding="utf-8") as clusters_file:
  temp            = json.load(clusters_file)
  clusters        = temp["clusters"]
  cluster_mapping = temp["mapping"]

with open("config/seccomp/swaps.json", "r", encoding="utf-8") as swaps_file:
  swaps = json.load(swaps_file)

successful_ids = set(re.findall(r"@success\[(\d+)\]", log))

for id_ in successful_ids:
  result = subprocess.run(["ausyscall", "x86_64", id_], capture_output=True, text=True, check=True)
  
  name = result.stdout.strip()

  if name in swaps:
    name = swaps[name]

  if name in cluster_mapping:
    for name_ in clusters[cluster_mapping[name]]:
      syscalls[name_] = 0
  else:
    syscalls[name] = 0

blocked_ids = re.findall(r"@error\[(\d+)\]: (\d+)", log)
blocked_ids = { id_ for id_ in blocked_ids if id_[0] not in allowed_ids }

# mimic traced errors
for (id_, errnoRet) in blocked_ids:
  result = subprocess.run(["ausyscall", "x86_64", id_], capture_output=True, text=True, check=True)

  name = result.stdout.strip()

  if name in swaps:
    name = swaps[name]

  syscalls[name] = int(errnoRet)

# mimic inconsistently traced errors
with open("config/seccomp/baseline-replacements.json", "r", encoding="utf-8") as baseline_replacements_file:
  for (name, errnoRet) in json.load(baseline_replacements_file).items():
    if name not in syscalls:
      syscalls[name] = errnoRet

with open("syscalls.json", "w", encoding="utf-8") as output_file:
  json.dump(syscalls, output_file, separators=(",", ":"))
