import json
import sys

with open("config/seccomp/never-allow.json", "r", encoding="utf-8") as never_allow_file:
  denied_names = {name for category in json.load(never_allow_file) for name in category["names"]}

with open(sys.argv[1], "r", encoding="utf-8") as test_file:
  test_names = set(json.load(test_file).keys())

intersection = denied_names & test_names

if intersection:
  sys.exit(f"never allowed syscalls: {intersection}")
