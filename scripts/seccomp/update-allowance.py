import json

with open("config/seccomp/replacements.json", "r", encoding="utf-8") as replacements_file:
  replacements = json.load(replacements_file)

with open("syscalls.json", "r", encoding="utf-8") as input_file:
  syscalls = json.load(input_file)
  syscalls = { name: True for (name, return_number) in syscalls.items() if (return_number == 0 and
                                                                            name not in replacements) }

with open("config/seccomp/allowance.json", "r", encoding="utf-8") as allowance_file:
  allowance = json.load(allowance_file)
  allowance.update(syscalls)

with open("config/seccomp/allowance.json", "w", encoding="utf-8") as allowance_file:
  json.dump(allowance, allowance_file, separators=(",", ":"))
